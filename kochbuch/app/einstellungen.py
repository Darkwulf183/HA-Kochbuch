"""Einstellungen (CLAUDE.md Abschnitt 5 „Einstellungen“ + HA- und KI-Anbindung)."""

from __future__ import annotations

import json
from typing import Literal, Optional

from pydantic import BaseModel, Field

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

    # --- KI-Import (Abschnitt 6) ---
    ki_anbieter: str = ""                     # claude | openai | gemini | ollama | openai_kompatibel
    ki_modell: str = ""
    ki_api_key: str = ""
    ki_basis_url: str = ""
    ki_ersatz_anbieter: str = ""
    ki_ersatz_modell: str = ""
    ki_ersatz_api_key: str = ""
    ki_ersatz_basis_url: str = ""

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
