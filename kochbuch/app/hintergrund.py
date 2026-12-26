"""Hintergrund-Aufgaben (Release 2.0, CLAUDE.md 4.15):

- Kochstart-Benachrichtigungen in zwei einzeln schaltbaren Stufen:
  1. Erinnerung („in 30 Minuten anfangen“, Vorlauf frei wählbar)
  2. Letzter Aufruf („jetzt anfangen, sonst wird es knapp“)
  Grundlage ist die Essenszeit im Wochenplan (pro Mahlzeit einstellbar,
  pro Eintrag änderbar) und die eigene Kochdauer (Durchschnitt der
  Kochsitzungen, sonst Schätzung).
- Sensor sensor.kochbuch_tagesbilanz: geplante Kalorien und Makros pro
  Person für heute, mit Tagesziel aus dem Profil.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timedelta
from typing import Callable, Optional

from .einstellungen import Einstellungen
from .ha import HAFehler, HomeAssistant
from .vorschlag import geschaetzte_dauer

log = logging.getLogger("kochbuch.hintergrund")

FENSTER = timedelta(minutes=20)  # so lange nach dem Zeitpunkt wird noch gesendet


def dauer_text(sek: int) -> str:
    m = round(sek / 60)
    if m < 60:
        return f"{m} Minuten"
    h, r = divmod(m, 60)
    return f"{h} Std. {r} Min." if r else f"{h} Std."


class Hintergrund:
    def __init__(self, con, org, rezept_holen: Callable[[int], Optional[dict]], analyse: Callable[[dict], dict],
                 statistik: Callable[[int], dict], einstellungen: Callable[[], Einstellungen],
                 ha_fabrik: Callable[[Einstellungen], HomeAssistant], aufraeumen: Callable[[], int]):
        self.aufraeumen = aufraeumen  # Papierkorb: nach 30 Tagen endgültig löschen
        self.con = con
        self.org = org
        self.rezept_holen = rezept_holen
        self.analyse = analyse
        self.statistik = statistik
        self.einstellungen = einstellungen
        self.ha_fabrik = ha_fabrik
        self._aufgabe: Optional[asyncio.Task] = None
        self._letzte_bilanz: Optional[str] = None
        self._bilanz_zeit = 0.0
        self.meldungen: list[str] = []

    # ------------------------------------------------------------ Kochstart
    def kochstart_plan(self, von: date, bis: date) -> list[dict]:
        """Für jeden Plan-Eintrag mit Rezept: Essenszeit, Dauer, Startzeit und
        die Zeitpunkte beider Benachrichtigungen."""
        e = self.einstellungen()
        erg = []
        for p in self.org.plan(von, bis):
            if not p.get("rezept_id"):
                continue
            r = self.rezept_holen(p["rezept_id"])
            if not r:
                continue
            h, m = (int(x) for x in p["essenszeit"].split(":"))
            essen = datetime.fromisoformat(p["datum"]).replace(hour=h, minute=m, second=0, microsecond=0)
            stat = self.statistik(r["id"])
            dauer = geschaetzte_dauer(r, stat)
            start = essen - timedelta(seconds=dauer)
            erg.append({
                "plan_id": p["id"], "rezept_id": r["id"], "titel": r["titel"], "mahlzeit": p["mahlzeit"],
                "essen": essen, "dauer": dauer, "eigene_zeit": bool(stat and stat.get("anzahl")), "start": start,
                "erinnerung": start - timedelta(minutes=e.kochstart_vorlauf_min), "letzter_aufruf": start,
            })
        return erg

    def _gesendet(self, plan_id: int, stufe: str) -> bool:
        return bool(self.con.execute("SELECT 1 FROM benachrichtigungen WHERE plan_id=? AND stufe=?", (plan_id, stufe)).fetchone())

    def _merken(self, plan_id: int, stufe: str) -> None:
        self.con.execute("INSERT OR IGNORE INTO benachrichtigungen (plan_id, stufe, zeit) VALUES (?,?,?)",
                         (plan_id, stufe, datetime.now().isoformat(timespec="seconds")))
        self.con.commit()

    @staticmethod
    def text(stufe: str, k: dict, vorlauf: int) -> str:
        uhr = k["essen"].strftime("%H:%M")
        if stufe == "erinnerung":
            return (f"In {vorlauf} Minuten mit „{k['titel']}“ anfangen, dann ist das Essen um {uhr} fertig "
                    f"({'bei dir' if k['eigene_zeit'] else 'geschätzt'} etwa {dauer_text(k['dauer'])}).")
        return f"Jetzt mit „{k['titel']}“ anfangen, sonst wird es bis {uhr} knapp."

    async def kochstart_pruefen(self, jetzt: Optional[datetime] = None) -> list[dict]:
        e = self.einstellungen()
        if not (e.kochstart_erinnerung or e.kochstart_letzter_aufruf):
            return []
        ha = self.ha_fabrik(e)
        if not ha.eingerichtet:
            return []
        jetzt = jetzt or datetime.now()
        gesendet = []
        for k in self.kochstart_plan(jetzt.date() - timedelta(days=1), jetzt.date() + timedelta(days=1)):
            stufen = []
            if e.kochstart_letzter_aufruf and k["letzter_aufruf"] <= jetzt < k["letzter_aufruf"] + FENSTER:
                stufen.append("letzter_aufruf")
            elif e.kochstart_erinnerung and k["erinnerung"] <= jetzt < k["erinnerung"] + FENSTER:
                stufen.append("erinnerung")
            for stufe in stufen:
                if self._gesendet(k["plan_id"], stufe):
                    continue
                text = self.text(stufe, k, e.kochstart_vorlauf_min)
                try:
                    await self._senden(ha, e, stufe, text, k)
                except HAFehler as f:
                    log.warning("Kochstart-Benachrichtigung: %s", f)
                    self.meldungen = (self.meldungen + [str(f)])[-5:]
                    continue
                self._merken(k["plan_id"], stufe)
                if stufe == "letzter_aufruf":
                    self._merken(k["plan_id"], "erinnerung")  # nicht nachträglich noch erinnern
                gesendet.append({"plan_id": k["plan_id"], "stufe": stufe, "text": text})
        return gesendet

    async def _senden(self, ha: HomeAssistant, e: Einstellungen, stufe: str, text: str, k: dict) -> None:
        titel = "Zeit zum Kochen" if stufe == "letzter_aufruf" else "Bald kochen"
        await ha.ereignis("kochbuch_kochstart", {"stufe": stufe, "rezept": k["titel"], "rezept_id": k["rezept_id"],
                                                 "essenszeit": k["essen"].strftime("%H:%M"), "text": text})
        for dienst in e.push_dienste:
            await ha.dienst("notify", dienst, {"title": titel, "message": text, "data": {
                "push": {"interruption-level": "time-sensitive"}, "tag": f"kochstart-{k['plan_id']}"}})
        if e.kochstart_ansage and e.tts_entitaet and e.tts_media_player:
            await ha.dienst("tts", "speak", {"entity_id": e.tts_entitaet, "media_player_entity_id": e.tts_media_player,
                                             "message": text})

    # ------------------------------------------------------------ Tagesbilanz
    def bilanz(self, von: date, bis: date) -> dict:
        """Kalorien und Makros pro Person und Tag aus dem Wochenplan
        (eine Portion je Mahlzeit und Person)."""
        e = self.einstellungen()
        tage: dict[str, dict] = {}
        for p in self.org.plan(von, bis):
            tag = tage.setdefault(p["datum"], {"kcal": 0.0, "eiweiss": 0.0, "kh": 0.0, "fett": 0.0, "mahlzeiten": [], "unbekannt": 0})
            r = self.rezept_holen(p["rezept_id"]) if p.get("rezept_id") else None
            if not r:
                tag["unbekannt"] += 1
                continue
            a = self.analyse(r)
            por = a["portion"]
            for k in ("kcal", "eiweiss", "kh", "fett"):
                tag[k] += por[k]
            tag["mahlzeiten"].append({"plan_id": p["id"], "mahlzeit": p["mahlzeit"], "titel": r["titel"],
                                      "kcal": round(por["kcal"]), "eiweiss": round(por["eiweiss"]),
                                      "zuverlaessig": a["abdeckung"]["zuverlaessig"]})
        for t in tage.values():
            for k in ("kcal", "eiweiss", "kh", "fett"):
                t[k] = round(t[k])
        pr = e.profil
        return {"tage": tage, "ziel": {"kcal": pr.ziel_kcal, "eiweiss": pr.ziel_eiweiss, "kh": pr.ziel_kh, "fett": pr.ziel_fett}}

    async def tagesbilanz_senden(self, erzwingen: bool = False) -> None:
        e = self.einstellungen()
        if not e.tagesbilanz_sensor:
            return
        ha = self.ha_fabrik(e)
        if not ha.eingerichtet:
            return
        heute = date.today()
        b = self.bilanz(heute, heute)
        t = b["tage"].get(heute.isoformat(), {"kcal": 0, "eiweiss": 0, "kh": 0, "fett": 0, "mahlzeiten": []})
        naechster = None
        jetzt = datetime.now()
        for k in self.kochstart_plan(heute, heute):
            if k["start"] >= jetzt - timedelta(hours=1):
                naechster = {"rezept": k["titel"], "mahlzeit": k["mahlzeit"], "essen": k["essen"].strftime("%H:%M"),
                             "kochstart": k["start"].strftime("%H:%M")}
                break
        attr = {
            "unit_of_measurement": "kcal", "friendly_name": "Kochbuch Tagesbilanz", "icon": "mdi:food-apple",
            "state_class": "measurement",
            "eiweiss_g": t["eiweiss"], "kohlenhydrate_g": t["kh"], "fett_g": t["fett"],
            "ziel_kcal": b["ziel"]["kcal"], "ziel_eiweiss_g": b["ziel"]["eiweiss"],
            "rest_kcal": round(b["ziel"]["kcal"] - t["kcal"]) if b["ziel"]["kcal"] else None,
            "mahlzeiten": [f"{m['mahlzeit']}: {m['titel']} ({m['kcal']} kcal)" for m in t["mahlzeiten"]],
            "naechstes_essen": naechster, "hinweis": "Schätzung pro Person aus dem Wochenplan",
        }
        schluessel = json.dumps([t["kcal"], attr], sort_keys=True, default=str)
        now = asyncio.get_event_loop().time()
        if not erzwingen and schluessel == self._letzte_bilanz and now - self._bilanz_zeit < 1800:
            return
        try:
            await ha.zustand_setzen("sensor.kochbuch_tagesbilanz", str(t["kcal"]), attr)
            self._letzte_bilanz, self._bilanz_zeit = schluessel, now
        except HAFehler as f:
            log.warning("Tagesbilanz: %s", f)

    # ------------------------------------------------------------ Schleife
    async def _schleife(self):
        while True:
            try:
                self.aufraeumen()
            except Exception:  # noqa: BLE001
                log.exception("Fehler beim Aufräumen des Papierkorbs")
            try:
                await self.kochstart_pruefen()
                await self.tagesbilanz_senden()
            except Exception:  # noqa: BLE001 – Hintergrund darf nie abbrechen
                log.exception("Fehler in der Hintergrundprüfung")
            await asyncio.sleep(30)

    def starten(self):
        if not self._aufgabe:
            self._aufgabe = asyncio.create_task(self._schleife())

    async def stoppen(self):
        if self._aufgabe:
            self._aufgabe.cancel()
            try:
                await self._aufgabe
            except asyncio.CancelledError:
                pass
            self._aufgabe = None
