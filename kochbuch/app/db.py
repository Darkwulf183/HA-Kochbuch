"""SQLite-Speicher. Zutaten und Schritte liegen als JSON am Rezept –
für Stufe 1 reicht das; Kochsitzungen (Stufe 2) bekommen eigene Tabellen."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .models import Rezept, RezeptBasis

SEED = Path(__file__).parent / "seed" / "izmir_koefte.json"

SCHEMA = """
CREATE TABLE IF NOT EXISTS rezepte (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titel TEXT NOT NULL,
    beschreibung TEXT NOT NULL DEFAULT '',
    notizen TEXT NOT NULL DEFAULT '',
    grund_portionen INTEGER NOT NULL CHECK (grund_portionen >= 1),
    portionen_einheit TEXT NOT NULL DEFAULT 'Personen',
    portionen_bestaetigt INTEGER NOT NULL DEFAULT 0,
    bild TEXT,
    bild_quelle TEXT,
    quelle_url TEXT,
    tags TEXT NOT NULL DEFAULT '[]',
    kochbuch_ids TEXT NOT NULL DEFAULT '[]',
    zutaten TEXT NOT NULL DEFAULT '[]',
    schritte TEXT NOT NULL DEFAULT '[]',
    zuletzt_gewaehlte_portionen REAL,
    originale TEXT NOT NULL DEFAULT '[]',
    erstellt TEXT NOT NULL,
    geaendert TEXT NOT NULL
);
"""

JSON_FELDER = ("tags", "kochbuch_ids", "zutaten", "schritte", "originale")

META = "CREATE TABLE IF NOT EXISTS meta (schluessel TEXT PRIMARY KEY, wert TEXT NOT NULL)"


def _jetzt() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Datenbank:
    def __init__(self, pfad: str | os.PathLike):
        Path(pfad).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(str(pfad), check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)
        spalten = {r[1] for r in self.con.execute("PRAGMA table_info(rezepte)")}
        if "originale" not in spalten:  # Datenbank aus Stufe 1 nachrüsten
            self.con.execute("ALTER TABLE rezepte ADD COLUMN originale TEXT NOT NULL DEFAULT '[]'")
        if "kochbuch_ids" not in spalten:  # Stufe 4
            self.con.execute("ALTER TABLE rezepte ADD COLUMN kochbuch_ids TEXT NOT NULL DEFAULT '[]'")
        if "bild_quelle" not in spalten:
            self.con.execute("ALTER TABLE rezepte ADD COLUMN bild_quelle TEXT")
        if "art" not in spalten:  # Release 2.0
            self.con.execute("ALTER TABLE rezepte ADD COLUMN art TEXT NOT NULL DEFAULT 'gericht'")
        if "variante_von" not in spalten:
            self.con.execute("ALTER TABLE rezepte ADD COLUMN variante_von INTEGER")
        if "geloescht" not in spalten:  # Papierkorb (2.4.7): Zeitpunkt des Löschens, sonst NULL
            self.con.execute("ALTER TABLE rezepte ADD COLUMN geloescht TEXT")
        self.con.execute(META)
        self.con.commit()

    def meta(self, schluessel: str, standard: Optional[str] = None) -> Optional[str]:
        row = self.con.execute("SELECT wert FROM meta WHERE schluessel=?", (schluessel,)).fetchone()
        return row[0] if row else standard

    def meta_setzen(self, schluessel: str, wert: str) -> None:
        self.con.execute("INSERT INTO meta (schluessel, wert) VALUES (?, ?) ON CONFLICT(schluessel) DO UPDATE SET wert=excluded.wert",
                         (schluessel, wert))
        self.con.commit()

    def testrezept_anlegen(self, zuordnen=None) -> None:
        """Köfte-Rezept (CLAUDE.md 3.3) beim allerersten Start einspielen."""
        if self.con.execute("SELECT COUNT(*) FROM rezepte").fetchone()[0]:
            return
        daten = json.loads(SEED.read_text(encoding="utf-8"))
        daten["portionen_bestaetigt"] = True
        basis = RezeptBasis(**daten)
        if zuordnen:
            zuordnen(basis.zutaten)
        self.anlegen(basis)

    def _zu_rezept(self, row: sqlite3.Row) -> Rezept:
        d = dict(row)
        for f in JSON_FELDER:
            d[f] = json.loads(d[f])
        d["portionen_bestaetigt"] = bool(d["portionen_bestaetigt"])
        r = Rezept(**d)
        r.warnungen = r.pruefen()
        return r

    def alle(self) -> list[Rezept]:
        """Alle Rezepte außer denen im Papierkorb."""
        rows = self.con.execute("SELECT * FROM rezepte WHERE geloescht IS NULL ORDER BY titel COLLATE NOCASE")
        return [self._zu_rezept(r) for r in rows]

    def geloeschte(self) -> list[Rezept]:
        """Rezepte im Papierkorb, zuletzt gelöschte zuerst."""
        rows = self.con.execute("SELECT * FROM rezepte WHERE geloescht IS NOT NULL ORDER BY geloescht DESC, id DESC")
        return [self._zu_rezept(r) for r in rows]

    def holen(self, rid: int, auch_geloeschte: bool = False) -> Optional[Rezept]:
        row = self.con.execute("SELECT * FROM rezepte WHERE id = ?", (rid,)).fetchone()
        if not row or (row["geloescht"] and not auch_geloeschte):
            return None
        return self._zu_rezept(row)

    def _werte(self, r: RezeptBasis) -> dict:
        d = r.model_dump(include=set(RezeptBasis.model_fields))
        for f in JSON_FELDER:
            d[f] = json.dumps(d[f], ensure_ascii=False)
        d["portionen_bestaetigt"] = int(d["portionen_bestaetigt"])
        return d

    def anlegen(self, r: RezeptBasis) -> Rezept:
        d = self._werte(r)
        d["erstellt"] = d["geaendert"] = _jetzt()
        spalten = ", ".join(d)
        platz = ", ".join(f":{k}" for k in d)
        cur = self.con.execute(f"INSERT INTO rezepte ({spalten}) VALUES ({platz})", d)
        self.con.commit()
        return self.holen(cur.lastrowid)

    def speichern(self, rid: int, r: RezeptBasis) -> Optional[Rezept]:
        d = self._werte(r)
        d["geaendert"] = _jetzt()
        setz = ", ".join(f"{k} = :{k}" for k in d)
        d["id"] = rid
        cur = self.con.execute(f"UPDATE rezepte SET {setz} WHERE id = :id AND geloescht IS NULL", d)
        self.con.commit()
        return self.holen(rid) if cur.rowcount else None

    def loeschen(self, rid: int) -> bool:
        """In den Papierkorb legen (papierkorb.py)."""
        cur = self.con.execute("UPDATE rezepte SET geloescht = ? WHERE id = ? AND geloescht IS NULL", (_jetzt(), rid))
        self.con.commit()
        return cur.rowcount > 0

    def wiederherstellen(self, rid: int) -> Optional[Rezept]:
        cur = self.con.execute("UPDATE rezepte SET geloescht = NULL WHERE id = ? AND geloescht IS NOT NULL", (rid,))
        self.con.commit()
        return self.holen(rid) if cur.rowcount else None

    def endgueltig_loeschen(self, rid: int) -> None:
        """Rezept aus dem Papierkorb samt Kochzeiten löschen. Noch laufende Timer bleiben."""
        if not self.con.execute("DELETE FROM rezepte WHERE id = ? AND geloescht IS NOT NULL", (rid,)).rowcount:
            return
        self.con.execute("DELETE FROM sitzungen WHERE rezept_id = ?", (rid,))
        self.con.execute("DELETE FROM timer WHERE rezept_id = ? AND status NOT IN ('laeuft', 'pausiert')", (rid,))
        self.con.commit()
