"""Mengen skalieren und runden (CLAUDE.md, Abschnitt 4.6).

Dieselben Regeln gibt es im Frontend (static/mengen.js) für die Anzeige.
Hier werden sie gebraucht, wenn ein Rezept dauerhaft umgerechnet wird.
"""

from __future__ import annotations

import math
from typing import Optional


def _auf(wert: float, schritt: float) -> float:
    return round(round(wert / schritt) * schritt, 6)


def runden(menge: float, einheit: Optional[str]) -> float:
    if menge <= 0:
        return 0
    if einheit in ("g", "ml"):
        if menge < 10:
            return _auf(menge, 1) or 1
        if menge < 100:
            return _auf(menge, 5)
        return _auf(menge, 10)
    if einheit in ("kg", "l"):
        return _auf(menge, 0.1) or 0.1
    if einheit == "Prise":
        return max(1, math.floor(menge + 0.5))
    # TL, EL, Tasse, Stück und Rest: auf ¼
    return _auf(menge, 0.25) or 0.25


def skalieren(menge: Optional[float], einheit: Optional[str], faktor: float) -> Optional[float]:
    if menge is None:
        return None
    return runden(menge * faktor, einheit)


def zahl_de(wert: float) -> str:
    """500 -> "500", 1.5 -> "1,5" """
    if float(wert).is_integer():
        return str(int(wert))
    return f"{wert:.2f}".rstrip("0").rstrip(".").replace(".", ",")
