"""Stufe 4 – Organisation: Kochbücher, Wochenplan (mit iCal-Feed für den
HA-Kalender) und das Zusammenführen von Einkaufslisten (CLAUDE.md 4.2, 7)."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from .importer import zutat_zerlegen
from .mengen import zahl_de

SCHEMA = """
CREATE TABLE IF NOT EXISTS kochbuecher (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    beschreibung TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS plan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    datum TEXT NOT NULL,
    mahlzeit TEXT NOT NULL DEFAULT 'Abendessen',
    rezept_id INTEGER,
    titel TEXT NOT NULL DEFAULT '',
    portionen REAL,
    notiz TEXT NOT NULL DEFAULT '',
    erstellt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS benachrichtigungen (
    plan_id INTEGER NOT NULL,
    stufe TEXT NOT NULL,
    zeit TEXT NOT NULL,
    PRIMARY KEY (plan_id, stufe)
);
CREATE INDEX IF NOT EXISTS plan_datum ON plan(datum);
"""

# Uhrzeit und Dauer der Mahlzeiten im Kalender (Minuten)
MAHLZEITEN = {"Frühstück": ("08:00", 30), "Mittagessen": ("12:30", 60), "Abendessen": ("18:30", 60)}


STANDARD_NAME = "Meine Rezepte"


class Kochbuch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    beschreibung: str = ""


class PlanEintrag(BaseModel):
    datum: date
    mahlzeit: str = "Abendessen"
    rezept_id: Optional[int] = None
    titel: str = ""  # freier Eintrag ohne Rezept („Pizza bestellen“)
    portionen: Optional[float] = Field(default=None, gt=0)
    notiz: str = ""
    uhrzeit: Optional[str] = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")  # Essenszeit (2.0)


class Organisation:
    def __init__(self, con: sqlite3.Connection, essenszeiten=None):
        self.con = con
        con.executescript(SCHEMA)
        if "uhrzeit" not in {r[1] for r in con.execute("PRAGMA table_info(plan)")}:  # Release 2.0
            con.execute("ALTER TABLE plan ADD COLUMN uhrzeit TEXT")
        if "standard" not in {r[1] for r in con.execute("PRAGMA table_info(kochbuecher)")}:  # Version 2.5
            con.execute("ALTER TABLE kochbuecher ADD COLUMN standard INTEGER NOT NULL DEFAULT 0")
        self._standard_sicherstellen()
        con.commit()
        self.essenszeiten = essenszeiten or (lambda: {})

    def _standard_sicherstellen(self) -> None:
        """Genau ein Standard-Kochbuch (2.5): umbenennbar, nicht löschbar. Rezepte ohne Kochbuch gehören
        dazu, ohne dass das am Rezept gespeichert wird (siehe kochbuecher())."""
        if self.con.execute("SELECT 1 FROM kochbuecher WHERE standard=1").fetchone():
            return
        for kid, name in self.con.execute("SELECT id, name FROM kochbuecher ORDER BY id").fetchall():
            if name.strip().casefold() == STANDARD_NAME.casefold():  # gab es schon: kein zweites anlegen
                self.con.execute("UPDATE kochbuecher SET standard=1 WHERE id=?", (kid,))
                return
        self.con.execute("INSERT INTO kochbuecher (name, standard) VALUES (?, 1)", (STANDARD_NAME,))

    def essenszeit(self, e: dict) -> str:
        """Uhrzeit eines Plan-Eintrags: eigene Uhrzeit, sonst die der Mahlzeit aus den Einstellungen."""
        return e.get("uhrzeit") or self.essenszeiten().get(e["mahlzeit"]) or MAHLZEITEN.get(e["mahlzeit"], ("18:30", 60))[0]

    # ---------- Kochbücher ----------
    def kochbuecher(self) -> list[dict]:
        """Standard-Kochbuch zuerst, dann nach Name. Rezepte ohne Kochbuch zählen zum Standard-Kochbuch."""
        buecher = [{**dict(r), "standard": bool(r["standard"])}
                   for r in self.con.execute("SELECT * FROM kochbuecher ORDER BY standard DESC, name COLLATE NOCASE")]
        bekannt = {b["id"] for b in buecher}
        standard = next(b["id"] for b in buecher if b["standard"])
        anzahl: dict[int, int] = {}
        for (ids,) in self.con.execute("SELECT kochbuch_ids FROM rezepte WHERE geloescht IS NULL"):
            for i in (set(_json_ids(ids)) & bekannt) or {standard}:
                anzahl[i] = anzahl.get(i, 0) + 1
        for b in buecher:
            b["anzahl"] = anzahl.get(b["id"], 0)
        return buecher

    def kochbuch_anlegen(self, k: Kochbuch) -> dict:
        cur = self.con.execute("INSERT INTO kochbuecher (name, beschreibung) VALUES (?, ?)", (k.name.strip(), k.beschreibung))
        self.con.commit()
        return {"id": cur.lastrowid, "name": k.name.strip(), "beschreibung": k.beschreibung, "standard": False, "anzahl": 0}

    def kochbuch_aendern(self, kid: int, k: Kochbuch) -> bool:
        cur = self.con.execute("UPDATE kochbuecher SET name=?, beschreibung=? WHERE id=?", (k.name.strip(), k.beschreibung, kid))
        self.con.commit()
        return cur.rowcount > 0

    def ist_standard(self, kid: int) -> bool:
        return bool(self.con.execute("SELECT 1 FROM kochbuecher WHERE id=? AND standard=1", (kid,)).fetchone())

    def kochbuch_loeschen(self, kid: int) -> bool:
        """Löscht nur das Kochbuch, nie die Rezepte darin. Das Standard-Kochbuch bleibt immer."""
        if self.ist_standard(kid):
            return False
        cur = self.con.execute("DELETE FROM kochbuecher WHERE id=?", (kid,))
        for rid, ids in self.con.execute("SELECT id, kochbuch_ids FROM rezepte").fetchall():
            liste = _json_ids(ids)
            if kid in liste:
                self.con.execute("UPDATE rezepte SET kochbuch_ids=? WHERE id=?", (_json_dump([i for i in liste if i != kid]), rid))
        self.con.commit()
        return cur.rowcount > 0

    # ---------- Wochenplan ----------
    def plan(self, von: date, bis: date) -> list[dict]:
        rows = self.con.execute(
            """SELECT p.*, r.titel AS rezept_titel, r.grund_portionen, r.portionen_einheit, r.bild
               FROM plan p LEFT JOIN rezepte r ON r.id = p.rezept_id AND r.geloescht IS NULL
               WHERE p.datum BETWEEN ? AND ? ORDER BY p.datum, p.id""",
            (von.isoformat(), bis.isoformat()))
        return [self._eintrag(r) for r in rows]

    def _eintrag(self, r: sqlite3.Row) -> dict:
        d = dict(r)
        d["anzeige"] = d.get("rezept_titel") or d["titel"] or "(gelöschtes Rezept)"
        d["essenszeit"] = self.essenszeit(d)
        return d

    def plan_holen(self, pid: int) -> Optional[dict]:
        r = self.con.execute(
            """SELECT p.*, r.titel AS rezept_titel, r.grund_portionen, r.portionen_einheit, r.bild
               FROM plan p LEFT JOIN rezepte r ON r.id = p.rezept_id AND r.geloescht IS NULL WHERE p.id=?""", (pid,)).fetchone()
        return self._eintrag(r) if r else None

    def plan_anlegen(self, e: PlanEintrag) -> dict:
        cur = self.con.execute(
            "INSERT INTO plan (datum, mahlzeit, rezept_id, titel, portionen, notiz, erstellt, uhrzeit) VALUES (?,?,?,?,?,?,?,?)",
            (e.datum.isoformat(), e.mahlzeit, e.rezept_id, e.titel, e.portionen, e.notiz, _jetzt(), e.uhrzeit))
        self.con.commit()
        return self.plan_holen(cur.lastrowid)

    def plan_aendern(self, pid: int, e: PlanEintrag) -> Optional[dict]:
        cur = self.con.execute(
            "UPDATE plan SET datum=?, mahlzeit=?, rezept_id=?, titel=?, portionen=?, notiz=?, uhrzeit=? WHERE id=?",
            (e.datum.isoformat(), e.mahlzeit, e.rezept_id, e.titel, e.portionen, e.notiz, e.uhrzeit, pid))
        self.con.commit()
        return self.plan_holen(pid) if cur.rowcount else None

    def plan_loeschen(self, pid: int) -> bool:
        cur = self.con.execute("DELETE FROM plan WHERE id=?", (pid,))
        self.con.execute("DELETE FROM benachrichtigungen WHERE plan_id=?", (pid,))
        self.con.commit()
        return cur.rowcount > 0

    def ical(self, dauer_pro_rezept: dict[int, int] | None = None) -> str:
        """iCalendar-Feed des Plans (4 Wochen zurück, 8 Wochen voraus) für die
        HA-Integration „Remote Calendar“. Zeiten sind „floating“ (Ortszeit)."""
        heute = date.today()
        eintraege = self.plan(heute - timedelta(weeks=4), heute + timedelta(weeks=8))
        zeilen = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Granny's Kitchen Box//Wochenplan//DE",
                  "CALSCALE:GREGORIAN", "X-WR-CALNAME:Wochenplan"]
        stempel = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        for e in eintraege:
            _, minuten = MAHLZEITEN.get(e["mahlzeit"], ("18:30", 60))
            uhr = e["essenszeit"]
            start = datetime.fromisoformat(f"{e['datum']}T{uhr}")
            ende = start + timedelta(minutes=minuten)
            text = []
            if e["portionen"]:
                text.append(f"Für {zahl_de(e['portionen'])} {e.get('portionen_einheit') or 'Personen'}")
            if e["notiz"]:
                text.append(e["notiz"])
            zeilen += ["BEGIN:VEVENT", f"UID:plan-{e['id']}@grannys-kitchen-box", f"DTSTAMP:{stempel}",
                       f"DTSTART:{start:%Y%m%dT%H%M%S}", f"DTEND:{ende:%Y%m%dT%H%M%S}",
                       _ical_feld("SUMMARY", f"{e['mahlzeit']}: {e['anzeige']}")]
            if text:
                zeilen.append(_ical_feld("DESCRIPTION", "\n".join(text)))
            zeilen.append("END:VEVENT")
        zeilen.append("END:VCALENDAR")
        return "\r\n".join(_falten(z) for z in zeilen) + "\r\n"


# ---------- Einkaufsliste: Mengen mit vorhandenen Einträgen zusammenführen ----------

def _schluessel(name: str, einheit: Optional[str]) -> tuple[str, str]:
    kern = name.split(",")[0].split("(")[0].strip().lower()
    return kern, (einheit or "")


def zusammenfuehren(neu: list[str], vorhanden: list[dict]) -> tuple[list[str], list[dict]]:
    """Neue Einträge mit offenen Einträgen der HA-Liste abgleichen.

    Gibt (neu anzulegende Texte, Änderungen [{uid, rename}]) zurück. Gleiche
    Zutat mit gleicher Einheit → Menge addieren statt doppelt anlegen."""
    offen: dict[tuple[str, str], dict] = {}
    for item in vorhanden:
        if item.get("status", "needs_action") != "needs_action":
            continue
        menge, einheit, name = zutat_zerlegen(item.get("summary", ""))
        if menge is not None:
            offen.setdefault(_schluessel(name, einheit), {"uid": item["uid"], "menge": menge, "einheit": einheit, "name": name})
    anlegen, aendern = [], {}
    for text in neu:
        menge, einheit, name = zutat_zerlegen(text)
        treffer = offen.get(_schluessel(name, einheit)) if menge is not None else None
        if not treffer:
            anlegen.append(text)
            continue
        treffer["menge"] = round(treffer["menge"] + menge, 3)
        teile = [zahl_de(treffer["menge"])] + ([treffer["einheit"]] if treffer["einheit"] else []) + [treffer["name"]]
        aendern[treffer["uid"]] = {"uid": treffer["uid"], "rename": " ".join(teile)}
    return anlegen, list(aendern.values())


def _ical_feld(name: str, wert: str) -> str:
    wert = wert.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    return f"{name}:{wert}"


def _falten(zeile: str) -> str:
    """RFC 5545: Zeilen nach 75 Bytes falten."""
    roh = zeile.encode("utf-8")
    if len(roh) <= 75:
        return zeile
    teile, aktuell = [], ""
    for zeichen in zeile:
        if len((aktuell + zeichen).encode("utf-8")) > (75 if not teile else 74):
            teile.append(aktuell)
            aktuell = ""
        aktuell += zeichen
    teile.append(aktuell)
    return "\r\n ".join(teile)


def _json_ids(text: Optional[str]) -> list[int]:
    import json
    try:
        return [int(i) for i in json.loads(text or "[]")]
    except (ValueError, TypeError):
        return []


def _json_dump(ids: list[int]) -> str:
    import json
    return json.dumps(ids)


def _jetzt() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
