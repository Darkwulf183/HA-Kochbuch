"""Ersatzvorschläge passend zum Profil (Release 2.0, CLAUDE.md 4.13).

Ohne KI gibt es eine feste Liste bewährter Austauschzutaten. Mit KI werden
zusätzlich Vorschläge für alles gesucht, was die Liste nicht abdeckt (z. B.
„mag ich nicht“). Der Nutzer wählt in der Vorschau: Original behalten,
ersetzen oder als Variante speichern.
"""

from __future__ import annotations

from typing import Optional

from .einstellungen import Profil
from .lebensmittel import ALLERGENE, LebensmittelSpeicher
from .naehrwerte import histamin_stufe, profil_pruefen

# (Grund, Lebensmittel-Schlüssel) → (Ersatzname, Ersatz-Schlüssel, Mengenfaktor)
TABELLE: dict[tuple[str, str], tuple[str, Optional[str], float]] = {
    ("gluten", "mehl"): ("glutenfreies Mehl (z. B. Reismehl-Mischung)", "reismehl", 1),
    ("gluten", "paniermehl"): ("glutenfreies Paniermehl", "paniermehl_gf", 1),
    ("gluten", "nudeln"): ("glutenfreie Nudeln", "nudeln_gf", 1),
    ("gluten", "sojasosse"): ("Tamari (glutenfreie Sojasoße)", "tamari", 1),
    ("gluten", "bulgur"): ("Quinoa", "quinoa", 1),
    ("gluten", "haferflocken"): ("glutenfreie Haferflocken", None, 1),
    ("gluten", "toastbrot"): ("glutenfreies Toastbrot", None, 1),
    ("gluten", "broetchen"): ("glutenfreie Brötchen", None, 1),
    ("gluten", "brot"): ("glutenfreies Brot", None, 1),
    ("gluten", "tortilla"): ("Maistortillas", None, 1),
    ("gluten", "blaetterteig"): ("glutenfreier Teig", None, 1),
    ("gluten", "gnocchi"): ("glutenfreie Gnocchi", None, 1),
    ("gluten", "bier"): ("glutenfreies Bier", None, 1),
    ("gluten", "hafermilch"): ("Mandeldrink (glutenfrei)", None, 1),
    ("laktose", "milch"): ("laktosefreie Milch", "milch_laktosefrei", 1),
    ("laktose", "sahne"): ("laktosefreie Sahne", None, 1),
    ("laktose", "schmand"): ("laktosefreier Schmand / Crème fraîche", None, 1),
    ("laktose", "joghurt"): ("laktosefreier Joghurt", None, 1),
    ("laktose", "quark"): ("laktosefreier Quark", None, 1),
    ("laktose", "frischkaese"): ("laktosefreier Frischkäse", None, 1),
    ("laktose", "butter"): ("Butterschmalz (praktisch laktosefrei)", "butterschmalz", 0.85),
    ("laktose", "mozzarella"): ("laktosefreier Mozzarella", None, 1),
    ("milch", "milch"): ("Haferdrink", "hafermilch", 1),
    ("milch", "milch_laktosefrei"): ("Haferdrink", "hafermilch", 1),
    ("milch", "sahne"): ("Hafer-Kochcreme oder Kokosmilch", "kokosmilch", 1),
    ("milch", "butter"): ("Margarine (milchfrei)", "margarine", 1),
    ("milch", "butterschmalz"): ("Pflanzenöl", "oel", 0.9),
    ("milch", "joghurt"): ("Pflanzenjoghurt (z. B. Kokos)", None, 1),
    ("milch", "gouda"): ("vegane Käsealternative", None, 1),
    ("milch", "parmesan"): ("Hefeflocken", None, 0.5),
    # 4. Wert (optional): neue Einheit – je Ei 1 EL Leinsamen
    ("ei", "ei"): ("gemahlene Leinsamen, mit 3 EL Wasser je EL verrührt (Eiersatz)", "leinsamen", 1, "EL"),
    ("nuss", "mandeln"): ("gemahlene Sonnenblumenkerne", "leinsamen", 1),
    ("nuss", "haselnuesse"): ("Sonnenblumenkerne oder Kürbiskerne", "leinsamen", 1),
    ("erdnuss", "erdnuesse"): ("Sonnenblumenkernmus", "leinsamen", 1),
    ("sesam", "sesam"): ("Sonnenblumenkerne", "leinsamen", 1),
    ("soja", "sojasosse"): ("Kokos-Aminos (sojafrei)", None, 1),
    ("fisch", "worcestershire"): ("Sojasoße", "sojasosse", 0.7),
    ("senf", "senf"): ("etwas Meerrettich oder Essig", None, 0.5),
    ("histamin", "essig"): ("Zitronensaft – Verträglichkeit selbst prüfen", "zitronensaft", 1),
    ("histamin", "sojasosse"): ("Salz und etwas Kokos-Aminos", None, 1),
    ("histamin", "parmesan"): ("junger Gouda oder Mozzarella", "mozzarella", 1),
    ("histamin", "wein"): ("Brühe mit einem Spritzer Apfelsaft", "bruehe", 1),
}


def vorschlaege(rezept: dict, speicher: LebensmittelSpeicher, profil: Profil) -> dict:
    """Betroffene Zutaten aus dem Profil + passende Ersatzzutaten aus der Tabelle."""
    erg: list[dict] = []
    offen: list[dict] = []
    for z in rezept.get("zutaten") or []:
        lm = speicher.holen(z.get("lebensmittel"))
        gruende: list[tuple[str, str]] = []  # (Schlüssel für Tabelle, Text)
        if lm:
            for code in profil.allergien:
                if code in lm.allergene:
                    gruende.append((code, f"Allergie: {ALLERGENE.get(code, code)}"))
            if profil.gluten and "gluten" in lm.allergene:
                gruende.append(("gluten", "Gluten"))
            if profil.laktose and lm.laktose:
                gruende.append(("laktose", "Laktose"))
            if profil.histamin and histamin_stufe(profil, lm) == 2:
                gruende.append(("histamin", "Histamin"))
        einzel = profil_pruefen([z], {z["id"]: lm}, profil)
        for t in einzel["treffer"]:
            if t["grund"].startswith(("Allergie: ", "Auslöser: ")) and not any(g[1] == t["grund"] for g in gruende):
                gruende.append(("", t["grund"]))
        for m in einzel["mag_nicht"]:
            gruende.append(("", "mag ich nicht"))
        if not gruende:
            continue
        treffer = None
        for code, text in gruende:
            if lm and (code, lm.schluessel) in TABELLE:
                name, schl, faktor, *einheit = TABELLE[(code, lm.schluessel)]
                treffer = {"zutat_id": z["id"], "zutat": z["name"], "grund": text, "ersatz": name,
                           "lebensmittel": schl, "faktor": faktor, "quelle": "liste"}
                if einheit:
                    treffer["einheit"] = einheit[0]
                break
        if treffer:
            erg.append(treffer)
        else:
            offen.append({"zutat_id": z["id"], "zutat": z["name"], "grund": ", ".join(t for _, t in gruende)})
    return {"vorschlaege": erg, "ohne_vorschlag": offen}


KI_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["vorschlaege"],
    "properties": {"vorschlaege": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["zutat_id", "ersatz", "faktor", "begruendung"],
        "properties": {
            "zutat_id": {"type": "string"},
            "ersatz": {"type": "string", "description": "Name der Ersatzzutat, wie er in der Zutatenliste stehen soll"},
            "faktor": {"type": "number", "description": "Mengenfaktor gegenüber dem Original, meist 1"},
            "begruendung": {"type": "string", "description": "ein kurzer Satz"},
        }}}},
}

KI_ANWEISUNG = """Du hilfst in einer Koch-App, Zutaten eines Rezepts zu ersetzen, weil sie nicht zum Profil der Nutzer passen (Allergie, Unverträglichkeit oder Abneigung). Antworte auf Deutsch als JSON nach dem Schema.
Regeln:
- Schlage nur für die genannten Zutaten einen Ersatz vor, je Zutat höchstens einen.
- Der Ersatz muss im Rezept funktionieren (Geschmack, Konsistenz, Garzeit) und darf selbst nicht gegen das Profil verstoßen.
- Bevorzuge Zutaten, die man im normalen Supermarkt bekommt.
- faktor: Mengenverhältnis zum Original (1 = gleiche Menge).
- Keine medizinischen Aussagen oder Versprechen. Wenn es keinen sinnvollen Ersatz gibt, lass die Zutat weg (kein Eintrag)."""


def ki_prompt(rezept: dict, betroffen: list[dict], profil_text: str) -> str:
    zutaten = "\n".join(f"- {z['id']}: {z.get('menge') or ''} {z.get('einheit') or ''} {z['name']}".replace("  ", " ")
                        for z in rezept.get("zutaten") or [])
    liste = "\n".join(f"- {b['zutat_id']} ({b['zutat']}): {b['grund']}" for b in betroffen)
    return (f"Rezept: {rezept.get('titel')}\nZutaten:\n{zutaten}\n\nProfil: {profil_text}\n\n"
            f"Bitte Ersatz für diese Zutaten:\n{liste}")


def profil_text(profil: Profil) -> str:
    teile = []
    if profil.allergien or profil.allergien_eigene:
        teile.append("Allergien: " + ", ".join(profil.allergien + profil.allergien_eigene))
    for k, t in (("gluten", "Gluten"), ("laktose", "Laktose"), ("histamin", "Histamin")):
        if getattr(profil, k):
            teile.append(f"Unverträglichkeit {t}")
    if profil.ausloeser:
        teile.append("weitere Auslöser: " + ", ".join(profil.ausloeser))
    if profil.mag_nicht:
        teile.append("mag nicht: " + ", ".join(profil.mag_nicht))
    if profil.diabetes:
        teile.append("Diabetes (Kohlenhydrate im Blick)")
    return "; ".join(teile) or "keine Angaben"


def anwenden(rezept: dict, auswahl: list[dict]) -> dict:
    """Gewählte Ersatzzutaten ins Rezept übernehmen (IDs bleiben, damit die
    Platzhalter im Text weiter passen)."""
    neu = {**rezept, "zutaten": [dict(z) for z in rezept.get("zutaten") or []]}
    nach_id = {z["id"]: z for z in neu["zutaten"]}
    for a in auswahl:
        z = nach_id.get(a.get("zutat_id"))
        if not z or not a.get("ersatz"):
            continue
        z["name"] = a["ersatz"]
        z["lebensmittel"] = a.get("lebensmittel")  # None → wird neu zugeordnet
        z["pruefen"] = False
        f = a.get("faktor") or 1
        if z.get("menge") is not None and f != 1:
            z["menge"] = round(z["menge"] * f, 2)
        if a.get("einheit"):
            z["einheit"] = a["einheit"]
    return neu
