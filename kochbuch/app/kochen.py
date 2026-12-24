"""Kochsitzungen (Abschnitt 4.5) und Timer (Abschnitt 4.4).

Die App ist die Uhr: Timer laufen serverseitig weiter, auch wenn das Tablet
gesperrt oder die Seite zu ist. Läuft ein Timer ab, sagt Home Assistant ihn an,
schickt Push und lässt optional ein Licht blinken. Zusätzlich wird jeder Timer
auf einen HA-Timer-Helfer gespiegelt, damit er auf Dashboards sichtbar ist.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import time
from typing import Callable, Optional

from .einstellungen import Einstellungen
from .ha import HAFehler, HomeAssistant, dauer_hms

log = logging.getLogger("kochbuch.kochen")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sitzungen (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rezept_id INTEGER NOT NULL,
    portionen REAL NOT NULL,
    start REAL NOT NULL,
    ende REAL,
    status TEXT NOT NULL DEFAULT 'laeuft',   -- laeuft | gespeichert
    ereignisse TEXT NOT NULL DEFAULT '[]',   -- [{t, typ, schritt_id}]
    auswertung TEXT,                          -- berechnete Zeiten (JSON)
    bewertung INTEGER,
    notiz TEXT
);
CREATE TABLE IF NOT EXISTS timer (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sitzung_id INTEGER,
    rezept_id INTEGER,
    schritt_id TEXT,
    name TEXT NOT NULL,
    geplant INTEGER NOT NULL,
    dauer INTEGER NOT NULL,                   -- aktuelle Gesamtdauer inkl. Verlängerung
    status TEXT NOT NULL,                     -- laeuft | pausiert | abgelaufen | gestoppt
    ende_ts REAL,                             -- wenn laeuft
    rest INTEGER,                             -- wenn pausiert
    segmente TEXT NOT NULL DEFAULT '[]',      -- [[start, ende|null], …] Laufzeiten
    ha_entitaet TEXT,
    quittiert INTEGER NOT NULL DEFAULT 0,
    erstellt REAL NOT NULL
);
"""


def _jetzt() -> float:
    return time.time()

# Licht-Signal bei Timer-Ablauf: so oft und so lange je Zustand (≈ 10 s)
BLINK_ANZAHL = 5
BLINK_SEKUNDEN = 1.0
BLINK_SZENE = "kochbuch_vor_blinken"


class Kochen:
    def __init__(self, con: sqlite3.Connection, einstellungen: Callable[[], Einstellungen],
                 ha_fabrik: Callable[[Einstellungen], HomeAssistant]):
        self.con = con
        self.einstellungen = einstellungen
        self.ha_fabrik = ha_fabrik
        con.executescript(SCHEMA)
        con.commit()
        self._aufgabe: Optional[asyncio.Task] = None
        self._blinken: Optional[asyncio.Task] = None
        self.meldungen: list[str] = []   # letzte HA-Fehler, für die Einstellungsseite

    # ------------------------------------------------------------ HA-Hilfen
    def _ha(self) -> HomeAssistant:
        return self.ha_fabrik(self.einstellungen())

    async def _ha_sicher(self, coro_fn) -> None:
        """HA-Aufrufe dürfen das Kochen nie blockieren – Fehler nur merken."""
        ha = self._ha()
        if not ha.eingerichtet:
            return
        try:
            await coro_fn(ha)
        except HAFehler as e:
            log.warning("%s", e)
            self.meldungen = (self.meldungen + [str(e)])[-5:]

    # ------------------------------------------------------------ Timer
    def _timer_dict(self, row) -> dict:
        d = dict(row)
        d["segmente"] = json.loads(d["segmente"])
        d["quittiert"] = bool(d["quittiert"])
        jetzt = _jetzt()
        if d["status"] == "laeuft":
            d["rest"] = max(0, round(d["ende_ts"] - jetzt))
        elif d["status"] == "abgelaufen":
            d["rest"] = 0
        d["laufzeit"] = round(sum((e or jetzt) - s for s, e in d["segmente"]))
        return d

    def timer_holen(self, tid: int) -> Optional[dict]:
        row = self.con.execute("SELECT * FROM timer WHERE id = ?", (tid,)).fetchone()
        return self._timer_dict(row) if row else None

    def timer_liste(self, sitzung_id: Optional[int] = None) -> list[dict]:
        if sitzung_id:
            rows = self.con.execute("SELECT * FROM timer WHERE sitzung_id = ? ORDER BY id", (sitzung_id,))
        else:
            rows = self.con.execute(
                "SELECT * FROM timer WHERE status IN ('laeuft','pausiert') OR (status = 'abgelaufen' AND quittiert = 0) ORDER BY id")
        return [self._timer_dict(r) for r in rows]

    def _freie_entitaet(self) -> Optional[str]:
        belegt = {r[0] for r in self.con.execute(
            "SELECT ha_entitaet FROM timer WHERE status IN ('laeuft','pausiert') AND ha_entitaet IS NOT NULL")}
        for e in self.einstellungen().timer_entitaeten:
            if e not in belegt:
                return e
        return None

    async def timer_starten(self, name: str, sekunden: int, sitzung_id=None, rezept_id=None, schritt_id=None) -> dict:
        jetzt = _jetzt()
        entitaet = self._freie_entitaet()
        cur = self.con.execute(
            "INSERT INTO timer (sitzung_id, rezept_id, schritt_id, name, geplant, dauer, status, ende_ts, segmente, ha_entitaet, erstellt)"
            " VALUES (?,?,?,?,?,?, 'laeuft', ?, ?, ?, ?)",
            (sitzung_id, rezept_id, schritt_id, name, sekunden, sekunden, jetzt + sekunden,
             json.dumps([[jetzt, None]]), entitaet, jetzt))
        self.con.commit()
        if entitaet:
            await self._ha_sicher(lambda ha: ha.dienst("timer", "start", {"entity_id": entitaet, "duration": dauer_hms(sekunden)}))
        return self.timer_holen(cur.lastrowid)

    def _segment_schliessen(self, segmente: list, jetzt: float) -> list:
        if segmente and segmente[-1][1] is None:
            segmente[-1][1] = jetzt
        return segmente

    async def timer_aktion(self, tid: int, aktion: str, sekunden: int = 60) -> Optional[dict]:
        t = self.timer_holen(tid)
        if not t:
            return None
        jetzt = _jetzt()
        seg = t["segmente"]
        e = t["ha_entitaet"]
        if aktion == "pause" and t["status"] == "laeuft":
            rest = max(0, round(t["ende_ts"] - jetzt))
            self.con.execute("UPDATE timer SET status='pausiert', rest=?, ende_ts=NULL, segmente=? WHERE id=?",
                             (rest, json.dumps(self._segment_schliessen(seg, jetzt)), tid))
            if e:
                await self._ha_sicher(lambda ha: ha.dienst("timer", "pause", {"entity_id": e}))
        elif aktion == "fortsetzen" and t["status"] == "pausiert":
            seg.append([jetzt, None])
            self.con.execute("UPDATE timer SET status='laeuft', ende_ts=?, rest=NULL, segmente=? WHERE id=?",
                             (jetzt + t["rest"], json.dumps(seg), tid))
            if e:
                await self._ha_sicher(lambda ha: ha.dienst("timer", "start", {"entity_id": e}))
        elif aktion in ("plus", "minus") and t["status"] in ("laeuft", "pausiert", "abgelaufen"):
            delta = sekunden if aktion == "plus" else -sekunden
            if t["status"] == "abgelaufen":
                if delta <= 0:
                    return t
                # abgelaufenen Timer verlängern („+5 min“ beim Backen)
                seg.append([jetzt, None])
                self.con.execute("UPDATE timer SET status='laeuft', ende_ts=?, dauer=dauer+?, quittiert=0, segmente=? WHERE id=?",
                                 (jetzt + delta, delta, json.dumps(seg), tid))
                if e:
                    await self._ha_sicher(lambda ha: ha.dienst("timer", "start", {"entity_id": e, "duration": dauer_hms(delta)}))
            elif t["status"] == "laeuft":
                neu_ende = max(jetzt + 1, t["ende_ts"] + delta)
                tatsaechlich = round(neu_ende - t["ende_ts"])
                self.con.execute("UPDATE timer SET ende_ts=?, dauer=dauer+? WHERE id=?", (neu_ende, tatsaechlich, tid))
                if e:
                    await self._ha_sicher(lambda ha: ha.dienst("timer", "change", {"entity_id": e, "duration": ("-" if tatsaechlich < 0 else "") + dauer_hms(abs(tatsaechlich))}))
            else:
                rest = max(1, t["rest"] + delta)
                self.con.execute("UPDATE timer SET rest=?, dauer=dauer+? WHERE id=?", (rest, rest - t["rest"], tid))
        elif aktion == "stopp" and t["status"] in ("laeuft", "pausiert"):
            self.con.execute("UPDATE timer SET status='gestoppt', ende_ts=NULL, quittiert=1, segmente=? WHERE id=?",
                             (json.dumps(self._segment_schliessen(seg, jetzt)), tid))
            if e:
                await self._ha_sicher(lambda ha: ha.dienst("timer", "cancel", {"entity_id": e}))
        elif aktion == "quittieren":
            self.con.execute("UPDATE timer SET quittiert=1 WHERE id=?", (tid,))
        self.con.commit()
        return self.timer_holen(tid)

    # ------------------------------------------------------------ Licht
    async def _licht_blinken(self, ha: HomeAssistant, licht: str) -> None:
        """Licht aus- und einschalten und danach den alten Zustand herstellen.

        Bewusst nicht über light.turn_on mit „flash“: Das können nur manche
        Lampen (z. B. Hue). Bei WiZ, WLED u. a. lässt HA den Wunsch ohne
        Fehlermeldung weg, die Lampe geht dann höchstens an.
        """
        z = await ha.zustand(licht)
        if not z or z["state"] not in ("on", "off"):
            raise HAFehler(f"Das Licht {licht} ist gerade nicht erreichbar.")
        # Zustand samt Farbe/Helligkeit/Effekt merken (Szene nur im Speicher von HA)
        await ha.dienst("scene", "create", {"scene_id": BLINK_SZENE, "snapshot_entities": [licht]})
        # Keine Helligkeit vorgeben: Lampen merken sie sich fürs nächste Einschalten.
        folge = ("turn_off", "turn_on") if z["state"] == "on" else ("turn_on", "turn_off")
        try:
            for _ in range(BLINK_ANZAHL):
                for dienst in folge:
                    await ha.dienst("light", dienst, {"entity_id": licht, "transition": 0})
                    await asyncio.sleep(BLINK_SEKUNDEN)
        finally:
            await ha.dienst("scene", "turn_on", {"entity_id": f"scene.{BLINK_SZENE}"})
            await ha.dienst("scene", "delete", {"entity_id": f"scene.{BLINK_SZENE}"})

    def _blinken_starten(self, licht: str) -> asyncio.Task:
        """Im Hintergrund blinken, damit die Timer-Uhr weiterläuft. Blinkt es
        schon, nicht noch einmal starten (sonst würde das Blinken gemerkt)."""
        if not self._blinken or self._blinken.done():
            self._blinken = asyncio.create_task(self._ha_sicher(lambda ha: self._licht_blinken(ha, licht)))
        return self._blinken

    async def _ablauf_melden(self, t: dict, nur: str | None = None) -> None:
        """Ablauf melden. nur="push"/"licht" testet ausschließlich Push bzw. Licht."""
        e = self.einstellungen()
        if nur == "licht":
            if e.licht_entitaet:
                await self._blinken_starten(e.licht_entitaet)
            else:
                self.meldungen.append("Kein Licht ausgewählt.")
            return
        text = e.ansage_text.replace("{name}", t["name"])
        rezept = None
        if t.get("rezept_id"):
            row = self.con.execute("SELECT titel FROM rezepte WHERE id=?", (t["rezept_id"],)).fetchone()
            rezept = row["titel"] if row else None
        if nur == "push":
            for dienst in e.push_dienste:
                d = dienst.removeprefix("notify.")
                await self._ha_sicher(lambda ha, d=d: ha.dienst("notify", d, {
                    "title": "Granny's Kitchen Box", "message": "Test: So sieht die Nachricht aus, wenn ein Timer abläuft."}))
            if not e.push_dienste:
                self.meldungen.append("Kein Handy ausgewählt.")
            return

        async def melden(ha: HomeAssistant):
            await ha.ereignis("kochbuch_timer_abgelaufen", {"name": t["name"], "timer_id": t["id"],
                                                           "rezept_id": t["rezept_id"], "schritt_id": t["schritt_id"]})

        await self._ha_sicher(melden)
        if e.tts_aktiv and e.tts_entitaet and e.tts_media_player:
            await self._ha_sicher(lambda ha: ha.dienst("tts", "speak", {
                "entity_id": e.tts_entitaet, "media_player_entity_id": e.tts_media_player, "message": text}))
        if e.push_aktiv:
            for dienst in e.push_dienste:
                d = dienst.removeprefix("notify.")
                await self._ha_sicher(lambda ha, d=d: ha.dienst("notify", d, {
                    "title": rezept or "Granny's Kitchen Box", "message": text,
                    "data": {"push": {"sound": "default", "interruption-level": "time-sensitive"}, "tag": f"kochbuch-timer-{t['id']}"}}))
        if e.licht_aktiv and e.licht_entitaet:
            self._blinken_starten(e.licht_entitaet)

    async def ablaeufe_pruefen(self) -> list[dict]:
        """Abgelaufene Timer markieren und melden. Wird jede Sekunde aufgerufen."""
        jetzt = _jetzt()
        rows = self.con.execute("SELECT * FROM timer WHERE status='laeuft' AND ende_ts <= ?", (jetzt,)).fetchall()
        fertig = []
        for row in rows:
            t = self._timer_dict(row)
            seg = t["segmente"]
            if seg and seg[-1][1] is None:
                seg[-1][1] = min(jetzt, row["ende_ts"])
            self.con.execute("UPDATE timer SET status='abgelaufen', ende_ts=NULL, segmente=? WHERE id=?",
                             (json.dumps(seg), t["id"]))
            self.con.commit()
            t = self.timer_holen(t["id"])
            fertig.append(t)
            await self._ablauf_melden(t)
        return fertig

    async def _schleife(self):
        while True:
            try:
                await self.ablaeufe_pruefen()
            except Exception:  # noqa: BLE001 – die Uhr darf nie stehen bleiben
                log.exception("Fehler in der Timer-Schleife")
            await asyncio.sleep(1)

    def starten(self):
        if not self._aufgabe:
            self._aufgabe = asyncio.create_task(self._schleife())

    async def stoppen(self):
        if self._aufgabe:
            self._aufgabe.cancel()
            self._aufgabe = None
        if self._blinken and not self._blinken.done():
            # Blinken abbrechen, das Licht dabei noch zurückstellen
            self._blinken.cancel()
            await asyncio.gather(self._blinken, return_exceptions=True)

    # ------------------------------------------------------------ Sitzungen
    def _sitzung_dict(self, row) -> dict:
        d = dict(row)
        d["ereignisse"] = json.loads(d["ereignisse"])
        d["auswertung"] = json.loads(d["auswertung"]) if d["auswertung"] else None
        return d

    def sitzung_holen(self, sid: int) -> Optional[dict]:
        row = self.con.execute("SELECT * FROM sitzungen WHERE id = ?", (sid,)).fetchone()
        return self._sitzung_dict(row) if row else None

    async def sitzung_starten(self, rezept_id: int, portionen: float, schritt_id: Optional[str], rezept_titel: str) -> dict:
        jetzt = _jetzt()
        ereignisse = [{"t": jetzt, "typ": "schritt", "schritt_id": schritt_id}] if schritt_id else []
        cur = self.con.execute("INSERT INTO sitzungen (rezept_id, portionen, start, ereignisse) VALUES (?,?,?,?)",
                               (rezept_id, portionen, jetzt, json.dumps(ereignisse)))
        self.con.commit()
        await self._status_senden(rezept_titel, schritt_id, True)
        return self.sitzung_holen(cur.lastrowid)

    async def sitzung_ereignis(self, sid: int, typ: str, schritt_id: Optional[str] = None,
                               portionen: Optional[float] = None, rezept_titel: str = "", schritt_titel: str = "") -> Optional[dict]:
        s = self.sitzung_holen(sid)
        if not s or s["status"] != "laeuft":
            return None
        ev = s["ereignisse"]
        ev.append({"t": _jetzt(), "typ": typ, "schritt_id": schritt_id})
        self.con.execute("UPDATE sitzungen SET ereignisse = ? WHERE id = ?", (json.dumps(ev), sid))
        if portionen:
            self.con.execute("UPDATE sitzungen SET portionen = ? WHERE id = ?", (portionen, sid))
        self.con.commit()
        if typ == "schritt":
            await self._status_senden(rezept_titel, schritt_titel, True)
        return self.sitzung_holen(sid)

    def auswerten(self, s: dict, ende: float) -> dict:
        """Gesamt-, Pausen-, Warte- und aktive Zeit sowie Zeit pro Schritt."""
        ev = sorted(s["ereignisse"], key=lambda e: e["t"])
        pausen: list[list[float]] = []
        for e in ev:
            if e["typ"] == "pause_start" and (not pausen or pausen[-1][1] is not None):
                pausen.append([e["t"], None])
            elif e["typ"] == "pause_ende" and pausen and pausen[-1][1] is None:
                pausen[-1][1] = e["t"]
        if pausen and pausen[-1][1] is None:
            pausen[-1][1] = ende

        def ohne_pause(a: float, b: float) -> float:
            dauer = b - a
            for p0, p1 in pausen:
                dauer -= max(0.0, min(b, p1) - max(a, p0))
            return max(0.0, dauer)

        # Zeit pro Schritt (Summe auch bei Rücksprüngen)
        schritt_zeiten: dict[str, float] = {}
        wechsel = [e for e in ev if e["typ"] == "schritt"]
        for i, e in enumerate(wechsel):
            b = wechsel[i + 1]["t"] if i + 1 < len(wechsel) else ende
            schritt_zeiten[e["schritt_id"]] = schritt_zeiten.get(e["schritt_id"], 0) + ohne_pause(e["t"], b)

        # Wartezeit = Vereinigung aller Timer-Laufzeiten (ohne Pausen)
        timer = self.timer_liste(s["id"])
        intervalle = sorted([(a, b or ende) for t in timer for a, b in t["segmente"]])
        vereinigt: list[list[float]] = []
        for a, b in intervalle:
            if vereinigt and a <= vereinigt[-1][1]:
                vereinigt[-1][1] = max(vereinigt[-1][1], b)
            else:
                vereinigt.append([a, b])
        warte = sum(ohne_pause(max(a, s["start"]), min(b, ende)) for a, b in vereinigt if b > s["start"])
        pause = sum(p1 - p0 for p0, p1 in pausen)
        gesamt = ende - s["start"]
        koch = gesamt - pause
        return {
            "gesamt_sekunden": round(koch),           # Kochzeit ohne Pausen
            "brutto_sekunden": round(gesamt),
            "pause_sekunden": round(pause),
            "warte_sekunden": round(warte),
            "aktiv_sekunden": round(max(0, koch - warte)),
            "pausen": pausen,
            "schritt_zeiten": [{"schritt_id": k, "sekunden": round(v)} for k, v in schritt_zeiten.items()],
            "timer_laeufe": [{
                "schritt_id": t["schritt_id"], "name": t["name"], "geplant_sekunden": t["geplant"],
                "tatsaechlich_sekunden": t["laufzeit"], "verlaengert_sekunden": t["dauer"] - t["geplant"],
                "vorzeitig_gestoppt": t["status"] == "gestoppt"} for t in timer],
        }

    async def sitzung_beenden(self, sid: int, speichern: bool, bewertung: Optional[int], notiz: Optional[str]) -> Optional[dict]:
        s = self.sitzung_holen(sid)
        if not s:
            return None
        ende = _jetzt()
        # noch laufende Timer dieser Sitzung beenden
        for t in self.timer_liste(sid):
            if t["status"] in ("laeuft", "pausiert"):
                await self.timer_aktion(t["id"], "stopp")
        await self._status_senden("", "", False)
        if not speichern:
            self.con.execute("DELETE FROM timer WHERE sitzung_id = ?", (sid,))
            self.con.execute("DELETE FROM sitzungen WHERE id = ?", (sid,))
            self.con.commit()
            return {"verworfen": True}
        auswertung = self.auswerten(s, ende)
        self.con.execute("UPDATE sitzungen SET ende=?, status='gespeichert', auswertung=?, bewertung=?, notiz=? WHERE id=?",
                         (ende, json.dumps(auswertung), bewertung, notiz, sid))
        self.con.commit()
        return self.sitzung_holen(sid)

    def sitzungen(self, rezept_id: int) -> list[dict]:
        rows = self.con.execute("SELECT * FROM sitzungen WHERE rezept_id = ? AND status = 'gespeichert' ORDER BY start DESC", (rezept_id,))
        return [self._sitzung_dict(r) for r in rows]

    def sitzung_aendern(self, sid: int, daten: dict) -> Optional[dict]:
        s = self.sitzung_holen(sid)
        if not s:
            return None
        if "bewertung" in daten:
            self.con.execute("UPDATE sitzungen SET bewertung=? WHERE id=?", (daten["bewertung"], sid))
        if "notiz" in daten:
            self.con.execute("UPDATE sitzungen SET notiz=? WHERE id=?", (daten["notiz"], sid))
        if daten.get("gesamt_sekunden") and s["auswertung"]:
            a = s["auswertung"]
            a["gesamt_sekunden"] = int(daten["gesamt_sekunden"])
            a["aktiv_sekunden"] = max(0, a["gesamt_sekunden"] - a["warte_sekunden"])
            a["korrigiert"] = True
            self.con.execute("UPDATE sitzungen SET auswertung=? WHERE id=?", (json.dumps(a), sid))
        self.con.commit()
        return self.sitzung_holen(sid)

    def sitzung_loeschen(self, sid: int) -> bool:
        self.con.execute("DELETE FROM timer WHERE sitzung_id = ?", (sid,))
        cur = self.con.execute("DELETE FROM sitzungen WHERE id = ?", (sid,))
        self.con.commit()
        return cur.rowcount > 0

    def statistik(self, rezept_id: int) -> dict:
        """Aus den gespeicherten Sitzungen berechnet, nicht separat gespeichert (Abschnitt 5)."""
        liste = [s for s in self.sitzungen(rezept_id) if s["auswertung"]]
        if not liste:
            return {"anzahl": 0}
        g = [s["auswertung"]["gesamt_sekunden"] for s in liste]
        mittel = lambda xs: round(sum(xs) / len(xs)) if xs else None  # noqa: E731
        pro_schritt: dict[str, list[int]] = {}
        timer_zuletzt: dict[str, int] = {}
        for s in liste:
            for z in s["auswertung"]["schritt_zeiten"]:
                pro_schritt.setdefault(z["schritt_id"], []).append(z["sekunden"])
        for s in reversed(liste):  # älteste zuerst, damit die jüngste gewinnt
            for t in s["auswertung"]["timer_laeufe"]:
                if t["schritt_id"] and not t["vorzeitig_gestoppt"]:
                    timer_zuletzt[t["schritt_id"]] = t["tatsaechlich_sekunden"]
        portionen = sorted({s["portionen"] for s in liste})
        return {
            "anzahl": len(liste),
            "durchschnitt": mittel(g),
            "aktiv_durchschnitt": mittel([s["auswertung"]["aktiv_sekunden"] for s in liste]),
            "warte_durchschnitt": mittel([s["auswertung"]["warte_sekunden"] for s in liste]),
            "zuletzt": g[0], "schnellste": min(g), "langsamste": max(g),
            "portionen": portionen,
            "schritte": {k: mittel(v) for k, v in pro_schritt.items()},
            "timer_zuletzt": timer_zuletzt,
        }

    async def _status_senden(self, rezept: str, schritt: str, aktiv: bool) -> None:
        """Sensor „Kochen aktiv“ in HA (Abschnitt 4.5, Home Assistant)."""
        if not self.einstellungen().status_sensor:
            return
        await self._ha_sicher(lambda ha: ha.zustand_setzen(
            "sensor.kochbuch_status", "kocht" if aktiv else "aus",
            {"friendly_name": "Granny's Kitchen Box", "icon": "mdi:chef-hat", "rezept": rezept or None, "schritt": schritt or None}))
