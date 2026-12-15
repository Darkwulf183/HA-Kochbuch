"""Gewürzschrank, Rubs/Mischungen, Würzempfehlungen und Gewürzersatz
(Release 2.0, CLAUDE.md 4.14)."""

from __future__ import annotations

from typing import Optional

from .lebensmittel import GRUPPEN, LebensmittelSpeicher, gramm

# Was passt zu welcher Hauptzutat? Eigene Küchen-Faustregeln.
EMPFEHLUNGEN = {
    "rind": ["kreuzkuemmel", "paprikapulver", "knoblauch", "rosmarin", "thymian", "chiliflocken", "koriander_gemahlen", "senf", "pfeffer"],
    "schwein": ["paprikapulver", "kuemmel", "oregano", "knoblauch", "senf", "salbei", "rosmarin", "sternanis", "pfeffer"],
    "gefluegel": ["paprikapulver", "curry", "kurkuma", "thymian", "rosmarin", "knoblauch", "zitrone", "ingwer", "chiliflocken"],
    "lamm": ["rosmarin", "knoblauch", "kreuzkuemmel", "minze", "koriander_gemahlen", "zimt", "sumach", "thymian"],
    "fisch": ["dill", "zitrone", "petersilie", "knoblauch", "thymian", "sternanis", "paprikapulver", "pfeffer"],
    "meeresfruechte": ["knoblauch", "chiliflocken", "zitrone", "petersilie", "ingwer", "koriander"],
    "gemuese": ["oregano", "thymian", "rosmarin", "knoblauch", "muskat", "kreuzkuemmel", "basilikum", "curry"],
    "kartoffel": ["rosmarin", "kuemmel", "paprikapulver", "muskat", "thymian", "petersilie", "knoblauch"],
    "huelsen": ["kreuzkuemmel", "koriander_gemahlen", "kurkuma", "curry", "chiliflocken", "ingwer", "lorbeer"],
    "ei": ["schnittlauch", "paprikapulver", "muskat", "chiliflocken", "petersilie", "pfeffer"],
    "tofu": ["ingwer", "knoblauch", "chiliflocken", "kurkuma", "curry", "sesam"],
    "pilze": ["thymian", "petersilie", "knoblauch", "muskat", "rosmarin", "pfeffer"],
    "reis": ["kurkuma", "kreuzkuemmel", "kardamom", "zimt", "lorbeer", "curry", "petersilie"],
    "nudeln": ["basilikum", "oregano", "knoblauch", "chiliflocken", "italienische_kraeuter", "pfeffer"],
}

# Salz und Pfeffer stecken in fast allem – für den Vergleich von Mischungen unwichtig
BANAL = {"salz", "pfeffer", "zucker"}
TL_JE_EINHEIT = {"TL": 1, "EL": 3, "Prise": 0.1, "Tasse": 48, "ml": 0.2, "l": 200, "fl oz": 6}


def in_tl(menge: Optional[float], einheit: Optional[str], dichte: float = 0.5) -> Optional[float]:
    """Gewürzmenge grob in Teelöffel (für den Vergleich mit Mischungen)."""
    if menge is None:
        return None
    if einheit in TL_JE_EINHEIT:
        return menge * TL_JE_EINHEIT[einheit]
    if einheit in ("g", "kg", "oz", "lb"):
        g = gramm(menge, einheit, "", None)
        return g / (5 * dichte) if g else None
    return None


def empfehlung(gruppe: Optional[str], speicher: LebensmittelSpeicher, schrank: set[str], im_rezept: set[str]) -> dict | None:
    if not gruppe or gruppe not in EMPFEHLUNGEN:
        return None
    liste = []
    for k in EMPFEHLUNGEN[gruppe]:
        lm = speicher.holen(k)
        if lm:
            liste.append({"schluessel": k, "name": lm.name, "im_schrank": k in schrank, "im_rezept": k in im_rezept})
    return {"gruppe": gruppe, "gruppe_name": GRUPPEN.get(gruppe, gruppe), "gewuerze": liste}


def _gewuerze_von(rezept: dict, speicher: LebensmittelSpeicher) -> dict[str, dict]:
    erg = {}
    for z in rezept.get("zutaten") or []:
        lm = speicher.holen(z.get("lebensmittel"))
        if lm and lm.gewuerz:
            erg[lm.schluessel] = {"zutat": z, "name": lm.name, "tl": in_tl(z.get("menge"), z.get("einheit"), lm.dichte)}
    return erg


def mischung_status(mischung: dict, speicher: LebensmittelSpeicher, schrank: set[str]) -> dict:
    """Kann ich diesen Rub aus meinem Gewürzschrank mischen?"""
    g = _gewuerze_von(mischung, speicher)
    fehlt = [v["name"] for k, v in g.items() if k not in schrank and k not in BANAL]
    return {"id": mischung["id"], "titel": mischung["titel"], "im_schrank": f"rezept:{mischung['id']}" in schrank,
            "gewuerze": [v["name"] for v in g.values()], "fehlt": fehlt, "mischbar": not fehlt}


def ersatz_vorschlaege(rezept: dict, mischungen: list[dict], speicher: LebensmittelSpeicher, schrank: set[str]) -> list[dict]:
    """Rub statt Einzelgewürze: welche gespeicherte Mischung deckt mehrere
    Gewürze des Rezepts ab? Menge = Summe der ersetzten Gewürze (in TL)."""
    eigene = _gewuerze_von(rezept, speicher)
    relevant = {k for k in eigene if k not in BANAL}
    if len(relevant) < 2:
        return []
    erg = []
    for m in mischungen:
        if m.get("id") == rezept.get("id"):
            continue
        mg = _gewuerze_von(m, speicher)
        gemeinsam = relevant & set(mg)
        if len(gemeinsam) < 2:
            continue
        tl = sum(eigene[k]["tl"] or 0 for k in gemeinsam | (BANAL & set(mg) & set(eigene)))
        erg.append({
            "mischung_id": m["id"], "mischung": m["titel"],
            "ersetzt": [eigene[k]["name"] for k in sorted(gemeinsam)],
            "ersetzt_zutaten": [eigene[k]["zutat"]["id"] for k in gemeinsam | (BANAL & set(mg) & set(eigene))],
            "menge_tl": round(tl * 4) / 4 if tl else None,
            "weiterhin": [eigene[k]["name"] for k in sorted(relevant - set(mg))],
            "zusaetzlich": [mg[k]["name"] for k in sorted(set(mg) - set(eigene) - BANAL)],
            "abdeckung": round(len(gemeinsam) * 100 / len(relevant)),
            "im_schrank": f"rezept:{m['id']}" in schrank,
        })
    return sorted(erg, key=lambda x: (-x["abdeckung"], -x["im_schrank"]))


def rub_selbst_mischen(rezept: dict, holen, speicher: LebensmittelSpeicher, schrank: set[str]) -> list[dict]:
    """Umgekehrt: Das Rezept verlangt einen verlinkten Rub – welche
    Einzelgewürze (in welcher Menge) ergeben die benötigte Menge?"""
    erg = []
    for z in rezept.get("zutaten") or []:
        if not z.get("rezept_id"):
            continue
        m = holen(int(z["rezept_id"]))
        if not m:
            continue
        bedarf_tl = in_tl(z.get("menge"), z.get("einheit"))
        teile = []
        summe_tl = 0.0
        for mz in m.get("zutaten") or []:
            lm = speicher.holen(mz.get("lebensmittel"))
            tl = in_tl(mz.get("menge"), mz.get("einheit"), lm.dichte if lm else 0.5)
            summe_tl += tl or 0
            teile.append((mz, lm, tl))
        faktor = (bedarf_tl / summe_tl) if bedarf_tl and summe_tl else None
        erg.append({
            "zutat_id": z["id"], "mischung_id": m["id"], "mischung": m["titel"],
            "im_schrank": f"rezept:{m['id']}" in schrank,
            "gewuerze": [{"name": mz["name"], "menge_tl": round(tl * faktor * 4) / 4 if (tl and faktor) else None,
                          "im_schrank": bool(lm and lm.schluessel in schrank)} for mz, lm, tl in teile],
        })
    return erg
