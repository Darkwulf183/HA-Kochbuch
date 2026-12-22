"""API-Endpunkte von Release 2.0: Lebensmittel, Nährwerte, Profil-Ersatz,
Gewürze, „Was koche ich heute?“, Meal-Prep, Tagesbilanz, Kochstart,
REST-Endpunkte für Home Assistant und Import aus anderen Apps.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ersatz, fremdimport, gewuerze, ki, vorschlag
from .dateien import DateiFehler, webbild_laden
from .ha import HAFehler, HomeAssistant
from .lebensmittel import ABTEILUNGEN, ALLERGENE, GRUPPEN, NAEHRSTOFFE, Lebensmittel, LebensmittelSpeicher, zutaten_zuordnen
from .migration import offene_nachzuordnen
from .models import RezeptBasis
from .naehrwerte import rezept_analysieren
from .organisation import PlanEintrag

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------- Hilfen

def lm(request: Request) -> LebensmittelSpeicher:
    return request.app.state.lebensmittel


def einst(request: Request):
    return request.app.state.einst.laden()


def rezept_dict(request: Request, rid: int) -> Optional[dict]:
    r = request.app.state.db.holen(rid)
    return r.model_dump() if r else None


def analyse(request: Request, r: dict) -> dict:
    return rezept_analysieren(r, lm(request), einst(request).profil, lambda i: rezept_dict(request, i))


def _rezept_oder_404(request: Request, rid: int) -> dict:
    r = rezept_dict(request, rid)
    if not r:
        raise HTTPException(404, "Rezept nicht gefunden")
    return r


def _ha(request: Request) -> HomeAssistant:
    e = einst(request)
    return HomeAssistant(e.ha_url, e.ha_token, transport=request.app.state.ha_transport)


# ---------------------------------------------------------------- Lebensmittel

@router.get("/lebensmittel")
async def lebensmittel_liste(request: Request):
    return [x.model_dump() for x in lm(request).alle().values()]


@router.get("/lebensmittel/info")
async def lebensmittel_info():
    return {"allergene": ALLERGENE, "abteilungen": ABTEILUNGEN, "gruppen": GRUPPEN, "naehrstoffe": NAEHRSTOFFE}


@router.put("/lebensmittel")
async def lebensmittel_speichern(daten: Lebensmittel, request: Request):
    neu = lm(request).speichern(daten).model_dump()
    # Rezepte mit bisher offenen Zutaten (z. B. „Coca-Cola“) gleich mit zuordnen
    neu["nachzugeordnet"] = offene_nachzuordnen(request.app.state.db, lm(request))
    return neu


@router.delete("/lebensmittel/{schluessel}", status_code=204)
async def lebensmittel_loeschen(schluessel: str, request: Request):
    if not lm(request).loeschen(schluessel):
        raise HTTPException(404, "Lebensmittel nicht gefunden")


class NameAnfrage(BaseModel):
    name: str = Field(min_length=1, max_length=200)


@router.post("/lebensmittel/zuordnen")
async def lebensmittel_zuordnen(a: NameAnfrage, request: Request):
    schluessel, sicher = lm(request).zuordnen(a.name)
    return {"schluessel": schluessel, "sicher": sicher}


LM_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["name", "abteilung", "naehrwerte", "allergene", "histamin", "stueck_g", "dichte", "gewuerz", "obst_gemuese", "laktose", "hinweis"],
    "properties": {
        "name": {"type": "string"},
        "abteilung": {"type": "string", "enum": list(ABTEILUNGEN)},
        "naehrwerte": {"type": "object", "additionalProperties": False, "required": list(NAEHRSTOFFE),
                       "properties": {k: {"type": "number"} for k in NAEHRSTOFFE}},
        "allergene": {"type": "array", "items": {"type": "string", "enum": list(ALLERGENE)}},
        "histamin": {"type": "integer", "description": "0 verträglich, 1 kleine Mengen, 2 meiden"},
        "stueck_g": {"type": ["number", "null"], "description": "Gewicht eines Stücks in g, falls man es stückweise kauft"},
        "dichte": {"type": "number", "description": "g pro ml (Wasser 1, Mehl 0.55, gemahlene Gewürze 0.5)"},
        "gewuerz": {"type": "boolean"}, "obst_gemuese": {"type": "boolean"}, "laktose": {"type": "boolean"},
        "hinweis": {"type": "string"},
    },
}


@router.post("/ki/lebensmittel")
async def ki_lebensmittel(a: NameAnfrage, request: Request):
    """Nährwerte eines unbekannten Lebensmittels von der KI schätzen lassen –
    nur als Vorschlag für das Formular, gespeichert wird erst nach Prüfung."""
    system = ("Du schätzt für eine private Koch-App typische Durchschnittswerte eines Lebensmittels je 100 g "
              "(roh, essbarer Anteil). Antworte als JSON nach Schema. Allergene nach den 14 EU-Hauptallergenen "
              "(Codes aus dem Schema). Keine Markenwerte. Bei Unsicherheit im Feld hinweis erwähnen.")

    def pruefer(roh):
        return [] if isinstance(roh.get("naehrwerte"), dict) else ["naehrwerte fehlt"]
    try:
        roh = await ki.json_anfrage(einst(request), system, f"Lebensmittel: {a.name}", LM_SCHEMA, pruefer=pruefer,
                                    transport=request.app.state.ki_transport)
    except ki.KIFehler as e:
        raise HTTPException(422, str(e)) from e
    merkmale = ("G" if roh.get("gewuerz") else "") + ("O" if roh.get("obst_gemuese") else "") + ("L" if roh.get("laktose") else "")
    return {"name": roh.get("name") or a.name, "abteilung": roh.get("abteilung", "sonstiges"),
            "naehrwerte": {k: round(float(roh["naehrwerte"].get(k, 0)), 1) for k in NAEHRSTOFFE},
            "allergene": [x for x in roh.get("allergene", []) if x in ALLERGENE],
            "histamin": min(2, max(0, int(roh.get("histamin") or 0))), "stueck_g": roh.get("stueck_g"),
            "dichte": roh.get("dichte") or 1, "merkmale": merkmale, "hinweis": roh.get("hinweis", ""), "ki_dienst": roh.get("_dienst")}


# ---------------------------------------------------------------- Analyse, Umstellung, Sicherungen

@router.post("/analyse")
async def analyse_entwurf(daten: dict, request: Request):
    """Nährwerte/Ampel für einen Entwurf (Editor, Import-Vorschau)."""
    zutaten = [dict(z) for z in daten.get("zutaten") or [] if isinstance(z, dict) and z.get("name")]
    for i, z in enumerate(zutaten):
        z.setdefault("id", f"{i + 1:04d}")
    zutaten_zuordnen(zutaten, lm(request))
    r = {**daten, "zutaten": zutaten, "grund_portionen": daten.get("grund_portionen") or 1}
    return {"analyse": analyse(request, r), "zutaten": zutaten}


@router.get("/migration")
async def migration(request: Request):
    db = request.app.state.db
    bericht = db.meta("migration_2_0")
    return {"bericht": json.loads(bericht) if bericht else None, "gesehen": db.meta("migration_2_0_gesehen") == "1"}


@router.post("/migration/gesehen")
async def migration_gesehen(request: Request):
    request.app.state.db.meta_setzen("migration_2_0_gesehen", "1")
    return {"ok": True}


def _sicherungsordner(request: Request):
    return request.app.state.datenordner / "sicherungen"


@router.get("/sicherungen")
async def sicherungen(request: Request):
    ordner = _sicherungsordner(request)
    if not ordner.exists():
        return []
    return [{"name": p.name, "groesse": p.stat().st_size} for p in sorted(ordner.glob("*.zip"), reverse=True)]


@router.get("/sicherungen/{name}")
async def sicherung_datei(name: str, request: Request):
    import re
    if not re.fullmatch(r"[\w.\-]+\.zip", name):
        raise HTTPException(404, "Nicht gefunden")
    p = _sicherungsordner(request) / name
    if not p.exists():
        raise HTTPException(404, "Nicht gefunden")
    return FileResponse(p, media_type="application/zip", filename=name)


# ---------------------------------------------------------------- Ersatz passend zum Profil

class ErsatzAnfrage(BaseModel):
    rezept: Optional[dict] = None
    rezept_id: Optional[int] = None
    ki: bool = False


@router.post("/ersatz")
async def ersatz_vorschlaege(a: ErsatzAnfrage, request: Request):
    r = a.rezept or (_rezept_oder_404(request, a.rezept_id) if a.rezept_id else None)
    if not r:
        raise HTTPException(422, "Kein Rezept angegeben")
    r = {**r, "zutaten": [dict(z) for z in r.get("zutaten") or []]}
    zutaten_zuordnen(r["zutaten"], lm(request))
    e = einst(request)
    erg = ersatz.vorschlaege(r, lm(request), e.profil)
    erg["ki_moeglich"] = ki.eingerichtet(e)
    if a.ki and erg["ohne_vorschlag"] and ki.eingerichtet(e):
        ids = {b["zutat_id"] for b in erg["ohne_vorschlag"]}

        def pruefer(roh):
            return [f"Unbekannte zutat_id {v.get('zutat_id')}" for v in roh.get("vorschlaege", []) if v.get("zutat_id") not in ids]
        try:
            roh = await ki.json_anfrage(e, ersatz.KI_ANWEISUNG, ersatz.ki_prompt(r, erg["ohne_vorschlag"], ersatz.profil_text(e.profil)),
                                        ersatz.KI_SCHEMA, pruefer=pruefer, transport=request.app.state.ki_transport)
        except ki.KIFehler as f:
            erg["ki_fehler"] = str(f)
        else:
            namen = {z["id"]: z["name"] for z in r["zutaten"]}
            gruende = {b["zutat_id"]: b["grund"] for b in erg["ohne_vorschlag"]}
            for v in roh.get("vorschlaege", []):
                erg["vorschlaege"].append({"zutat_id": v["zutat_id"], "zutat": namen.get(v["zutat_id"], ""),
                                           "grund": gruende.get(v["zutat_id"], ""), "ersatz": v["ersatz"],
                                           "lebensmittel": None, "faktor": v.get("faktor") or 1,
                                           "begruendung": v.get("begruendung", ""), "quelle": "ki"})
            erledigt = {v["zutat_id"] for v in roh.get("vorschlaege", [])}
            erg["ohne_vorschlag"] = [b for b in erg["ohne_vorschlag"] if b["zutat_id"] not in erledigt]
            erg["ki_dienst"] = roh.get("_dienst")
    return erg


class ErsatzAnwenden(BaseModel):
    rezept_id: int
    auswahl: list[dict]
    als_variante: bool = True
    titel: Optional[str] = None


@router.post("/ersatz/anwenden")
async def ersatz_anwenden(a: ErsatzAnwenden, request: Request):
    r = _rezept_oder_404(request, a.rezept_id)
    neu = ersatz.anwenden(r, a.auswahl)
    zutaten_zuordnen(neu["zutaten"], lm(request))
    basis = RezeptBasis(**{k: v for k, v in neu.items() if k in RezeptBasis.model_fields})
    db = request.app.state.db
    if a.als_variante:
        basis.titel = (a.titel or f"{r['titel']} (Variante)").strip()
        basis.variante_von = r["id"]
        basis.zuletzt_gewaehlte_portionen = None
        erg = db.anlegen(basis).model_dump()
    else:
        erg = db.speichern(r["id"], basis).model_dump()
    erg["analyse"] = analyse(request, erg)
    return erg


# ---------------------------------------------------------------- Gewürze

def _mischungen(request: Request) -> list[dict]:
    return [r.model_dump() for r in request.app.state.db.alle() if r.art == "mischung"]


@router.get("/gewuerze")
async def gewuerze_uebersicht(request: Request):
    e = einst(request)
    schrank = set(e.gewuerzschrank)
    liste = [{"schluessel": x.schluessel, "name": x.name, "im_schrank": x.schluessel in schrank, "eigen": x.eigen}
             for x in lm(request).alle().values() if x.gewuerz]
    mischungen = [gewuerze.mischung_status(m, lm(request), schrank) for m in _mischungen(request)]
    return {"gewuerze": liste, "mischungen": mischungen, "schrank": sorted(schrank),
            "empfehlungen": {g: [lm(request).holen(k).name for k in ks if lm(request).holen(k)]
                             for g, ks in gewuerze.EMPFEHLUNGEN.items()}, "gruppen": GRUPPEN}


class Schrank(BaseModel):
    schrank: list[str]


@router.put("/gewuerze/schrank")
async def gewuerzschrank(s: Schrank, request: Request):
    request.app.state.einst.speichern({"gewuerzschrank": sorted(set(s.schrank))})
    return {"schrank": sorted(set(s.schrank))}


@router.get("/rezepte/{rid}/gewuerze")
async def rezept_gewuerze(rid: int, request: Request):
    r = _rezept_oder_404(request, rid)
    e = einst(request)
    schrank = set(e.gewuerzschrank)
    a = analyse(request, r)
    return {
        "empfehlung": gewuerze.empfehlung(a.get("gruppe"), lm(request), schrank, set(a.get("gewuerze") or [])),
        "ersatz": gewuerze.ersatz_vorschlaege(r, _mischungen(request), lm(request), schrank),
        "selbst_mischen": gewuerze.rub_selbst_mischen(r, lambda i: rezept_dict(request, i), lm(request), schrank),
        "mischung": gewuerze.mischung_status(r, lm(request), schrank) if r.get("art") == "mischung" else None,
    }


# ---------------------------------------------------------------- Was koche ich heute?

class VorschlagAnfrage(BaseModel):
    vorraete: str = ""
    minuten: Optional[int] = Field(default=None, ge=5, le=1440)
    hinweis: str = ""
    ki: bool = True


async def _wetter(request: Request) -> Optional[str]:
    e = einst(request)
    ha = _ha(request)
    if not ha.eingerichtet:
        return None
    try:
        if e.wetter_entitaet:
            z = await ha.zustand(e.wetter_entitaet)
        else:
            alle = await ha.zustaende("weather.")
            z = alle[0] if alle else None
    except HAFehler:
        return None
    if not z:
        return None
    attr = z.get("attributes", {})
    temp = attr.get("temperature")
    return f"{z.get('state')}" + (f", {temp} {attr.get('temperature_unit', '°C')}" if temp is not None else "")


def _kandidaten(request: Request, a: VorschlagAnfrage) -> tuple[list[dict], dict]:
    db = request.app.state.db
    kochen = request.app.state.kochen
    rezepte = [r.model_dump() for r in db.alle()]
    analysen = {r["id"]: analyse(request, r) for r in rezepte}
    statistiken = {r["id"]: kochen.statistik(r["id"]) for r in rezepte}
    zuletzt = {row[0]: row[1] for row in db.con.execute(
        "SELECT rezept_id, MAX(start) FROM sitzungen WHERE status='gespeichert' GROUP BY rezept_id")}
    p = einst(request).profil
    ziel = p.ziel_kcal / p.mahlzeiten_pro_tag if p.ziel_kcal else None
    liste = vorschlag.bewerten(rezepte, analysen, statistiken, zuletzt, lm(request),
                               vorschlag.vorraete_liste(a.vorraete), a.minuten, ziel)
    return liste, {"ziel_kcal_mahlzeit": ziel}


def _zuletzt(tage: Optional[int]) -> str:
    return " · nie gekocht" if tage is None else f" · zuletzt vor {tage} Tagen"


@router.post("/vorschlaege")
async def vorschlaege(a: VorschlagAnfrage, request: Request):
    liste, info = _kandidaten(request, a)
    e = einst(request)
    wetter = await _wetter(request)
    antwort = {"lokal": liste[:6], "ki": None, "ki_moeglich": ki.eingerichtet(e), "wetter": wetter, "anzahl": len(liste)}
    if a.ki and ki.eingerichtet(e) and liste:
        kandidaten = liste[:25]
        ids = {k["id"] for k in kandidaten}
        zeilen = "\n".join(
            f"- id {k['id']}: {k['titel']} · ca. {k['dauer_min']} min · {k['kcal'] or '?'} kcal/Portion"
            f"{_zuletzt(k['tage'])}"
            f"{' · nutzt Vorräte: ' + ', '.join(k['vorrat_treffer'][:5]) if k['vorrat_treffer'] else ''}"
            f"{' · enthält Unverträgliches' if k['ampel'] == 'gelb' else ''}{' · enthält mag-nicht: ' + ', '.join(k['mag_nicht']) if k['mag_nicht'] else ''}"
            for k in kandidaten)
        prompt = vorschlag.kontext_text(vorschlag.vorraete_liste(a.vorraete), a.minuten, wetter,
                                        ersatz.profil_text(e.profil), info["ziel_kcal_mahlzeit"], a.hinweis) + f"\n\nEigene Rezepte:\n{zeilen}"

        def pruefer(roh):
            return [f"rezept_id {v.get('rezept_id')} ist nicht in der Liste" for v in roh.get("vorschlaege", []) if v.get("rezept_id") not in ids]
        try:
            roh = await ki.json_anfrage(e, vorschlag.KI_ANWEISUNG, prompt, vorschlag.KI_SCHEMA, pruefer=pruefer,
                                        transport=request.app.state.ki_transport)
            nach_id = {k["id"]: k for k in kandidaten}
            antwort["ki"] = {"vorschlaege": [{**nach_id[v["rezept_id"]], "begruendung": v["begruendung"]}
                                             for v in roh.get("vorschlaege", [])[:3]],
                             "passt_nichts": roh.get("passt_nichts", False), "kommentar": roh.get("kommentar", ""),
                             "dienst": roh.get("_dienst")}
        except ki.KIFehler as f:
            antwort["ki_fehler"] = str(f)
    return antwort


@router.post("/vorschlaege/neu")
async def vorschlag_neues_rezept(a: VorschlagAnfrage, request: Request):
    """Neues Rezept von der KI – als Entwurf zur Vorschau, gespeichert wird erst im Editor."""
    e = einst(request)
    if not ki.eingerichtet(e):
        raise HTTPException(422, "Dafür bitte zuerst einen KI-Dienst in den Einstellungen einrichten.")
    p = e.profil
    ziel = p.ziel_kcal / p.mahlzeiten_pro_tag if p.ziel_kcal else None
    prompt = vorschlag.kontext_text(vorschlag.vorraete_liste(a.vorraete), a.minuten, await _wetter(request),
                                    ersatz.profil_text(p), ziel, a.hinweis)

    def pruefer(roh):
        return ki.pruefen(roh)[1]
    try:
        roh = await ki.json_anfrage(e, vorschlag.NEU_ANWEISUNG, prompt, ki.SCHEMA, pruefer=pruefer,
                                    transport=request.app.state.ki_transport)
    except ki.KIFehler as f:
        raise HTTPException(422, str(f)) from f
    entwurf, _ = ki.pruefen(roh)
    entwurf["ki_dienst"] = roh.get("_dienst")
    entwurf["tags"] = ["KI-Vorschlag"]
    zutaten_zuordnen(entwurf["zutaten"], lm(request))
    return entwurf


VORRAT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["lebensmittel"],
                 "properties": {"lebensmittel": {"type": "array", "items": {"type": "string"}}}}


@router.post("/ki/vorraete")
async def ki_vorraete(request: Request, dateien: list[UploadFile] = File(...)):
    """Vorräte (Kühlschrank, Vorratsschrank) per Foto erkennen."""
    eingaben = []
    for f in dateien[:4]:
        try:
            _, inhalt, mime = request.app.state.dateien.speichern(await f.read(), f.content_type or "")
        except DateiFehler as e:
            raise HTTPException(422, str(e)) from e
        eingaben.append(ki.Datei(inhalt, mime))
    try:
        roh = await ki.json_anfrage(einst(request), "Erkenne auf den Fotos (Kühlschrank, Vorratsschrank, Einkauf) die Lebensmittel, "
                                    "mit denen man kochen kann. Antworte als JSON-Liste deutscher Namen im Singular oder üblicher Form, "
                                    "ohne Marken, ohne Mengen. Nur was sicher erkennbar ist.",
                                    "Welche Lebensmittel sind zu sehen?", VORRAT_SCHEMA, dateien=eingaben,
                                    transport=request.app.state.ki_transport)
    except ki.KIFehler as e:
        raise HTTPException(422, str(e)) from e
    return {"lebensmittel": [x.strip() for x in roh.get("lebensmittel", []) if x.strip()][:60]}


# ---------------------------------------------------------------- Meal-Prep und Wochenplan

class MealPrep(BaseModel):
    rezept_id: int
    portionen: float = Field(gt=0, le=100)
    tage: list[date] = Field(min_length=1, max_length=14)
    mahlzeit: str = "Mittagessen"
    personen_pro_tag: float = Field(default=1, gt=0, le=20)


@router.post("/mealprep")
async def mealprep(m: MealPrep, request: Request):
    """Mehrere Portionen vorkochen und auf Tage verteilen: legt je Tag einen
    Plan-Eintrag an und merkt die Portionenzahl fürs Kochen."""
    r = _rezept_oder_404(request, m.rezept_id)
    org = request.app.state.org
    erste = min(m.tage)
    neu = []
    for t in sorted(m.tage):
        neu.append(org.plan_anlegen(PlanEintrag(datum=t, mahlzeit=m.mahlzeit, rezept_id=r["id"], portionen=m.personen_pro_tag,
                                                notiz=f"Meal-Prep: vorgekocht am {erste:%d.%m.}")))
    db = request.app.state.db
    rez = db.holen(r["id"])
    rez.zuletzt_gewaehlte_portionen = m.portionen
    db.speichern(rez.id, RezeptBasis(**rez.model_dump(include=set(RezeptBasis.model_fields))))
    return {"eintraege": neu, "portionen": m.portionen}


@router.get("/plan/bilanz")
async def plan_bilanz(request: Request, von: date, bis: date):
    if (bis - von).days > 62:
        raise HTTPException(422, "Bitte höchstens zwei Monate auf einmal abfragen.")
    return request.app.state.hintergrund.bilanz(von, bis)


@router.get("/plan/kochstart")
async def plan_kochstart(request: Request, von: date, bis: date):
    return [{**k, "essen": k["essen"].isoformat(timespec="minutes"), "start": k["start"].isoformat(timespec="minutes"),
             "erinnerung": k["erinnerung"].isoformat(timespec="minutes"),
             "letzter_aufruf": k["letzter_aufruf"].isoformat(timespec="minutes")}
            for k in request.app.state.hintergrund.kochstart_plan(von, bis)]


@router.post("/ha/kochstart-test")
async def kochstart_test(request: Request):
    """Probe-Benachrichtigung mit dem nächsten geplanten Gericht (oder Beispiel)."""
    from datetime import datetime
    h = request.app.state.hintergrund
    e = einst(request)
    ha = _ha(request)
    if not ha.eingerichtet:
        raise HTTPException(422, "Home Assistant ist nicht verbunden.")
    plan = h.kochstart_plan(date.today(), date.today() + timedelta(days=7))
    k = plan[0] if plan else {"plan_id": 0, "rezept_id": 0, "titel": "İzmir Köfte", "essen": datetime.now().replace(hour=18, minute=30),
                              "dauer": 5400, "eigene_zeit": False}
    text = h.text("erinnerung", k, e.kochstart_vorlauf_min)
    try:
        await h._senden(ha, e, "erinnerung", "Test: " + text, k)
    except HAFehler as f:
        raise HTTPException(502, str(f)) from f
    return {"text": text}


# ---------------------------------------------------------------- REST für Home Assistant

@router.get("/ha/heute")
async def ha_heute(request: Request):
    """Für Automationen, Sprachbefehle und Dashboards: was gibt es heute?"""
    h = request.app.state.hintergrund
    heute = date.today()
    plan = h.kochstart_plan(heute, heute)
    b = h.bilanz(heute, heute)["tage"].get(heute.isoformat(), {})
    gerichte = [{"mahlzeit": k["mahlzeit"], "rezept": k["titel"], "rezept_id": k["rezept_id"],
                 "essen": k["essen"].strftime("%H:%M"), "kochstart": k["start"].strftime("%H:%M"),
                 "dauer_min": round(k["dauer"] / 60)} for k in plan]
    if gerichte:
        satz = " ".join(f"{g['mahlzeit']}: {g['rezept']} um {g['essen']} Uhr, Kochstart {g['kochstart']} Uhr." for g in gerichte)
    else:
        satz = "Für heute ist nichts geplant."
    return {"datum": heute.isoformat(), "gerichte": gerichte, "kcal": b.get("kcal"), "eiweiss": b.get("eiweiss"),
            "kh": b.get("kh"), "fett": b.get("fett"), "text": satz}


@router.get("/ha/vorschlag")
async def ha_vorschlag(request: Request, minuten: Optional[int] = None, vorraete: str = ""):
    """Schneller Vorschlag ohne KI (für Sprachassistenten): bestes Rezept + zwei weitere."""
    liste, _ = _kandidaten(request, VorschlagAnfrage(vorraete=vorraete, minuten=minuten, ki=False))
    if not liste:
        return {"text": "Ich habe gerade keinen passenden Vorschlag.", "vorschlaege": []}
    top = liste[:3]
    text = f"Wie wäre es mit {top[0]['titel']}"
    if top[0]["gruende"]:
        text += f" ({top[0]['gruende'][0]})"
    if len(top) > 1:
        text += ". Oder " + " oder ".join(t["titel"] for t in top[1:])
    return {"text": text + "?", "vorschlaege": [{"id": t["id"], "titel": t["titel"], "dauer_min": t["dauer_min"]} for t in top]}


@router.get("/ha/rezepte")
async def ha_rezepte(request: Request, q: str = ""):
    """Rezeptsuche für Automationen/Dashboards (Titel, Zutaten, Tags)."""
    woerter = q.lower().split()
    erg = []
    for r in request.app.state.db.alle():
        text = " ".join([r.titel, r.beschreibung, *r.tags, *(z.name for z in r.zutaten)]).lower()
        if all(w in text for w in woerter):
            erg.append({"id": r.id, "titel": r.titel, "portionen": r.grund_portionen, "schritte": len(r.schritte)})
    return erg[:50]


# ---------------------------------------------------------------- Import aus anderen Apps

@router.post("/import/fremd")
async def import_fremd(request: Request, datei: UploadFile = File(...)):
    ablage = request.app.state.dateien

    def bild(daten: bytes, mime: str) -> Optional[str]:
        try:
            name, _, _ = ablage.speichern(daten, mime)
            return f"api/dateien/{name}"
        except (DateiFehler, OSError):
            return None
    try:
        erg = fremdimport.lesen(await datei.read(), datei.filename or "", bild)
    except fremdimport.FremdFehler as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:  # noqa: BLE001 – kaputte Fremddateien verständlich melden
        raise HTTPException(422, f"Die Datei konnte nicht gelesen werden ({type(e).__name__}).") from e
    for ent in erg["entwuerfe"]:
        zutaten_zuordnen(ent["zutaten"], lm(request))
    return erg


class FremdSpeichern(BaseModel):
    entwuerfe: list[dict] = Field(min_length=1, max_length=1000)
    kochbuch_id: Optional[int] = None


@router.post("/import/fremd/speichern")
async def import_fremd_speichern(f: FremdSpeichern, request: Request):
    """Ausgewählte Entwürfe speichern. Die Grundportionen müssen in der
    Vorschau bestätigt worden sein (Feld grund_portionen ≥ 1)."""
    db = request.app.state.db
    ids, fehler = [], []
    # Web-Bilder (z. B. aus Nextcloud-, Paprika- oder Plan-to-Eat-Exporten) einmal
    # lokal ablegen wie beim Link-Import (4.1a); Herkunft → bild_quelle
    grenze = asyncio.Semaphore(6)

    async def bild_holen(e: dict) -> None:
        url = e.get("bild") or ""
        if not url.startswith(("http://", "https://")):
            return
        async with grenze:
            lokal = await webbild_laden(url, request.app.state.dateien, request.app.state.bild_transport, e.get("quelle_url"))
        if lokal:
            e["bild"], e["bild_quelle"] = lokal, e.get("bild_quelle") or url
    await asyncio.gather(*(bild_holen(e) for e in f.entwuerfe))
    for e in f.entwuerfe:
        daten = {k: v for k, v in e.items() if k in RezeptBasis.model_fields}
        daten["portionen_bestaetigt"] = True
        if f.kochbuch_id:
            daten["kochbuch_ids"] = sorted(set(daten.get("kochbuch_ids") or []) | {f.kochbuch_id})
        try:
            basis = RezeptBasis(**daten)
        except ValueError as x:
            fehler.append(f"{e.get('titel') or '?'}: {x.errors()[0]['msg'] if hasattr(x, 'errors') else x}")
            continue
        zutaten_zuordnen(basis.zutaten, lm(request))
        ids.append(db.anlegen(basis).id)
    return {"angelegt": len(ids), "ids": ids, "fehler": fehler}
