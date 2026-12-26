"""Fortschritt langer Importe (KI, YouTube, Texterkennung) – 2.2.

Das Frontend schickt eine zufällige Vorgangs-ID mit und fragt währenddessen
jede Sekunde GET /api/import/fortschritt/<id> ab. Die Import-Funktionen
melden ihre Schritte über `melden()`, ohne die ID durchreichen zu müssen
(ContextVar, gilt für die laufende Anfrage).
"""
from __future__ import annotations

import re
import time
from contextvars import ContextVar
from typing import Optional

_aktuell: ContextVar[Optional[str]] = ContextVar("vorgang", default=None)
_vorgaenge: dict[str, dict] = {}
AUFBEWAHREN = 600  # Sekunden, nur beendete Vorgänge
LAENGSTENS = 6 * 3600  # auch nicht beendete – eine lokale KI rechnet mitunter sehr lange
AUSGABE_MAX = 60_000  # Zeichen der KI-Ausgabe, die zum Mitlesen aufgehoben werden
_ID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


def beginnen(vid: Optional[str]) -> None:
    """Vorgang für die laufende Anfrage anmelden (ohne gültige ID: nichts melden)."""
    jetzt = time.time()
    for k in [k for k, v in _vorgaenge.items() if jetzt - v["start"] > (AUFBEWAHREN if v["fertig"] else LAENGSTENS)]:
        _vorgaenge.pop(k, None)
    if not vid or not _ID.match(vid):
        _aktuell.set(None)
        return
    _vorgaenge[vid] = {"start": jetzt, "schritte": [], "fertig": False, "ausgabe": ""}
    _aktuell.set(vid)


def melden(text: str) -> None:
    """Neuer Schritt („KI liest das Rezept …“). Gleicher Text hintereinander zählt einmal."""
    vid = _aktuell.get()
    v = _vorgaenge.get(vid) if vid else None
    if v is None:
        return
    if v["schritte"] and v["schritte"][-1]["text"] == text:
        return
    v["schritte"].append({"text": text, "seit": round(time.time() - v["start"], 1)})
    if v["ausgabe"]:
        mitschreiben(f"\n\n--- {text} ---\n\n")


def mitschreiben(teil: str) -> None:
    """Rohtext der KI zum Mitlesen (Einstellung „KI-Ausgabe mitlesen“, 2.4.6)."""
    v = _vorgaenge.get(_aktuell.get() or "")
    if v is not None:
        v["ausgabe"] = (v["ausgabe"] + teil)[-AUSGABE_MAX:]


def beenden() -> None:
    vid = _aktuell.get()
    if vid and vid in _vorgaenge:
        _vorgaenge[vid]["fertig"] = True


def lesen(vid: str, mit_ausgabe: bool = False) -> dict:
    v = _vorgaenge.get(vid)
    if not v:
        return {"bekannt": False, "schritte": [], "fertig": False, "sekunden": 0}
    return {"bekannt": True, "schritte": v["schritte"], "fertig": v["fertig"],
            "sekunden": round(time.time() - v["start"], 1), **({"ausgabe": v["ausgabe"]} if mit_ausgabe else {})}
