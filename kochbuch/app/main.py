"""HA-Kochbuch – FastAPI-Anwendung."""
from __future__ import annotations
import asyncio
import logging
import httpx
import os
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import date
from typing import Optional
from urllib.parse import urlparse

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import fortschritt, importer, ki, texterkennung, youtube
from .lokale_ki import LokaleKI
from .dateien import MAX_WEBBILD, Dateiablage, DateiFehler, webbild_laden
from .db import Datenbank
from .einstellungen import Einstellungen, EinstellungsSpeicher
from .ha import HAFehler, HomeAssistant
from .organisation import Kochbuch, Organisation, PlanEintrag, zusammenfuehren
from . import sicherung
from .kochen import Kochen
from .hintergrund import Hintergrund
from .lebensmittel import LebensmittelSpeicher, zutaten_zuordnen
from .migration import auf_2_0, offene_nachzuordnen
from .naehrwerte import rezept_analysieren
from .papierkorb import Papierkorb
from . import routen2
from .mengen import skalieren, zahl_de
from .models import ImportAnfrage, Rezept, RezeptBasis, RezeptEingabe, Umrechnen

logging.basicConfig(level=os.environ.get("KOCHBUCH_LOG", "INFO"))
STATIC = Path(__file__).parent / "static"


def daten_ordner() -> Path:
    if os.environ.get("SUPERVISOR_TOKEN"):  # als HA-Add-on: /data wird vom Supervisor gesichert
        return Path("/data")
    return Path(os.environ.get("KOCHBUCH_DATEN", "daten"))


@asynccontextmanager
async def lebenszyklus(app: FastAPI):
    ordner = daten_ordner()
    db = Datenbank(ordner / "kochbuch.db")
    app.state.datenordner = ordner
    app.state.db = db
    app.state.lebensmittel = LebensmittelSpeicher(db.con)
    app.state.dateien = Dateiablage(ordner / "dateien")
    app.state.papierkorb = Papierkorb(db, app.state.dateien)
    app.state.einst = EinstellungsSpeicher(db.con)
    app.state.org = Organisation(db.con, lambda: app.state.einst.laden().essenszeiten)
    app.state.vorgemerkt = {}
    app.state.ha_transport = getattr(app.state, "ha_transport", None)
    app.state.ki_transport = getattr(app.state, "ki_transport", None)
    app.state.bild_transport = getattr(app.state, "bild_transport", None)
    app.state.web_transport = getattr(app.state, "web_transport", None)
    app.state.kochen = Kochen(db.con, app.state.einst.laden, lambda e: _ha_aus(app, e))
    if not db.con.execute("SELECT COUNT(*) FROM rezepte").fetchone()[0] and db.meta("schema_version") is None:
        db.meta_setzen("schema_version", "2")  # neue Installation: nichts umzustellen
    # Release 2.0: Zutaten der Lebensmittel-Datenbank zuordnen (vorher automatische Sicherung)
    auf_2_0(db, app.state.lebensmittel, ordner / "dateien", ordner, app.version)
    # neue Lebensmittel aus einem Update: bisher offene Zutaten neu zuordnen (2.0.5)
    offene_nachzuordnen(db, app.state.lebensmittel)
    if os.environ.get("KOCHBUCH_TESTREZEPT", "1") == "1":
        db.testrezept_anlegen(lambda zutaten: zutaten_zuordnen(zutaten, app.state.lebensmittel))
    app.state.hintergrund = Hintergrund(
        db.con, app.state.org, lambda rid: (lambda r: r.model_dump() if r else None)(db.holen(rid)),
        lambda r: _analyse(app, r), app.state.kochen.statistik, app.state.einst.laden, lambda e: _ha_aus(app, e),
        app.state.papierkorb.aufraeumen)
    app.state.lokale_ki = LokaleKI(ordner, app.state.einst.laden, app.state.einst.speichern,
                                   transport=getattr(app.state, "ollama_transport", None))
    if os.environ.get("KOCHBUCH_TIMER_SCHLEIFE", "1") == "1":
        # Windows-Setup mit Häkchen „Lokale KI“: Modell im Hintergrund laden (2.2)
        app.state.lokale_ki.beim_start()
        app.state.kochen.starten()
        app.state.hintergrund.starten()
        if os.environ.get("KOCHBUCH_MODUS") != "windows" and os.environ.get("KOCHBUCH_YTDLP_UPDATE", "1") == "1":
            # YouTube ändert oft etwas – yt-dlp für den YouTube-Import aktuell halten (2.1)
            app.state.ytdlp_update = asyncio.create_task(youtube.ytdlp_aktualisieren())
    yield
    aktualisierung = getattr(app.state, "ytdlp_update", None)
    if aktualisierung and not aktualisierung.done():
        aktualisierung.cancel()
    await app.state.lokale_ki.stoppen()
    await app.state.hintergrund.stoppen()
    await app.state.kochen.stoppen()
    db.con.close()


def _ha_aus(app: FastAPI, e: Einstellungen) -> HomeAssistant:
    return HomeAssistant(e.ha_url, e.ha_token, transport=app.state.ha_transport)


def _analyse(app: FastAPI, r: dict) -> dict:
    db = app.state.db
    return rezept_analysieren(r, app.state.lebensmittel, app.state.einst.laden().profil,
                              lambda i: (lambda x: x.model_dump() if x else None)(db.holen(i)))


app = FastAPI(title="Granny's Kitchen Box", version="2.5.0", lifespan=lebenszyklus)

LOKALE_NAMEN = {"127.0.0.1", "localhost", "::1"}


def _fremder_zugriff(request: Request) -> bool:
    """Kommt die Anfrage von einer fremden Webseite im Browser? (2.3.3, http im Heimnetz seit 2.3.4)

    - Überall: ändernde Anfragen, die der Browser selbst als „cross-site“ meldet.
      Bei einfachem http im Heimnetz (Tablet, Docker) schickt er diese Angabe nicht;
      dann muss die Herkunft (Origin) zur aufgerufenen Adresse passen.
    - Windows-Version: Sie hat keine Anmeldung und lauscht nur auf diesem Rechner,
      darum gilt nur eine lokale Adresse als Host und Herkunft. Das verhindert auch,
      dass eine Webseite ihren Namen auf 127.0.0.1 umbiegt (DNS-Rebinding).
    Im Add-on wird der Host nicht geprüft: dort kommen die Aufrufe unter vielen
    Namen an (Ingress, Add-on-Hostname, Tablet)."""
    aendernd = request.method not in ("GET", "HEAD", "OPTIONS")
    kopf = request.headers
    herkunft = kopf.get("origin")
    if aendernd and kopf.get("sec-fetch-site") == "cross-site":
        return True
    if os.environ.get("KOCHBUCH_MODUS") != "windows":
        # Ingress ist ausgenommen: HA prüft dort selbst die Anmeldung und reicht
        # nicht unbedingt den ursprünglichen Host durch. X-Ingress-Path und
        # X-Forwarded-Host kann eine fremde Webseite nicht setzen (CORS-Vorabfrage).
        if not aendernd or not herkunft or "sec-fetch-site" in kopf or "x-ingress-path" in kopf:
            return False
        weitergeleitet = kopf.get("x-forwarded-host", "").split(",")
        eigene = {request.url.hostname, *(urlparse(f"//{h.strip()}").hostname for h in weitergeleitet if h.strip())}
        return urlparse(herkunft).hostname not in eigene
    if request.url.hostname not in LOKALE_NAMEN:
        return True
    return bool(aendernd and herkunft and urlparse(herkunft).hostname not in LOKALE_NAMEN)


@app.middleware("http")
async def nur_eigene_oberflaeche(request: Request, weiter):
    if _fremder_zugriff(request):
        return JSONResponse(status_code=403, content={"detail": "Zugriff von einer fremden Webseite abgelehnt."})
    return await weiter(request)


# Hinweis: Alle Endpunkte sind „async“, damit die gemeinsame SQLite-Verbindung
# nur aus dem Event-Loop-Thread benutzt wird (keine parallelen Thread-Zugriffe).


def _db(request: Request) -> Datenbank:
    return request.app.state.db


def _einst(request: Request) -> Einstellungen:
    return request.app.state.einst.laden()


def _kochen(request: Request) -> Kochen:
    return request.app.state.kochen


def _rezept(request: Request, rid: int) -> Rezept:
    r = _db(request).holen(rid)
    if not r:
        raise HTTPException(404, "Rezept nicht gefunden")
    return r


def _mit_analyse(request: Request, r: Optional[Rezept]) -> Optional[Rezept]:
    if r:
        r.analyse = _analyse(request.app, r.model_dump())
    return r


def _basis(r: Rezept) -> RezeptBasis:
    return RezeptBasis(**r.model_dump(exclude={"id", "erstellt", "geaendert", "warnungen"}))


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


# ====================================================================== Rezepte

@app.get("/api/rezepte", response_model=list[Rezept])
async def rezepte(request: Request):
    return [_mit_analyse(request, r) for r in _db(request).alle()]


@app.get("/api/rezepte/{rid}", response_model=Rezept)
async def rezept(rid: int, request: Request):
    return _mit_analyse(request, _rezept(request, rid))


async def _bild_lokal(request: Request, daten: RezeptEingabe) -> None:
    """Web-Bild einmalig herunterladen und lokal ablegen: so bleibt es erhalten,
    auch wenn die Quelle verschwindet, und der Ausdruck braucht kein Internet.
    Die Herkunft wandert nach bild_quelle (Quellenangabe). Klappt der Download
    nicht, bleibt die Adresse einfach stehen."""
    url = daten.bild or ""
    if url.startswith("data:image/"):  # Bild aus einer .granny-Datei
        import base64
        try:
            kopf, _, nutzlast = url.partition(",")
            roh = base64.b64decode(nutzlast, validate=True)
            if len(roh) > MAX_WEBBILD:
                raise ValueError("zu groß")
            name, _, _ = request.app.state.dateien.speichern(roh, kopf[5:].split(";")[0])
            daten.bild = f"api/dateien/{name}"
        except (ValueError, DateiFehler, OSError):
            daten.bild = None
        return
    lokal = await webbild_laden(url, request.app.state.dateien, request.app.state.bild_transport, daten.quelle_url)
    if not lokal:
        return
    daten.bild = lokal
    daten.bild_quelle = daten.bild_quelle or url


@app.post("/api/rezepte", response_model=Rezept, status_code=201)
async def anlegen(daten: RezeptEingabe, request: Request):
    await _bild_lokal(request, daten)
    zutaten_zuordnen(daten.zutaten, request.app.state.lebensmittel)
    return _mit_analyse(request, _db(request).anlegen(daten))


@app.put("/api/rezepte/{rid}", response_model=Rezept)
async def speichern(rid: int, daten: RezeptEingabe, request: Request):
    await _bild_lokal(request, daten)
    zutaten_zuordnen(daten.zutaten, request.app.state.lebensmittel)
    r = _db(request).speichern(rid, daten)
    if not r:
        raise HTTPException(404, "Rezept nicht gefunden")
    return _mit_analyse(request, r)


@app.delete("/api/rezepte/{rid}", status_code=204)
async def loeschen(rid: int, request: Request):
    """Legt das Rezept für 30 Tage in den Papierkorb (2.4.7)."""
    if not _db(request).loeschen(rid):
        raise HTTPException(404, "Rezept nicht gefunden")


# ---------------------------------------------------------------- Papierkorb (2.4.7)

def _papierkorb(request: Request) -> Papierkorb:
    return request.app.state.papierkorb


@app.get("/api/papierkorb")
async def papierkorb(request: Request):
    return _papierkorb(request).liste()


@app.post("/api/papierkorb/{rid}/wiederherstellen", response_model=Rezept)
async def papierkorb_wiederherstellen(rid: int, request: Request):
    if not _papierkorb(request).wiederherstellen(rid):
        raise HTTPException(404, "Das Rezept liegt nicht mehr im Papierkorb.")
    # Lebensmittel, die inzwischen dazugekommen sind, gleich mit zuordnen
    offene_nachzuordnen(_db(request), request.app.state.lebensmittel)
    return _mit_analyse(request, _rezept(request, rid))


@app.delete("/api/papierkorb/{rid}", status_code=204)
async def papierkorb_loeschen(rid: int, request: Request):
    if not _papierkorb(request).endgueltig_loeschen(rid):
        raise HTTPException(404, "Das Rezept liegt nicht mehr im Papierkorb.")


@app.delete("/api/papierkorb")
async def papierkorb_leeren(request: Request):
    return {"geloescht": _papierkorb(request).leeren()}


# ====================================================================== Stufe 5: Sicherung und Export

@app.get("/api/sicherung")
async def sicherung_laden(request: Request):
    """ZIP mit allen Rezepten, Fotos, Kochbüchern, Wochenplan und Kochzeiten (ohne Zugangsdaten)."""
    daten = sicherung.erstellen(_db(request), request.app.state.dateien.ordner, app.version)
    from datetime import date as _d
    return Response(daten, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="grannys-kitchen-box-{_d.today()}.zip"'})


@app.post("/api/sicherung")
async def sicherung_einspielen(request: Request, datei: UploadFile = File(...)):
    try:
        return sicherung.wiederherstellen(_db(request), request.app.state.dateien.ordner, await datei.read())
    except sicherung.SicherungsFehler as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/rezepte/{rid}/export")
async def rezept_export(rid: int, request: Request):
    r = _rezept(request, rid)
    import re
    import unicodedata
    ascii_titel = unicodedata.normalize("NFKD", r.titel.lower()).encode("ascii", "ignore").decode()
    name = re.sub(r"[^a-z0-9]+", "-", ascii_titel).strip("-") or "rezept"
    endung = "json" if request.query_params.get("endung") == "json" else "granny"
    return JSONResponse(sicherung.rezept_export(r.model_dump(), request.app.state.dateien.ordner),
                        headers={"Content-Disposition": f'attachment; filename="{name}.{endung}"'})


# Rezept-Dateien, die das Windows-Startprogramm beim Doppelklick auf eine
# .granny-Datei übergibt; das Frontend holt sie unter #/datei/<id> ab.
VORGEMERKT_MAX = 20


@app.post("/api/import/vormerken")
async def import_vormerken(daten: dict, request: Request):
    if not isinstance(daten.get("titel"), str) or not isinstance(daten.get("zutaten"), list) \
            or not isinstance(daten.get("schritte"), list):
        raise HTTPException(422, "Das ist keine gültige Rezept-Datei.")
    ablage = request.app.state.vorgemerkt
    while len(ablage) >= VORGEMERKT_MAX:
        ablage.pop(next(iter(ablage)))
    import uuid
    vid = uuid.uuid4().hex[:12]
    ablage[vid] = daten
    return {"id": vid}


@app.get("/api/import/vorgemerkt/{vid}")
async def import_vorgemerkt(vid: str, request: Request):
    daten = request.app.state.vorgemerkt.pop(vid, None)
    if daten is None:
        raise HTTPException(404, "Diese Rezept-Datei wurde schon geöffnet.")
    return daten


# ====================================================================== Stufe 4: Kochbücher und Wochenplan

def _org(request: Request) -> Organisation:
    return request.app.state.org


@app.get("/api/kochbuecher")
async def kochbuecher(request: Request):
    return _org(request).kochbuecher()


@app.post("/api/kochbuecher", status_code=201)
async def kochbuch_anlegen(k: Kochbuch, request: Request):
    return _org(request).kochbuch_anlegen(k)


@app.put("/api/kochbuecher/{kid}")
async def kochbuch_aendern(kid: int, k: Kochbuch, request: Request):
    if not _org(request).kochbuch_aendern(kid, k):
        raise HTTPException(404, "Kochbuch nicht gefunden")
    return {"id": kid, **k.model_dump()}


@app.delete("/api/kochbuecher/{kid}", status_code=204)
async def kochbuch_loeschen(kid: int, request: Request):
    if _org(request).ist_standard(kid):
        raise HTTPException(409, "Dieses Kochbuch ist immer da und lässt sich nicht löschen. Umbenennen geht.")
    if not _org(request).kochbuch_loeschen(kid):
        raise HTTPException(404, "Kochbuch nicht gefunden")


@app.get("/api/plan")
async def plan(request: Request, von: date, bis: date):
    if (bis - von).days > 62:
        raise HTTPException(422, "Bitte höchstens zwei Monate auf einmal abfragen.")
    return _org(request).plan(von, bis)


@app.post("/api/plan", status_code=201)
async def plan_anlegen(e: PlanEintrag, request: Request):
    _plan_pruefen(request, e)
    return _org(request).plan_anlegen(e)


@app.put("/api/plan/{pid}")
async def plan_aendern(pid: int, e: PlanEintrag, request: Request):
    _plan_pruefen(request, e)
    eintrag = _org(request).plan_aendern(pid, e)
    if not eintrag:
        raise HTTPException(404, "Eintrag nicht gefunden")
    return eintrag


@app.delete("/api/plan/{pid}", status_code=204)
async def plan_loeschen(pid: int, request: Request):
    if not _org(request).plan_loeschen(pid):
        raise HTTPException(404, "Eintrag nicht gefunden")


def _plan_pruefen(request: Request, e: PlanEintrag) -> None:
    if e.rezept_id is None and not e.titel.strip():
        raise HTTPException(422, "Bitte ein Rezept wählen oder einen Text eintragen.")
    if e.rezept_id is not None and not _db(request).holen(e.rezept_id):
        raise HTTPException(422, "Rezept nicht gefunden")


@app.get("/api/plan.ics")
async def plan_ical(request: Request):
    """Wochenplan als Kalender-Abo für die HA-Integration „Remote Calendar“."""
    return Response(_org(request).ical(), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'inline; filename="wochenplan.ics"'})


@app.get("/api/plan/kalender-adresse")
async def kalender_adresse(request: Request):
    """Adresse, unter der Home Assistant den Kalender abonnieren kann."""
    if os.environ.get("SUPERVISOR_TOKEN"):
        # Add-ons sind im internen HA-Netz unter ihrem Hostnamen erreichbar
        host = os.environ.get("HOSTNAME", "")
        return {"url": f"http://{host}:8099/api/plan.ics" if host else "", "addon": True}
    basis = str(request.base_url).rstrip("/")
    return {"url": f"{basis}/api/plan.ics", "addon": False}


@app.post("/api/rezepte/{rid}/grundportionen")
async def grundportionen(rid: int, u: Umrechnen, request: Request, vorschau: bool = False):
    """Abschnitt 4.0: „Grundportionen korrigieren“ (mengen_umrechnen = false)
    oder „Rezept auf neue Grundmenge umrechnen“ (true). Mit ?vorschau=1 wird
    nur das Vorher/Nachher-Beispiel geliefert."""
    r = _rezept(request, rid)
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
    return _db(request).speichern(rid, _basis(neu))


@app.post("/api/rezepte/{rid}/portionen-merken", response_model=Rezept)
async def portionen_merken(rid: int, request: Request, portionen: float):
    r = _rezept(request, rid)
    if portionen <= 0:
        raise HTTPException(422, "Portionen müssen größer als 0 sein")
    r.zuletzt_gewaehlte_portionen = portionen
    return _db(request).speichern(rid, _basis(r))


@app.post("/api/pruefen")
async def pruefen(daten: RezeptBasis):
    """Warnungen für den Editor (z. B. unbekannte Platzhalter, 4.7)."""
    return {"warnungen": daten.pruefen()}


# ====================================================================== Import

@app.get("/api/import/fortschritt/{vid}")
async def import_fortschritt(vid: str):
    """Schritte eines laufenden Imports für die Fortschrittsanzeige (2.2)."""
    return fortschritt.lesen(vid, app.state.einst.laden().ki_mitlesen)


@app.post("/api/import/link")
async def import_link(a: ImportAnfrage, request: Request):
    fortschritt.beginnen(a.vorgang)
    try:
        if youtube.video_id(a.url):
            entwurf = await youtube.entwurf_aus_video(
                a.url, _einst(request), a.ki, web_transport=request.app.state.web_transport,
                ki_transport=request.app.state.ki_transport)
        else:
            entwurf = await importer.entwurf_aus_url(a.url.strip())
    except importer.ImportFehler as e:
        fortschritt.beenden()
        raise HTTPException(422, str(e)) from e
    fortschritt.melden("Vorschau wird gebaut")
    zutaten_zuordnen(entwurf["zutaten"], request.app.state.lebensmittel)
    fortschritt.beenden()
    return entwurf


async def _hochgeladene(request: Request, dateien: list[UploadFile]) -> tuple[list, list[str]]:
    ablage: Dateiablage = request.app.state.dateien
    eingaben, namen = [], []
    fortschritt.melden("Fotos werden vorbereitet")
    for f in dateien:
        try:
            name, inhalt, mime = await asyncio.to_thread(ablage.speichern, await f.read(), f.content_type or "")
        except DateiFehler as e:
            fortschritt.beenden()
            raise HTTPException(422, f"{f.filename}: {e}") from e
        namen.append(name)
        eingaben.append(ki.Datei(inhalt, mime))
    return eingaben, namen


def _entwurf_fertig(request: Request, entwurf: dict, namen: list[str]) -> dict:
    fortschritt.melden("Vorschau wird gebaut")
    entwurf["originale"] = namen
    zutaten_zuordnen(entwurf["zutaten"], request.app.state.lebensmittel)
    erstes_bild = next((n for n in namen if n.endswith(".jpg")), None)
    entwurf["bild"] = f"api/dateien/{erstes_bild}" if erstes_bild else None
    fortschritt.beenden()
    return entwurf


@app.post("/api/import/ki")
async def import_ki(request: Request, dateien: list[UploadFile] = File(...), wunsch: str = Form(""),
                    mischung: bool = Form(False), vorgang: str = Form("")):
    fortschritt.beginnen(vorgang)
    eingaben, namen = await _hochgeladene(request, dateien)
    try:
        entwurf = await ki.auslesen(_einst(request), eingaben, wunsch, transport=request.app.state.ki_transport, mischung=mischung)
    except ki.KIFehler as e:
        fortschritt.beenden()
        raise HTTPException(422, str(e)) from e
    return _entwurf_fertig(request, entwurf, namen)


@app.post("/api/import/texterkennung")
async def import_texterkennung(request: Request, dateien: list[UploadFile] = File(...), vorgang: str = Form("")):
    """Ohne KI: gedruckter Text aus Fotos/PDFs per Tesseract bzw. PDF-Text (2.2)."""
    fortschritt.beginnen(vorgang)
    eingaben, namen = await _hochgeladene(request, dateien)
    if not texterkennung.verfuegbar() and any(d.mime != ki.PDF for d in eingaben):
        fortschritt.beenden()
        raise HTTPException(422, "Für Fotos braucht es die Texterkennung (Tesseract) – sie ist hier nicht installiert. "
                                 "PDFs mit echtem Text gehen auch ohne.")
    try:
        text, hinweise = await asyncio.to_thread(texterkennung.lesen, eingaben)
        fortschritt.melden("Zutaten und Schritte werden erkannt")
        entwurf = texterkennung.entwurf_aus_text(text, hinweise)
    except texterkennung.TexterkennungFehler as e:
        fortschritt.beenden()
        raise HTTPException(422, str(e)) from e
    return _entwurf_fertig(request, entwurf, namen)


# ---------------------------------------------------------------- Lokale KI (Ollama, 2.2)

class ModellLaden(BaseModel):
    modell: str = Field("", max_length=120)  # leer = passendes Standardmodell
    url: str = ""


@app.get("/api/lokale-ki")
async def lokale_ki_status(request: Request):
    return request.app.state.lokale_ki.status()


def _ollama_ziel(a: ModellLaden, request: Request) -> tuple[str, str]:
    """(Modell, Adresse) aus der Anfrage, sonst aus den Einstellungen bzw. vom Setup."""
    lk: LokaleKI = request.app.state.lokale_ki
    e = _einst(request)
    url = (a.url or (e.ki_basis_url if e.ki_anbieter == "ollama" else "") or "http://localhost:11434").strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(422, "Bitte eine Server-Adresse wie http://localhost:11434 angeben.")
    return a.modell.strip() or lk.standard_modell(url), url


@app.post("/api/lokale-ki/hinweis")
async def lokale_ki_hinweis(a: ModellLaden, request: Request):
    """Vor dem Laden: Ist das Modell für diesen PC sehr groß? Leerer Text = passt oder unbekannt (2.4.7)."""
    return {"hinweis": request.app.state.lokale_ki.groessen_hinweis(*_ollama_ziel(a, request))}


@app.post("/api/lokale-ki/laden")
async def lokale_ki_laden(a: ModellLaden, request: Request):
    """Modell in Ollama laden (Fortschritt über GET /api/lokale-ki) und eintragen."""
    try:
        return request.app.state.lokale_ki.starten(*_ollama_ziel(a, request))
    except ki.KIFehler as e:  # ein anderes Modell lädt noch
        raise HTTPException(409, str(e)) from e


class OllamaTest(ModellLaden):
    vorgang: str = ""  # ID für die Fortschrittsanzeige


@app.post("/api/lokale-ki/test")
async def lokale_ki_test(a: OllamaTest, request: Request):
    """Nur Ollama testen, unabhängig vom eingestellten Haupt-Dienst (2.4)."""
    modell, url = _ollama_ziel(a, request)
    fortschritt.beginnen(a.vorgang)
    try:
        return {"meldung": await request.app.state.lokale_ki.testen(modell, url)}
    except ki.KIFehler as e:
        raise HTTPException(422, str(e)) from e
    finally:
        fortschritt.beenden()


@app.get("/api/ki/anbieter")
async def ki_anbieter():
    return ki.ANBIETER


@app.get("/api/ki/status")
async def ki_status(request: Request):
    """Für die KI-Lampe beim Import (2.5): Ist ein Dienst eingerichtet und erreichbar? Kostet nichts."""
    return await ki.status(_einst(request), transport=request.app.state.ki_transport)


@app.post("/api/ki/test")
async def ki_test(request: Request):
    try:
        return {"meldung": await ki.verbindung_testen(_einst(request), transport=request.app.state.ki_transport)}
    except ki.KIFehler as e:
        raise HTTPException(422, str(e)) from e


# ====================================================================== Dateien

@app.post("/api/dateien")
async def datei_hochladen(request: Request, datei: UploadFile = File(...)):
    try:
        name, _, mime = request.app.state.dateien.speichern(await datei.read(), datei.content_type or "")
    except DateiFehler as e:
        raise HTTPException(422, str(e)) from e
    return {"name": name, "url": f"api/dateien/{name}", "typ": mime}


@app.get("/api/dateien/{name}", include_in_schema=False)
async def datei(name: str, request: Request):
    try:
        return FileResponse(request.app.state.dateien.pfad(name), headers={"Cache-Control": "max-age=31536000, immutable"})
    except DateiFehler as e:
        raise HTTPException(404, str(e)) from e


# ====================================================================== Einstellungen

@app.get("/api/einstellungen")
async def einstellungen_lesen(request: Request):
    return _einst(request).oeffentlich()


@app.put("/api/einstellungen")
async def einstellungen_speichern(daten: dict, request: Request):
    try:
        return request.app.state.einst.speichern(daten).oeffentlich()
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


# ====================================================================== Home Assistant

def _ha(request: Request) -> HomeAssistant:
    return _ha_aus(request.app, _einst(request))


@app.get("/api/info")
async def info(request: Request):
    """Wie läuft die App? „addon“ (HA-Add-on), „windows“ (eigenständige
    Windows-Version) oder „server“ (Docker/eigener Rechner)."""
    if os.environ.get("SUPERVISOR_TOKEN"):
        modus = "addon"
    elif os.environ.get("KOCHBUCH_MODUS") == "windows":
        modus = "windows"
    else:
        modus = "server"
    return {"version": app.version, "modus": modus, "ha": _ha(request).eingerichtet, "ki": bool(_einst(request).ki_anbieter),
            "texterkennung": texterkennung.verfuegbar()}


@app.get("/api/ha/status")
async def ha_status(request: Request):
    ha = _ha(request)
    antwort = {"addon": ha.addon, "eingerichtet": ha.eingerichtet, "verbunden": False,
               "meldungen": _kochen(request).meldungen}
    if ha.eingerichtet:
        try:
            antwort.update(await ha.pruefen(), verbunden=True)
        except HAFehler as e:
            antwort["fehler"] = str(e)
    return antwort


@app.get("/api/ha/entitaeten")
async def ha_entitaeten(request: Request, praefix: str):
    try:
        liste = await _ha(request).zustaende(praefix)
    except HAFehler as e:
        raise HTTPException(502, str(e)) from e
    return [{"entity_id": z["entity_id"], "name": z.get("attributes", {}).get("friendly_name") or z["entity_id"]}
            for z in sorted(liste, key=lambda z: z["entity_id"])]


@app.get("/api/ha/notify-dienste")
async def ha_notify(request: Request):
    try:
        dienste = await _ha(request)._anfrage("GET", "/api/services")
    except HAFehler as e:
        raise HTTPException(502, str(e)) from e
    notify = next((d for d in dienste if d["domain"] == "notify"), {"services": {}})
    return sorted(k for k in notify["services"] if k not in ("send_message", "persistent_notification"))


@app.post("/api/ha/timer-helfer")
async def ha_timer_helfer(request: Request, anzahl: int = 4):
    try:
        entitaeten = await _ha(request).timer_helfer_anlegen(anzahl)
    except HAFehler as e:
        raise HTTPException(502, str(e)) from e
    return request.app.state.einst.speichern({"timer_entitaeten": entitaeten}).oeffentlich()


@app.post("/api/ha/test-meldung")
async def ha_test_meldung(request: Request, nur: Optional[str] = None):
    k = _kochen(request)
    k.meldungen = []
    await k._ablauf_melden({"id": 0, "name": "Test", "rezept_id": None, "schritt_id": None}, nur=nur)
    return {"meldungen": k.meldungen}


class EinkaufEintrag(BaseModel):
    text: str = Field(min_length=1)
    beschreibung: str = ""


class Einkauf(BaseModel):
    liste: str = Field(pattern=r"^todo\.")
    eintraege: list[EinkaufEintrag]
    rezept_id: Optional[int] = None
    portionen: Optional[float] = None
    # Mehrere Rezepte: Personenzahl je Rezept merken
    rezepte: list[dict] = []
    # Gleiche Zutat schon auf der Liste → Menge ergänzen statt doppelt anlegen
    zusammenfuehren: bool = True


@app.post("/api/einkauf")
async def einkauf(e: Einkauf, request: Request):
    """Zutaten als Einträge auf eine HA-To-do-Liste setzen (Abschnitt 4.2)."""
    ha = _ha(request)
    eintraege, ergaenzt = list(e.eintraege), 0
    try:
        if e.zusammenfuehren:
            try:
                antwort = await ha.dienst_antwort("todo", "get_items", {"entity_id": e.liste, "status": "needs_action"})
                vorhanden = (antwort or {}).get(e.liste, {}).get("items", [])
            except HAFehler:
                vorhanden = []  # ältere HA-Version: dann einfach anhängen
            neu, aenderungen = zusammenfuehren([x.text for x in eintraege], vorhanden)
            for a in aenderungen:
                await ha.dienst("todo", "update_item", {"entity_id": e.liste, "item": a["uid"], "rename": a["rename"]})
            ergaenzt = len(aenderungen)
            eintraege = [x for x in eintraege if x.text in neu]
        for eintrag in eintraege:
            daten = {"entity_id": e.liste, "item": eintrag.text}
            if eintrag.beschreibung:
                daten["description"] = eintrag.beschreibung
            await ha.dienst("todo", "add_item", daten)
    except HAFehler as fehler:
        raise HTTPException(502, str(fehler)) from fehler
    request.app.state.einst.speichern({"einkauf_zielliste": e.liste})
    gemerkt = list(e.rezepte)
    if e.rezept_id and e.portionen:
        gemerkt.append({"id": e.rezept_id, "portionen": e.portionen})
    for g in gemerkt:
        r = _db(request).holen(int(g.get("id", 0)))
        if r and g.get("portionen"):
            r.zuletzt_gewaehlte_portionen = float(g["portionen"])
            _db(request).speichern(r.id, _basis(r))
    return {"anzahl": len(eintraege), "ergaenzt": ergaenzt}


# ====================================================================== Timer

class TimerStart(BaseModel):
    name: str = Field(min_length=1)
    sekunden: int = Field(gt=0)
    sitzung_id: Optional[int] = None
    rezept_id: Optional[int] = None
    schritt_id: Optional[str] = None


@app.get("/api/timer")
async def timer_liste(request: Request, sitzung_id: Optional[int] = None):
    return _kochen(request).timer_liste(sitzung_id)


@app.post("/api/timer", status_code=201)
async def timer_start(t: TimerStart, request: Request):
    return await _kochen(request).timer_starten(t.name, t.sekunden, t.sitzung_id, t.rezept_id, t.schritt_id)


@app.post("/api/timer/{tid}/{aktion}")
async def timer_aktion(tid: int, aktion: str, request: Request, sekunden: int = 60):
    if aktion not in ("pause", "fortsetzen", "plus", "minus", "stopp", "quittieren"):
        raise HTTPException(404, "Unbekannte Aktion")
    t = await _kochen(request).timer_aktion(tid, aktion, sekunden)
    if not t:
        raise HTTPException(404, "Timer nicht gefunden")
    return t


# ====================================================================== Kochsitzungen

class SitzungStart(BaseModel):
    rezept_id: int
    portionen: float = Field(gt=0)
    schritt_id: Optional[str] = None


class SitzungEreignis(BaseModel):
    typ: str = Field(pattern=r"^(schritt|pause_start|pause_ende|portionen)$")
    schritt_id: Optional[str] = None
    portionen: Optional[float] = None


class SitzungAbschluss(BaseModel):
    speichern: bool
    bewertung: Optional[int] = Field(default=None, ge=1, le=5)
    notiz: Optional[str] = None


@app.post("/api/sitzungen", status_code=201)
async def sitzung_start(s: SitzungStart, request: Request):
    r = _rezept(request, s.rezept_id)
    schritt = s.schritt_id or (r.schritte[0].id if r.schritte else None)
    return await _kochen(request).sitzung_starten(r.id, s.portionen, schritt, r.titel)


@app.get("/api/sitzungen/{sid}")
async def sitzung(sid: int, request: Request):
    s = _kochen(request).sitzung_holen(sid)
    if not s:
        raise HTTPException(404, "Sitzung nicht gefunden")
    return s


@app.post("/api/sitzungen/{sid}/ereignis")
async def sitzung_ereignis(sid: int, e: SitzungEreignis, request: Request):
    k = _kochen(request)
    s = k.sitzung_holen(sid)
    if not s:
        raise HTTPException(404, "Sitzung nicht gefunden")
    r = _db(request).holen(s["rezept_id"])
    schritt_titel = next((x.titel for x in r.schritte if x.id == e.schritt_id), "") if r else ""
    neu = await k.sitzung_ereignis(sid, e.typ, e.schritt_id, e.portionen, r.titel if r else "", schritt_titel)
    if not neu:
        raise HTTPException(409, "Sitzung ist bereits beendet")
    return neu


@app.post("/api/sitzungen/{sid}/abschluss")
async def sitzung_abschluss(sid: int, a: SitzungAbschluss, request: Request):
    s = await _kochen(request).sitzung_beenden(sid, a.speichern, a.bewertung, a.notiz)
    if not s:
        raise HTTPException(404, "Sitzung nicht gefunden")
    return s


@app.patch("/api/sitzungen/{sid}")
async def sitzung_aendern(sid: int, daten: dict, request: Request):
    s = _kochen(request).sitzung_aendern(sid, daten)
    if not s:
        raise HTTPException(404, "Sitzung nicht gefunden")
    return s


@app.delete("/api/sitzungen/{sid}", status_code=204)
async def sitzung_loeschen(sid: int, request: Request):
    if not _kochen(request).sitzung_loeschen(sid):
        raise HTTPException(404, "Sitzung nicht gefunden")


@app.get("/api/rezepte/{rid}/sitzungen")
async def rezept_sitzungen(rid: int, request: Request):
    return _kochen(request).sitzungen(rid)


@app.get("/api/rezepte/{rid}/statistik")
async def rezept_statistik(rid: int, request: Request):
    return _kochen(request).statistik(rid)


app.include_router(routen2.router)


# ====================================================================== Frontend (PWA)

# Nach einem Update darf kein Browser alte Oberflächendateien behalten (2.4.8):
# - „no-cache“: gespeicherte Dateien vor jeder Verwendung beim Server nachprüfen.
# - Die Startseite lädt alles unter static/v<version>/. Die Adressen sind nach jedem
#   Update neu, darum hilft das auch gegen Dateien, die ein Browser noch von
#   Versionen ohne „no-cache“ hat. JS-Module müssen sich deshalb relativ ("./…") laden.
NICHT_BEHALTEN = {"Cache-Control": "no-cache"}


class OberflaechenDateien(StaticFiles):
    def file_response(self, *args, **kwargs):
        antwort = super().file_response(*args, **kwargs)
        antwort.headers.update(NICHT_BEHALTEN)
        return antwort


def _mit_version(datei: str) -> str:
    return (STATIC / datei).read_text(encoding="utf-8").replace("__VERSION__", app.version)


app.mount(f"/static/v{app.version}", OberflaechenDateien(directory=STATIC), name="static_version")
app.mount("/static", OberflaechenDateien(directory=STATIC), name="static")


@app.get("/sw.js", include_in_schema=False)
async def service_worker():
    # Service Worker muss vom Wurzelpfad kommen, damit er die ganze App abdeckt
    return Response(_mit_version("sw.js"), media_type="application/javascript", headers=NICHT_BEHALTEN)


@app.get("/manifest.webmanifest", include_in_schema=False)
async def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json", headers=NICHT_BEHALTEN)


@app.get("/", include_in_schema=False)
async def startseite():
    return HTMLResponse(_mit_version("index.html"), headers=NICHT_BEHALTEN)
