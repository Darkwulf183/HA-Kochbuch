"""Nährwerte, Nutri-Score, BE/KE, automatische Schlagworte und Profil-Ampel
(Release 2.0, CLAUDE.md 4.10–4.12).

Alles hier ist eine **Schätzung**: Die Lebensmitteldaten sind gerundete
Durchschnittswerte, Garverluste und Marken werden nicht berücksichtigt.
Die Ampel ist eine automatische Einschätzung und keine ärztliche Beratung.
"""

from __future__ import annotations

import re
from typing import Callable, Optional

from .einstellungen import Profil
from .lebensmittel import ALLERGENE, NAEHRSTOFFE, Lebensmittel, LebensmittelSpeicher, gramm, norm

HINWEIS_SCHAETZUNG = "Schätzung aus gerundeten Durchschnittswerten der Zutaten."
HINWEIS_PROFIL = "Automatische Einschätzung, keine ärztliche Beratung. Bitte Zutatenlisten der Produkte selbst prüfen."

# ---------------------------------------------------------------- Nutri-Score

def _punkte(wert: float, grenzen: list[float]) -> int:
    return sum(1 for g in grenzen if wert > g)


def nutri_score(je100: dict[str, float], anteil_ogh: float) -> dict:
    """Nutri-Score für allgemeine Lebensmittel nach dem Berechnungsschema von
    2023 (vereinfacht). je100: Nährwerte je 100 g, anteil_ogh: Anteil Obst,
    Gemüse und Hülsenfrüchte in Prozent."""
    kj = je100.get("kcal", 0) * 4.184
    n_energie = _punkte(kj, [335 * i for i in range(1, 11)])
    n_zucker = _punkte(je100.get("zucker", 0), [3.4, 6.8, 10, 14, 17, 20, 24, 27, 31, 34, 37, 41, 44, 48, 51])
    n_fett = _punkte(je100.get("ges_fett", 0), [float(i) for i in range(1, 11)])
    n_salz = _punkte(je100.get("salz", 0), [0.2 * i for i in range(1, 21)])
    negativ = n_energie + n_zucker + n_fett + n_salz
    p_ballast = _punkte(je100.get("ballaststoffe", 0), [3.0, 4.1, 5.2, 6.3, 7.4])
    p_eiweiss = _punkte(je100.get("eiweiss", 0), [2.4, 4.8, 7.2, 9.6, 12, 14, 17])
    p_ogh = 5 if anteil_ogh > 80 else 2 if anteil_ogh > 60 else 1 if anteil_ogh > 40 else 0
    positiv = p_ballast + p_ogh + (p_eiweiss if negativ < 11 else 0)
    punkte = negativ - positiv
    klasse = "A" if punkte <= 0 else "B" if punkte <= 2 else "C" if punkte <= 10 else "D" if punkte <= 18 else "E"
    return {"klasse": klasse, "punkte": punkte, "schaetzung": True}


# ---------------------------------------------------------------- Profil-Prüfung

def _trifft(begriff: str, zutat_name: str, lm: Optional[Lebensmittel]) -> bool:
    b = norm(begriff)
    if not b:
        return False
    texte = [norm(zutat_name)]
    if lm:
        texte += [norm(lm.name)] + [norm(x) for x in lm.synonyme]
        if b == lm.schluessel:
            return True
    muster = re.compile(rf"(?<![\wäöüß]){re.escape(b)}", re.I)
    return any(muster.search(t) for t in texte)


def histamin_stufe(profil: Profil, lm: Optional[Lebensmittel]) -> Optional[int]:
    if not lm:
        return None
    return profil.histamin_liste.get(lm.schluessel, lm.histamin)


def profil_pruefen(zutaten: list[dict], lms: dict[str, Optional[Lebensmittel]], profil: Profil) -> dict:
    """Ampel: rot (Allergie), gelb (Unverträglichkeit oder ungeprüft bei
    Allergie), grün. „Mag ich nicht“ ist eine dezente Markierung ohne Farbe."""
    treffer: dict[tuple[str, str], list[str]] = {}
    hinweise: dict[str, list[str]] = {}
    mag_nicht: list[str] = []
    ungeprueft: list[str] = []

    def merken(stufe, grund, name):
        liste = treffer.setdefault((stufe, grund), [])
        if name not in liste:
            liste.append(name)

    for z in zutaten:
        name = z.get("name", "")
        lm = lms.get(z["id"])
        if not lm and not z.get("rezept_id"):
            ungeprueft.append(name)
        for code in profil.allergien:
            if lm and code in lm.allergene:
                merken("rot", f"Allergie: {ALLERGENE.get(code, code)}", name)
        for eigen in profil.allergien_eigene:
            if _trifft(eigen, name, lm):
                merken("rot", f"Allergie: {eigen}", name)
        if profil.gluten and lm and "gluten" in lm.allergene:
            merken("gelb", "Gluten", name)
        if profil.laktose and lm and lm.laktose:
            merken("gelb", "Laktose", name)
        if profil.histamin:
            stufe = histamin_stufe(profil, lm)
            if stufe == 2:
                merken("gelb", "Histamin: meiden", name)
            elif stufe == 1:
                hinweise.setdefault("Histamin: nur kleine Mengen", []).append(name)
        for a in profil.ausloeser:
            if _trifft(a, name, lm):
                merken("gelb", f"Auslöser: {a}", name)
        for m in profil.mag_nicht:
            if _trifft(m, name, lm) and name not in mag_nicht:
                mag_nicht.append(name)

    hat_allergie = bool(profil.allergien or profil.allergien_eigene)
    if hat_allergie and ungeprueft:
        merken_liste = treffer.setdefault(("gelb", "Nicht geprüft (Zutat keinem Lebensmittel zugeordnet)"), [])
        merken_liste += [n for n in ungeprueft if n not in merken_liste]
    stufen = {s for s, _ in treffer}
    ampel = "rot" if "rot" in stufen else "gelb" if "gelb" in stufen else "gruen"
    if not profil.aktiv:
        ampel = None
    return {
        "ampel": ampel,
        "treffer": [{"stufe": s, "grund": g, "zutaten": n} for (s, g), n in
                    sorted(treffer.items(), key=lambda x: (x[0][0] != "rot", x[0][1]))],
        "hinweise": [{"grund": g, "zutaten": n} for g, n in hinweise.items()],
        "mag_nicht": mag_nicht,
        "ungeprueft": ungeprueft,
        "hinweis": HINWEIS_PROFIL,
    }


# ---------------------------------------------------------------- Rezept-Analyse

EIWEISS_GRUPPEN = {"rind", "schwein", "gefluegel", "lamm", "fisch", "meeresfruechte", "tofu", "ei", "huelsen"}


def _hauptgruppe(gruppen: dict[str, float]) -> Optional[str]:
    """Hauptzutat für Würzempfehlungen: Fleisch/Fisch/Tofu vor Beilagen."""
    if not gruppen:
        return None
    eiweiss = {k: v for k, v in gruppen.items() if k in EIWEISS_GRUPPEN and k != "ei"}
    if eiweiss:
        return max(eiweiss, key=eiweiss.get)
    return max(gruppen, key=gruppen.get)


def leer() -> dict[str, float]:
    return {k: 0.0 for k in NAEHRSTOFFE}


def rezept_analysieren(rezept: dict, speicher: LebensmittelSpeicher, profil: Profil,
                       rezept_holen: Optional[Callable[[int], Optional[dict]]] = None, _tiefe: int = 0) -> dict:
    """Nährwerte gesamt und pro Portion (für die Grundportionen), Abdeckung,
    Nutri-Score, BE/KE, Makro-Anteile, Schlagworte und Profil-Ampel."""
    gesamt = leer()
    masse = 0.0
    ogh_masse = 0.0
    fehlend: list[str] = []
    lms: dict[str, Optional[Lebensmittel]] = {}
    gewuerze: list[str] = []
    gruppen: dict[str, float] = {}
    pruefen: list[str] = []
    zutaten = rezept.get("zutaten") or []
    for z in zutaten:
        lm = speicher.holen(z.get("lebensmittel"))
        lms[z["id"]] = lm
        if z.get("pruefen"):
            pruefen.append(z.get("name", ""))
        je100: Optional[dict] = None
        ogh = False
        if lm:
            je100 = lm.naehrwerte
            ogh = lm.obst_gemuese
            if lm.gewuerz and lm.schluessel not in gewuerze:
                gewuerze.append(lm.schluessel)
        elif z.get("rezept_id") and rezept_holen and _tiefe < 2:
            # verlinkte Mischung (z. B. Rub): Nährwerte je 100 g aus deren Zutaten
            unter = rezept_holen(int(z["rezept_id"]))
            if unter:
                a = rezept_analysieren(unter, speicher, Profil(), rezept_holen, _tiefe + 1)
                if a["gramm"]:
                    je100 = {k: a["gesamt"][k] * 100 / a["gramm"] for k in NAEHRSTOFFE}
                for zz in unter.get("zutaten") or []:
                    lm2 = speicher.holen(zz.get("lebensmittel"))
                    lms[f"{z['id']}:{zz['id']}"] = lm2
        g = gramm(z.get("menge"), z.get("einheit"), z.get("name", ""), lm)
        if g is None and z.get("rezept_id") and z.get("menge") is not None:
            g = gramm(z.get("menge"), z.get("einheit"), z.get("name", ""), Lebensmittel(name="x", dichte=0.5))
        if je100 is None or g is None:
            if z.get("menge") is not None or not lm:
                fehlend.append(z.get("name", ""))
            continue
        masse += g
        if ogh:
            ogh_masse += g
        if lm and lm.gruppe and not lm.gewuerz:
            gruppen[lm.gruppe] = gruppen.get(lm.gruppe, 0) + g
        for k in NAEHRSTOFFE:
            gesamt[k] += je100.get(k, 0) * g / 100

    portionen = max(1, int(rezept.get("grund_portionen") or 1))
    portion = {k: v / portionen for k, v in gesamt.items()}
    berechnet = len(zutaten) - len(fehlend)
    zuverlaessig = bool(zutaten) and len(fehlend) <= max(1, len(zutaten) // 5)
    ergebnis: dict = {
        "gesamt": {k: round(v, 1) for k, v in gesamt.items()},
        "portion": {k: round(v, 1) for k, v in portion.items()},
        "gramm": round(masse),
        "portion_gramm": round(masse / portionen),
        "abdeckung": {"berechnet": berechnet, "gesamt": len(zutaten), "fehlend": fehlend, "zuverlaessig": zuverlaessig},
        "pruefen": pruefen,
        "nutri_score": None,
        "be": round(portion["kh"] / 12, 1),
        "ke": round(portion["kh"] / 10, 1),
        "makros": {},
        "auto_tags": [],
        "gewuerze": gewuerze,
        "gruppe": _hauptgruppe(gruppen),
        "hinweis": HINWEIS_SCHAETZUNG,
    }
    energie = portion["eiweiss"] * 4 + portion["kh"] * 4 + portion["fett"] * 9
    if energie > 0:
        ergebnis["makros"] = {
            "eiweiss": round(portion["eiweiss"] * 4 * 100 / energie),
            "kh": round(portion["kh"] * 4 * 100 / energie),
            "fett": round(portion["fett"] * 9 * 100 / energie),
        }
    if masse > 0 and zuverlaessig and rezept.get("art", "gericht") != "mischung":
        je100 = {k: v * 100 / masse for k, v in gesamt.items()}
        ergebnis["nutri_score"] = nutri_score(je100, ogh_masse * 100 / masse)
    if zuverlaessig and portion["kcal"] > 0 and rezept.get("art", "gericht") != "mischung":
        tags = []
        if ergebnis["makros"].get("eiweiss", 0) >= 25 and portion["eiweiss"] >= 20:
            tags.append("High Protein")
        if portion["kh"] <= 20:
            tags.append("Low Carb")
        if portion["kcal"] < 500:
            tags.append("unter 500 kcal")
        ergebnis["auto_tags"] = tags
    # Unterzutaten verlinkter Mischungen (Rubs) werden mitgeprüft
    unter = [{"id": k, "name": lm.name} for k, lm in lms.items() if ":" in k and lm]
    p = profil_pruefen(zutaten + unter, lms, profil)
    namen = {z.get("name") for z in zutaten}
    p["ungeprueft"] = [n for n in p["ungeprueft"] if n in namen]
    ergebnis["profil"] = p
    return ergebnis
