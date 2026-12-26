"""Mengen skalieren und runden (CLAUDE.md, Abschnitt 4.6).

Dieselben Regeln gibt es im Frontend (static/mengen.js) für die Anzeige.
Hier werden sie gebraucht, wenn ein Rezept dauerhaft umgerechnet wird.
"""

from __future__ import annotations

import math
from typing import Optional


def _auf(wert: float, schritt: float) -> float:
    # floor(x + 0.5) wie Math.round im Browser (round() rundet 12,5 auf 12)
    return round(math.floor(wert / schritt + 0.5) * schritt, 6)


def runden(menge: float, einheit: Optional[str]) -> float:
    if menge <= 0:
        return 0
    if einheit in ("g", "ml"):
        # Beim Backen zählt jedes Gramm, bei Hefe jedes Zehntel
        if menge < 1:
            return _auf(menge, 0.01) or 0.01
        return _auf(menge, 0.1 if menge < 10 else 1)
    if einheit in ("kg", "l"):
        return round(runden(menge * 1000, "g") / 1000, 6)
    if einheit == "Prise":
        return max(1, math.floor(menge + 0.5))
    # TL, EL, Tasse, Stück und Rest: auf ¼
    return _auf(menge, 0.25) if menge >= 0.25 else _auf(menge, 0.01) or 0.01


def skalieren(menge: Optional[float], einheit: Optional[str], faktor: float) -> Optional[float]:
    if menge is None or abs(faktor - 1) < 1e-9:
        return menge
    return runden(menge * faktor, einheit)


def zahl_de(wert: float) -> str:
    """500 -> "500", 1.5 -> "1,5" """
    if float(wert).is_integer():
        return str(int(wert))
    # Drei Stellen nur, wenn die Zahl dort endet (1,325 kg, aber 0,33 statt 0,333)
    stellen = 4 if wert < 0.1 else 3 if abs(wert * 1000 - round(wert * 1000)) < 1e-6 else 2
    return f"{wert:.{stellen}f}".rstrip("0").rstrip(".").replace(".", ",")
