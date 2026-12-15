"""„Was koche ich heute?“ (Release 2.0, CLAUDE.md 4.13).

Zuerst sortiert die App selbst (ohne KI): Profil (Allergien raus,
Unverträglichkeiten und „mag ich nicht“ nach hinten), verfügbare Zeit,
Vorräte, lange nicht gekocht, Fitnessziel. Ist ein KI-Dienst eingerichtet,
wählt die KI aus den besten Kandidaten drei aus und begründet sie – oder
schlägt ein neues Rezept vor, das man nach der Vorschau speichern kann.
"""

from __future__ import annotations

import time
from datetime import date
from typing import Optional

from .lebensmittel import LebensmittelSpeicher, norm

MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


def geschaetzte_dauer(rezept: dict, statistik: Optional[dict] = None) -> int:
    """Eigene Durchschnittszeit (Kochsitzungen) oder Schätzung: Timer + 5 min je Schritt."""
    if statistik and statistik.get("anzahl") and statistik.get("durchschnitt"):
        return int(statistik["durchschnitt"])
    schritte = rezept.get("schritte") or []
    return sum(s.get("timer_sekunden") or 0 for s in schritte) + 300 * len(schritte)


def vorraete_liste(text: str) -> list[str]:
    import re
    return [norm(x) for x in re.split(r"[,;\n]+", text or "") if norm(x)]


def bewerten(rezepte: list[dict], analysen: dict[int, dict], statistiken: dict[int, dict], zuletzt: dict[int, float],
             speicher: LebensmittelSpeicher, vorraete: list[str], minuten: Optional[int], ziel_kcal_mahlzeit: Optional[float]) -> list[dict]:
    jetzt = time.time()
    vorrat_schluessel = set()
    for v in vorraete:
        s, _ = speicher.zuordnen(v)
        if s:
            vorrat_schluessel.add(s)
    erg = []
    for r in rezepte:
        if r.get("art") == "mischung":
            continue
        a = analysen.get(r["id"]) or {}
        p = a.get("profil") or {}
        if p.get("ampel") == "rot":
            continue
        dauer = geschaetzte_dauer(r, statistiken.get(r["id"]))
        if minuten and dauer > minuten * 60 * 1.1:
            continue
        punkte, gruende = 0.0, []
        tage = (jetzt - zuletzt[r["id"]]) / 86400 if r["id"] in zuletzt else None
        if tage is None:
            punkte += 3
            gruende.append("noch nie gekocht")
        else:
            punkte += min(tage / 7, 6)
            if tage >= 14:
                gruende.append(f"zuletzt vor {int(tage)} Tagen")
        treffer = []
        for z in r.get("zutaten") or []:
            if z.get("lebensmittel") in vorrat_schluessel or any(v and v in norm(z["name"]) for v in vorraete):
                if z["name"] not in treffer:
                    treffer.append(z["name"])
        if vorraete:
            punkte += 2.5 * len(treffer)
            if treffer:
                gruende.append("nutzt " + ", ".join(t.split(",")[0] for t in treffer[:4]))
        if p.get("ampel") == "gelb":
            punkte -= 4
        if p.get("mag_nicht"):
            punkte -= 3
        kcal = (a.get("portion") or {}).get("kcal")
        if ziel_kcal_mahlzeit and kcal:
            abweichung = abs(kcal - ziel_kcal_mahlzeit) / ziel_kcal_mahlzeit
            punkte += max(0, 2 - 4 * abweichung)
            if abweichung < 0.2:
                gruende.append("passt zu deinem Kalorienziel")
        erg.append({"id": r["id"], "titel": r["titel"], "bild": r.get("bild"), "punkte": round(punkte, 2),
                    "dauer_min": round(dauer / 60), "kcal": round(kcal) if kcal else None,
                    "ampel": p.get("ampel"), "mag_nicht": p.get("mag_nicht") or [], "gruende": gruende,
                    "vorrat_treffer": treffer, "tage": None if tage is None else int(tage)})
    return sorted(erg, key=lambda x: -x["punkte"])


KI_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["vorschlaege", "passt_nichts", "kommentar"],
    "properties": {
        "vorschlaege": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["rezept_id", "begruendung"],
            "properties": {"rezept_id": {"type": "integer"}, "begruendung": {"type": "string"}}}},
        "passt_nichts": {"type": "boolean"},
        "kommentar": {"type": "string"},
    },
}

KI_ANWEISUNG = """Du bist die Kochberatung einer privaten Rezept-App. Wähle aus der Liste eigener Rezepte bis zu drei passende für heute aus und begründe jede Wahl in einem kurzen, freundlichen Satz auf Deutsch (Du-Form). Berücksichtige: Profil (Allergien und Unverträglichkeiten sind bereits herausgefiltert; „mag nicht“ vermeiden), Vorräte, verfügbare Zeit, Fitnessziele, Jahreszeit und Wetter, und bevorzuge Rezepte, die lange nicht gekocht wurden. Nutze nur rezept_id-Werte aus der Liste. Passt wirklich nichts, setze passt_nichts auf true. Keine medizinischen Aussagen."""

NEU_ANWEISUNG = """Erfinde ein alltagstaugliches Rezept für eine private Koch-App, passend zu den Angaben (Vorräte bevorzugt verwenden, Profil strikt einhalten: Allergene und Unverträglichkeiten vermeiden, „mag nicht“ weglassen; Zeitrahmen einhalten). Gib es als JSON nach dem Schema zurück, auf Deutsch.
Regeln: Jede Zutat hat eine 4-stellige ID („0001“ …) und wird im Schritttext über den Platzhalter {0001} referenziert (der Platzhalter wird als „Menge Einheit Name“ angezeigt). Stückzutaten ohne Einheit. Erlaubte Einheiten: g, kg, ml, l, TL, EL, Tasse, Prise. Gewürze mit konkreter Startmenge. Kurze Schritttitel (2–3 Wörter), timer_sekunden nur bei Warte-, Gar-, Back- oder Ruhezeiten. grund_portionen angeben. unsicher: leere Liste. Keine medizinischen Aussagen."""


def kontext_text(vorraete: list[str], minuten: Optional[int], wetter: Optional[str], profil_text: str,
                 ziel_kcal_mahlzeit: Optional[float], hinweis: str) -> str:
    heute = date.today()
    teile = [f"Heute: {heute.strftime('%d.%m.%Y')} ({MONATE[heute.month - 1]})"]
    if wetter:
        teile.append(f"Wetter: {wetter}")
    teile.append(f"Zeit: {f'höchstens {minuten} Minuten' if minuten else 'egal'}")
    teile.append(f"Vorräte: {', '.join(vorraete) if vorraete else 'keine Angabe'}")
    teile.append(f"Profil: {profil_text}")
    if ziel_kcal_mahlzeit:
        teile.append(f"Kalorienziel pro Mahlzeit: etwa {round(ziel_kcal_mahlzeit)} kcal")
    if hinweis:
        teile.append(f"Wunsch: {hinweis}")
    return "\n".join(teile)
