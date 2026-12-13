"""HA-Kochbuch – FastAPI-Anwendung (Ausbaustufe 1: Grundgerüst)."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import importer
from .db import Datenbank
from .mengen import skalieren, zahl_de
from .models import ImportAnfrage, Rezept, RezeptBasis, RezeptEingabe, Umrechnen

STATIC = Path(__file__).parent / "static"
DATEN = Path(os.environ.get("KOCHBUCH_DATEN", "daten"))


@asynccontextmanager
async def lebenszyklus(app: FastAPI):
    db = Datenbank(DATEN / "kochbuch.db")
    if os.environ.get("KOCHBUCH_TESTREZEPT", "1") == "1":
        db.testrezept_anlegen()
    app.state.db = db
    yield
    db.con.close()


app = FastAPI(title="HA-Kochbuch", lifespan=lebenszyklus)


def _db(request: Request) -> Datenbank:
    return request.app.state.db


@app.exception_handler(RequestValidationError)
async def validierungsfehler(request: Request, exc: RequestValidationError):
    """Fehlermeldungen auf Deutsch und lesbar für das Frontend."""
    meldungen = []
    for f in exc.errors():
        ort = ".".join(str(x) for x in f["loc"] if x != "body")
        text = f["msg"].removeprefix("Value error, ")
        if f["type"] in ("missing", "int_type", "int_parsing") and "grund_portionen" in ort:
            text = "Bitte angeben, für wie viele Personen das Rezept gedacht ist."
        meldungen.append(f"{ort}: {text}" if ort and "grund_portionen" not in ort else text)
    return JSONResponse(status_code=422, content={"detail": meldungen})


# ---------- Rezepte ----------

@app.get("/api/rezepte", response_model=list[Rezept])
def rezepte(request: Request):
    return _db(request).alle()


@app.get("/api/rezepte/{rid}", response_model=Rezept)
def rezept(rid: int, request: Request):
    r = _db(request).holen(rid)
    if not r:
        raise HTTPException(404, "Rezept nicht gefunden")
    return r


@app.post("/api/rezepte", response_model=Rezept, status_code=201)
def anlegen(daten: RezeptEingabe, request: Request):
    return _db(request).anlegen(daten)


@app.put("/api/rezepte/{rid}", response_model=Rezept)
def speichern(rid: int, daten: RezeptEingabe, request: Request):
    r = _db(request).speichern(rid, daten)
    if not r:
        raise HTTPException(404, "Rezept nicht gefunden")
    return r


@app.delete("/api/rezepte/{rid}", status_code=204)
def loeschen(rid: int, request: Request):
    if not _db(request).loeschen(rid):
        raise HTTPException(404, "Rezept nicht gefunden")


@app.post("/api/rezepte/{rid}/grundportionen")
def grundportionen(rid: int, u: Umrechnen, request: Request, vorschau: bool = False):
    """Abschnitt 4.0: „Grundportionen korrigieren“ (mengen_umrechnen = false)
    oder „Rezept auf neue Grundmenge umrechnen“ (true). Mit ?vorschau=1 wird
    nur das Vorher/Nachher-Beispiel geliefert."""
    db = _db(request)
    r = db.holen(rid)
    if not r:
        raise HTTPException(404, "Rezept nicht gefunden")
    faktor = u.neue_portionen / r.grund_portionen
    neu = r.model_copy(deep=True)
    neu.grund_portionen = u.neue_portionen
    neu.zuletzt_gewaehlte_portionen = None
    beispiele = []
    if u.mengen_umrechnen:
        for z in neu.zutaten:
            alt = z.menge
            z.menge = skalieren(z.menge, z.einheit, faktor)
            if alt is not None and len(beispiele) < 3:
                e = f" {z.einheit}" if z.einheit else ""
                beispiele.append(f"{zahl_de(alt)}{e} {z.name} → {zahl_de(z.menge)}{e}")
    if vorschau:
        return {"beispiele": beispiele, "faktor": faktor}
    gespeichert = db.speichern(rid, RezeptBasis(**neu.model_dump(exclude={"id", "erstellt", "geaendert", "warnungen"})))
    return gespeichert


@app.post("/api/rezepte/{rid}/portionen-merken", response_model=Rezept)
def portionen_merken(rid: int, request: Request, portionen: float):
    db = _db(request)
    r = db.holen(rid)
    if not r:
        raise HTTPException(404, "Rezept nicht gefunden")
    if portionen <= 0:
        raise HTTPException(422, "Portionen müssen größer als 0 sein")
    r.zuletzt_gewaehlte_portionen = portionen
    return db.speichern(rid, RezeptBasis(**r.model_dump(exclude={"id", "erstellt", "geaendert", "warnungen"})))


# ---------- Import ----------

@app.post("/api/import/link")
async def import_link(a: ImportAnfrage):
    try:
        return await importer.entwurf_aus_url(a.url.strip())
    except importer.ImportFehler as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/pruefen")
def pruefen(daten: RezeptBasis):
    """Warnungen für den Editor (z. B. unbekannte Platzhalter, 4.7)."""
    return {"warnungen": daten.pruefen()}


# ---------- Frontend (PWA) ----------

app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    # Service Worker muss vom Wurzelpfad kommen, damit er die ganze App abdeckt
    return FileResponse(STATIC / "sw.js", media_type="application/javascript")


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/", include_in_schema=False)
def startseite():
    return FileResponse(STATIC / "index.html")
