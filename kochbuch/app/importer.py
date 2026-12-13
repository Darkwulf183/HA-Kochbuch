"""Rezept-Import aus Links (CLAUDE.md 2.1, 4.0, 6).

Ablauf: Seite laden → schema.org/Recipe auslesen (recipe-scrapers) →
Zutaten in Menge/Einheit/Name zerlegen → Platzhalter {0001} in die Schritte
setzen → Entwurf zurückgeben. Gespeichert wird erst, wenn der Nutzer die
Grundportionen bestätigt hat.
"""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Optional
from urllib.parse import urlparse

import httpx
from recipe_scrapers import scrape_html

BRUECHE = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": 0.125}

# Schreibweisen → erlaubte Einheit (3.2). Längere Schlüssel zuerst prüfen.
EINHEIT_ALIAS = {
    "gramm": "g", "gr.": "g", "gr": "g", "g": "g",
    "kilogramm": "kg", "kilo": "kg", "kg": "kg",
    "milliliter": "ml", "ml": "ml",
    "liter": "l", "l": "l",
    "teelöffel": "TL", "tl.": "TL", "tl": "TL", "teaspoons": "TL", "teaspoon": "TL", "tsp.": "TL", "tsp": "TL",
    "esslöffel": "EL", "el.": "EL", "el": "EL", "tablespoons": "EL", "tablespoon": "EL", "tbsp.": "EL", "tbsp": "EL",
    "tassen": "Tasse", "tasse": "Tasse", "cups": "Tasse", "cup": "Tasse",
    "fl. oz.": "fl oz", "fl oz": "fl oz",
    "ounces": "oz", "ounce": "oz", "oz.": "oz", "oz": "oz",
    "pounds": "lb", "pound": "lb", "lbs": "lb", "lb": "lb",
    "prisen": "Prise", "prise": "Prise", "pinches": "Prise", "pinch": "Prise",
}
_ALIAS_SORTIERT = sorted(EINHEIT_ALIAS, key=len, reverse=True)

ZAHL = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?\s*[½¼¾⅓⅔⅛]?|[½¼¾⅓⅔⅛])"
MENGE_RE = re.compile(rf"^\s*(?P<zahl>{ZAHL})(?:\s*[-–]\s*{ZAHL})?\s*(?P<rest>.*)$")
DAUER_RE = re.compile(
    r"(?:(\d+)\s*[-–]\s*)?(\d+)\s*(Stunden|Stunde|Std\.?|hours?|hrs?|Minuten|Min\.?|minutes?|mins?)\b",
    re.I,
)


class ImportFehler(Exception):
    pass


def zahl_lesen(text: str) -> float:
    text = text.strip().replace(",", ".")
    wert = 0.0
    for z, w in BRUECHE.items():
        if z in text:
            wert += w
            text = text.replace(z, "").strip()
    if not text:
        return round(wert, 4)
    if " " in text:  # "1 1/2"
        ganz, bruch = text.split(None, 1)
        return round(float(ganz) + float(Fraction(bruch)) + wert, 4)
    if "/" in text:
        return round(float(Fraction(text)) + wert, 4)
    return round(float(text) + wert, 4)


def zutat_zerlegen(zeile: str) -> tuple[Optional[float], Optional[str], str]:
    """„500 g Rinderhack“ → (500, "g", "Rinderhack"); „2 Zwiebeln“ → (2, None, "Zwiebeln")."""
    zeile = " ".join(zeile.split())
    m = MENGE_RE.match(zeile)
    if not m:
        return None, None, zeile
    try:
        menge = zahl_lesen(m.group("zahl"))
    except (ValueError, ZeroDivisionError):
        return None, None, zeile
    rest = m.group("rest").strip()
    einheit = None
    low = rest.lower()
    for alias in _ALIAS_SORTIERT:
        if low.startswith(alias) and (len(low) == len(alias) or not low[len(alias)].isalpha()):
            einheit = EINHEIT_ALIAS[alias]
            rest = rest[len(alias):].lstrip(" .")
            break
    if rest.lower().startswith("of "):
        rest = rest[3:]
    return menge, einheit, rest or zeile


def portionen_lesen(yields: str) -> tuple[Optional[int], str]:
    """recipeYield → (Zahl oder None, Einheit)."""
    if not yields:
        return None, "Personen"
    m = re.search(r"\d+", yields)
    if not m or int(m.group()) < 1:
        return None, "Personen"
    low = yields.lower()
    einheit = "Personen"
    if any(w in low for w in ("stück", "item", "piece", "muffin", "cookie", "plätzchen")):
        einheit = "Stück"
    elif "blech" in low:
        einheit = "Blech"
    elif any(w in low for w in ("glas", "gläser", "jar")):
        einheit = "Glas"
    return int(m.group()), einheit


def timer_erkennen(text: str) -> Optional[int]:
    """Erste Zeitangabe im Text als Timer-Vorschlag (bei Spannen der obere Wert)."""
    m = DAUER_RE.search(text)
    if not m:
        return None
    wert = int(m.group(2))
    einheit = m.group(3).lower()
    sek = wert * 3600 if einheit.startswith(("st", "h")) else wert * 60
    return sek or None


def _suchwort(name: str) -> Optional[str]:
    """Kernwort einer Zutat: „Kartoffeln, festkochend“ → „Kartoffeln“."""
    kern = re.split(r"[,(]", name, maxsplit=1)[0].strip()
    woerter = re.findall(r"[\wÄÖÜäöüß-]+", kern)
    # kurze Wörter („Öl“, „Ei“) nur, wenn sie das ganze Kernwort sind
    lang = [w for w in woerter if len(w) >= 3] or [w for w in woerter if len(w) == 2 and len(woerter) == 1]
    return max(lang, key=len) if lang else None


def platzhalter_setzen(zutaten: list[dict], texte: list[str]) -> list[str]:
    """Erste Erwähnung jeder Zutat im Text durch {id} ersetzen (best effort,
    im Editor korrigierbar)."""
    texte = list(texte)
    for z in zutaten:
        wort = _suchwort(z["name"])
        if not wort:
            continue
        muster = re.compile(rf"(?<![\w{{]){re.escape(wort)}(?![\w}}])", re.I)
        for i, t in enumerate(texte):
            if muster.search(t):
                texte[i] = muster.sub("{" + z["id"] + "}", t, count=1)
                break
    return texte


def entwurf_aus_html(html: str, url: str) -> dict:
    try:
        s = scrape_html(html, org_url=url, supported_only=False)
    except Exception as e:  # noqa: BLE001 – recipe-scrapers wirft viele Typen
        raise ImportFehler(f"Auf der Seite wurde kein Rezept gefunden ({type(e).__name__}).") from e

    def feld(name, standard=None):
        try:
            return getattr(s, name)()
        except Exception:  # noqa: BLE001
            return standard

    titel = feld("title")
    if not titel:
        raise ImportFehler("Auf der Seite wurde kein Rezept gefunden.")

    zutaten = []
    for i, zeile in enumerate(feld("ingredients", []) or [], start=1):
        menge, einheit, name = zutat_zerlegen(zeile)
        zutaten.append({"id": f"{i:04d}", "menge": menge, "einheit": einheit, "name": name})

    texte = [t.strip() for t in (feld("instructions_list", []) or []) if t and t.strip()]
    texte = platzhalter_setzen(zutaten, texte)
    schritte = []
    for i, t in enumerate(texte, start=1):
        schritt = {"id": f"s{i}", "titel": f"Schritt {i}", "text": t}
        sek = timer_erkennen(t)
        if sek:
            schritt["timer_sekunden"] = sek
        schritte.append(schritt)

    portionen, einheit = portionen_lesen(str(feld("yields", "") or ""))
    return {
        "titel": titel.strip(),
        "beschreibung": (feld("description", "") or "").strip(),
        "notizen": "",
        "grund_portionen": portionen,  # None = nicht erkannt → Nutzer muss eintragen
        "portionen_einheit": einheit,
        "portionen_bestaetigt": False,
        "portionen_quelle": str(feld("yields", "") or ""),
        "bild": feld("image"),
        "quelle_url": url,
        "quelle_domain": urlparse(url).netloc.removeprefix("www."),
        "tags": [],
        "zutaten": zutaten,
        "schritte": schritte,
    }


async def entwurf_aus_url(url: str) -> dict:
    if urlparse(url).scheme not in ("http", "https"):
        raise ImportFehler("Bitte einen Link mit http:// oder https:// angeben.")
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=20,
            headers={"User-Agent": "Mozilla/5.0 (HA-Kochbuch Rezept-Import)"},
        ) as client:
            antwort = await client.get(url)
            antwort.raise_for_status()
    except httpx.HTTPError as e:
        raise ImportFehler(f"Seite konnte nicht geladen werden: {e}") from e
    return entwurf_aus_html(antwort.text, str(antwort.url))
