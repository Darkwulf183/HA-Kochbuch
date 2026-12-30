"""Einstellungen (CLAUDE.md Abschnitt 5 „Einstellungen“ + HA- und KI-Anbindung)."""

from __future__ import annotations

import json
from typing import Literal, Optional

import re

from pydantic import BaseModel, Field, field_validator

GEHEIM = ("ha_token", "ki_api_key", "ki_ersatz_api_key")
MASKE = "••••••••"

STANDARD_GRUNDVORRAT = [
    "Salz", "Pfeffer", "Öl", "Olivenöl", "Zucker", "Mehl", "Essig", "Paprikapulver",
    "Kreuzkümmel", "Oregano", "Wasser", "heißes Wasser", "Brühe", "Tomatenmark",
]


class Haushaltsprofil(BaseModel):
    name: str
    gruppen: dict[str, int] = {}
    letzte_pruefung: Optional[str] = None


class Profil(BaseModel):
    """Gesundheitsprofil (CLAUDE.md 4.11) – drei Stufen. Keine Namen, keine
    medizinischen Angaben außer dem, was der Nutzer selbst ankreuzt."""
    # Stufe 1: Allergien (strengste Stufe, rot)
    allergien: list[str] = []                 # Codes aus lebensmittel.ALLERGENE
    allergien_eigene: list[str] = []          # freie Einträge, z. B. „Kiwi“
    # Stufe 2: Unverträglichkeiten (gelb)
    gluten: bool = False
    laktose: bool = False
    histamin: bool = False
    histamin_liste: dict[str, int] = {}       # Lebensmittel-Schlüssel → 0 verträglich, 1 kleine Mengen, 2 meiden
    ausloeser: list[str] = []                 # eigene Auslöser (Unverträglichkeit)
    diabetes: bool = False
    diabetes_einheit: Literal["BE", "KE"] = "BE"
    # Stufe 3: mag ich nicht (dezent)
    mag_nicht: list[str] = []
    # Training & Fitness: Tagesziele (pro Person)
    ziel_kcal: Optional[float] = None
    ziel_eiweiss: Optional[float] = None
    ziel_kh: Optional[float] = None
    ziel_fett: Optional[float] = None
    mahlzeiten_pro_tag: int = Field(default=3, ge=1, le=8)

    @property
    def aktiv(self) -> bool:
        return bool(self.allergien or self.allergien_eigene or self.gluten or self.laktose
                    or self.histamin or self.ausloeser or self.mag_nicht)


class Einstellungen(BaseModel):
    # --- Home Assistant (im Add-on automatisch über den Supervisor) ---
    ha_url: str = ""
    ha_token: str = ""
    timer_entitaeten: list[str] = []          # z. B. ["timer.kochbuch_1", …]
    tts_aktiv: bool = False
    tts_entitaet: str = ""                    # z. B. tts.google_translate_de_de
    tts_media_player: str = ""                # z. B. media_player.kueche
    ansage_text: str = "Timer {name} ist abgelaufen."
    push_aktiv: bool = False
    push_dienste: list[str] = []              # z. B. ["mobile_app_ralfs_iphone"]
    licht_aktiv: bool = False
    licht_entitaet: str = ""
    status_sensor: bool = True                # sensor.kochbuch_status in HA

    # --- Einkauf (4.2) ---
    grundvorrat: list[str] = Field(default_factory=lambda: list(STANDARD_GRUNDVORRAT))
    einkauf_aufrunden: bool = True
    einkauf_zielliste: str = ""               # todo.einkaufsliste
    altersfaktoren: dict[str, float] = Field(default_factory=lambda: {
        "erwachsen": 1.0, "1-3": 0.4, "4-6": 0.5, "7-9": 0.75, "10-12": 0.9, "13+": 1.0,
    })
    haushalt_profile: list[Haushaltsprofil] = []

    # --- Anzeige (4.6) ---
    brueche: bool = False
    thema: Literal["auto", "hell", "dunkel"] = "auto"                       # auto | hell | dunkel (auto: HA-Design bzw. System)

    startseite_kochbuecher: bool = True       # Startseite zeigt Kochbücher statt aller Rezepte (2.5)
    kosten_hinweis_gesehen: bool = False      # Info „KI-Dienste können Geld kosten“ beim ersten Öffnen (2.5)

    # --- Release 2.0: Profil, Gewürze, Kochstart, Tagesbilanz ---
    profil: Profil = Field(default_factory=Profil)
    gewuerzschrank: list[str] = []            # Lebensmittel-Schlüssel „habe ich im Schrank“
    essenszeiten: dict[str, str] = Field(default_factory=lambda: {
        "Frühstück": "08:00", "Mittagessen": "12:30", "Abendessen": "18:30"})
    kochstart_erinnerung: bool = False        # Stufe 1: „bald anfangen“
    kochstart_vorlauf_min: int = Field(default=30, ge=0, le=600)
    kochstart_letzter_aufruf: bool = False    # Stufe 2: „jetzt anfangen“
    kochstart_ansage: bool = False            # zusätzlich per Sprachansage
    tagesbilanz_sensor: bool = True           # sensor.kochbuch_tagesbilanz
    wetter_entitaet: str = ""                 # für „Was koche ich heute?“ (leer = erste weather.*)
    einkauf_nach_abteilung: bool = True

    @field_validator("essenszeiten")
    @classmethod
    def _uhrzeiten(cls, v: dict[str, str]) -> dict[str, str]:
        for m, t in v.items():
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t or ""):
                raise ValueError(f"Essenszeit für {m} bitte als HH:MM angeben")
        return v

    # --- KI-Import (Abschnitt 6) ---
    ki_anbieter: str = ""                     # claude | openai | gemini | ollama | openai_kompatibel
    ki_modell: str = ""
    ki_api_key: str = ""
    ki_basis_url: str = ""
    ki_ersatz_anbieter: str = ""
    ki_ersatz_modell: str = ""
    ki_ersatz_api_key: str = ""
    ki_ersatz_basis_url: str = ""
    ki_mitlesen: bool = False                 # Rohtext von Ollama beim Import anzeigen (Fehlersuche)

    def oeffentlich(self) -> dict:
        d = self.model_dump()
        for k in GEHEIM:
            d[k] = MASKE if d[k] else ""
        return d


class EinstellungsSpeicher:
    def __init__(self, con):
        self.con = con
        con.execute("CREATE TABLE IF NOT EXISTS einstellungen (id INTEGER PRIMARY KEY CHECK (id = 1), daten TEXT NOT NULL)")
        con.commit()

    def laden(self) -> Einstellungen:
        row = self.con.execute("SELECT daten FROM einstellungen WHERE id = 1").fetchone()
        return Einstellungen(**json.loads(row[0])) if row else Einstellungen()

    def speichern(self, neu: dict) -> Einstellungen:
        alt = self.laden()
        daten = alt.model_dump()
        for k, v in neu.items():
            if k in GEHEIM and v == MASKE:
                continue  # unverändert übernommen
            if k in daten:
                daten[k] = v
        e = Einstellungen(**daten)
        self.con.execute(
            "INSERT INTO einstellungen (id, daten) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET daten = excluded.daten",
            (e.model_dump_json(),),
        )
        self.con.commit()
        return e
