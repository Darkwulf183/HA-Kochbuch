"""Datenbank-Umstellungen beim Update (immer additiv, CLAUDE.md 10).

Release 2.0: Alle Zutaten werden der Lebensmittel-Datenbank zugeordnet.
Vorher wird automatisch eine Sicherung (ZIP wie unter Einstellungen →
Sicherung) im Datenordner unter sicherungen/ abgelegt.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from . import sicherung
from .db import Datenbank
from .lebensmittel import LebensmittelSpeicher, zutaten_zuordnen
from .models import RezeptBasis

log = logging.getLogger("kochbuch.migration")

SCHEMA_VERSION = 2


def auf_2_0(db: Datenbank, speicher: LebensmittelSpeicher, dateiordner: Path, ordner: Path, version: str) -> dict | None:
    if int(db.meta("schema_version", "1")) >= SCHEMA_VERSION:
        return None
    anzahl = db.con.execute("SELECT COUNT(*) FROM rezepte").fetchone()[0]
    bericht = {"datum": datetime.now().isoformat(timespec="seconds"), "rezepte": 0, "zutaten": 0,
               "zu_pruefen": 0, "rezepte_pruefen": [], "sicherung": None}
    if anzahl:
        ziel = ordner / "sicherungen"
        ziel.mkdir(parents=True, exist_ok=True)
        name = f"vor-2.0-{datetime.now():%Y-%m-%d-%H%M%S}.zip"
        (ziel / name).write_bytes(sicherung.erstellen(db, dateiordner, version))
        bericht["sicherung"] = name
        log.info("Sicherung vor der Umstellung auf 2.0: %s", ziel / name)
    for r in db.alle():
        offen = zutaten_zuordnen(r.zutaten, speicher)
        bericht["rezepte"] += 1
        bericht["zutaten"] += len(r.zutaten)
        bericht["zu_pruefen"] += offen
        if offen:
            bericht["rezepte_pruefen"].append({"id": r.id, "titel": r.titel, "anzahl": offen})
        db.speichern(r.id, RezeptBasis(**r.model_dump(include=set(RezeptBasis.model_fields))))
    db.meta_setzen("migration_2_0", json.dumps(bericht, ensure_ascii=False))
    db.meta_setzen("schema_version", str(SCHEMA_VERSION))
    log.info("Umstellung auf 2.0: %s Rezepte, %s Zutaten zum Prüfen", bericht["rezepte"], bericht["zu_pruefen"])
    return bericht


def offene_nachzuordnen(db: Datenbank, speicher: LebensmittelSpeicher) -> int:
    """Offene Zutaten in allen Rezepten neu zuordnen – nötig, wenn die Liste
    gewachsen ist (Update oder eigenes Lebensmittel angelegt):
    - ohne Lebensmittel (lebensmittel = None) → automatische Zuordnung
    - noch nicht bestätigt (pruefen, gelb) → nur ersetzen, wenn es jetzt
      einen sicheren Treffer gibt (2.0.5)
    Bewusst „ohne Zuordnung“ ("") und bestätigte Zutaten bleiben unberührt.
    → Anzahl der geänderten Zutaten."""
    gesamt = 0
    for r in db.alle():
        neu = 0
        for z in r.zutaten:
            if z.rezept_id or z.lebensmittel == "":
                continue
            if z.lebensmittel is None:
                zutaten_zuordnen([z], speicher)
                neu += bool(z.lebensmittel)
            elif z.pruefen:
                k, sicher = speicher.zuordnen(z.name or "")
                if k and sicher:
                    z.lebensmittel, z.pruefen = k, False
                    neu += 1
        if neu:
            gesamt += neu
            db.speichern(r.id, RezeptBasis(**r.model_dump(include=set(RezeptBasis.model_fields))))
    if gesamt:
        log.info("%s Zutaten neu einem Lebensmittel zugeordnet", gesamt)
    return gesamt
