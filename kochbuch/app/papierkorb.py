"""Papierkorb für gelöschte Rezepte (2.4.7, CLAUDE.md 4.19).

Löschen setzt am Rezept nur den Zeitpunkt (Spalte „geloescht“). Bis zum
endgültigen Löschen bleiben Fotos, Kochzeiten und Einträge im Wochenplan
erhalten, so kommt beim Zurückholen alles unverändert wieder.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Optional

from .dateien import Dateiablage
from .db import Datenbank
from .models import Rezept
from .sicherung import dateinamen

log = logging.getLogger("kochbuch.papierkorb")

TAGE = 30


class Papierkorb:
    def __init__(self, db: Datenbank, dateien: Dateiablage):
        self.db = db
        self.dateien = dateien

    @staticmethod
    def _ablauf(r: Rezept) -> datetime:
        return datetime.fromisoformat(r.geloescht) + timedelta(days=TAGE)

    def liste(self) -> list[dict]:
        """Zuletzt gelöschte zuerst, mit den verbleibenden Tagen."""
        jetzt = datetime.now(timezone.utc)
        return [{
            "id": r.id, "titel": r.titel, "bild": r.bild, "art": r.art, "geloescht": r.geloescht,
            "resttage": max(0, math.ceil((self._ablauf(r) - jetzt) / timedelta(days=1))),
        } for r in self.db.geloeschte()]

    def wiederherstellen(self, rid: int) -> Optional[Rezept]:
        return self.db.wiederherstellen(rid)

    def endgueltig_loeschen(self, rid: int) -> bool:
        """Rezept, Kochzeiten und Fotos löschen – nur, was im Papierkorb liegt.
        Fotos bleiben, wenn ein anderes Rezept (z. B. eine Variante) sie nutzt."""
        r = self.db.holen(rid, auch_geloeschte=True)
        if not r or not r.geloescht:
            return False
        self.db.endgueltig_loeschen(rid)
        uebrige = self.db.alle() + self.db.geloeschte()
        benutzt = set().union(*(dateinamen(x.model_dump()) for x in uebrige))
        self.dateien.loeschen(dateinamen(r.model_dump()) - benutzt)
        return True

    def leeren(self) -> int:
        return sum(self.endgueltig_loeschen(r.id) for r in self.db.geloeschte())

    def aufraeumen(self) -> int:
        """Rezepte endgültig löschen, die länger als 30 Tage im Papierkorb liegen."""
        jetzt = datetime.now(timezone.utc)
        anzahl = sum(self.endgueltig_loeschen(r.id) for r in self.db.geloeschte() if self._ablauf(r) <= jetzt)
        if anzahl:
            log.info("%s Rezepte nach %s Tagen im Papierkorb endgültig gelöscht", anzahl, TAGE)
        return anzahl
