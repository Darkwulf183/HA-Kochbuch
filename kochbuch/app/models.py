"""Datenmodell (CLAUDE.md, Abschnitt 5) als Pydantic-Modelle."""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

EINHEITEN = ["g", "kg", "ml", "l", "TL", "EL", "Tasse", "fl oz", "oz", "lb", "Prise"]
PLATZHALTER = re.compile(r"\{(\d{4})\}")


class Zutat(BaseModel):
    id: str = Field(pattern=r"^\d{4}$")
    menge: Optional[float] = Field(default=None, ge=0)
    einheit: Optional[str] = None
    name: str = Field(min_length=1)

    @field_validator("einheit")
    @classmethod
    def einheit_pruefen(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        if v not in EINHEITEN:
            raise ValueError(f"Unbekannte Einheit „{v}“. Erlaubt: {', '.join(EINHEITEN)}")
        return v


class Schritt(BaseModel):
    id: str = Field(min_length=1)
    titel: str = Field(min_length=1)
    text: str = ""
    timer_sekunden: Optional[int] = Field(default=None, gt=0)


class RezeptBasis(BaseModel):
    titel: str = Field(min_length=1)
    beschreibung: str = ""
    notizen: str = ""
    # Pflichtfeld (Abschnitt 4.0): kein Standardwert, ganze Zahl >= 1
    grund_portionen: int = Field(ge=1)
    portionen_einheit: str = "Personen"
    portionen_bestaetigt: bool = False
    bild: Optional[str] = None
    bild_quelle: Optional[str] = None  # Herkunft eines Web-Bilds (für die Quellenangabe)
    quelle_url: Optional[str] = None
    tags: list[str] = []
    kochbuch_ids: list[int] = []
    zutaten: list[Zutat] = []
    schritte: list[Schritt] = []
    zuletzt_gewaehlte_portionen: Optional[float] = None
    # Originalfotos/PDFs aus dem KI-Import (Erinnerungswert, Abschnitt 2.2)
    originale: list[str] = []

    @model_validator(mode="after")
    def ids_eindeutig(self):
        ids = [z.id for z in self.zutaten]
        doppelt = {i for i in ids if ids.count(i) > 1}
        if doppelt:
            raise ValueError(f"Zutaten-IDs doppelt vergeben: {', '.join(sorted(doppelt))}")
        sids = [s.id for s in self.schritte]
        if len(set(sids)) != len(sids):
            raise ValueError("Schritt-IDs doppelt vergeben")
        if not self.portionen_einheit.strip():
            self.portionen_einheit = "Personen"
        return self

    def pruefen(self) -> list[str]:
        """Hinweise für den Editor (Abschnitt 4.7) – blockieren das Speichern nicht."""
        ids = {z.id for z in self.zutaten}
        w: list[str] = []
        for s in self.schritte:
            for pid in PLATZHALTER.findall(s.text):
                if pid not in ids:
                    w.append(f"Schritt „{s.titel}“: Platzhalter {{{pid}}} gehört zu keiner Zutat.")
        return w


class RezeptEingabe(RezeptBasis):
    """Beim Speichern muss die Portionenangabe bestätigt sein (Abschnitt 4.0)."""

    @model_validator(mode="after")
    def bestaetigung_pflicht(self):
        if not self.portionen_bestaetigt:
            raise ValueError(
                "Bitte bestätige, für wie viele "
                f"{self.portionen_einheit} das Rezept gedacht ist."
            )
        return self


class Rezept(RezeptBasis):
    id: int
    erstellt: str
    geaendert: str
    warnungen: list[str] = []


class ImportAnfrage(BaseModel):
    url: str = Field(min_length=8)


class Umrechnen(BaseModel):
    """Zwei getrennte Aktionen (Abschnitt 4.0, „Nachträglich ändern“)."""

    neue_portionen: int = Field(ge=1)
    mengen_umrechnen: bool
