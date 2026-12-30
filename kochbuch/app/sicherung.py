"""Stufe 5: Sicherung (ZIP mit allen Daten und Fotos) und Rezept-Export.

Die Sicherung enthält keine Zugangsdaten (HA-Token, KI-Keys). Beim
Wiederherstellen wird **hinzugefügt**, nie überschrieben: vorhandene Rezepte
bleiben, doppelte (gleicher Titel und gleiche Zutaten) werden übersprungen.
Der Papierkorb ist nicht enthalten. Liegt ein Rezept aus der Sicherung gerade
im Papierkorb, wird es von dort zurückgeholt statt doppelt angelegt.
"""

from __future__ import annotations

import base64
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .dateien import NAME_RE, bild_normalisieren
from .db import Datenbank
from .einstellungen import GEHEIM
from .organisation import STANDARD_NAME
from .models import RezeptBasis

FORMAT = "grannys-kitchen-box-sicherung"
MAX_ZIP = 500 * 1024 * 1024


class SicherungsFehler(ValueError):
    pass


def dateinamen(rezept: dict) -> set[str]:
    namen = set(rezept.get("originale") or [])
    bild = rezept.get("bild") or ""
    if bild.startswith("api/dateien/"):
        namen.add(bild.removeprefix("api/dateien/"))
    return {n for n in namen if NAME_RE.match(n)}


def erstellen(db: Datenbank, dateiordner: Path, version: str) -> bytes:
    con = db.con
    rezepte = [r.model_dump() for r in db.alle()]
    for r in rezepte:
        r.pop("warnungen", None)
        r.pop("analyse", None)
        r.pop("geloescht", None)
    try:  # Release 2.0: eigene und geänderte Lebensmittel
        lebensmittel = [dict(x) for x in con.execute("SELECT * FROM lebensmittel WHERE eigen=1")]
    except Exception:  # noqa: BLE001 – ältere Datenbank ohne Tabelle
        lebensmittel = []
    einst = json.loads((con.execute("SELECT daten FROM einstellungen WHERE id=1").fetchone() or ["{}"])[0])
    for k in GEHEIM:
        einst.pop(k, None)
    daten = {
        "format": FORMAT, "version": version,
        "erstellt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rezepte": rezepte,
        "kochbuecher": [dict(x) for x in con.execute("SELECT * FROM kochbuecher")],
        "plan": [dict(x) for x in con.execute("SELECT * FROM plan")],
        "sitzungen": [dict(x) for x in con.execute("SELECT * FROM sitzungen WHERE status='gespeichert'")],
        "einstellungen": einst,
        "lebensmittel": lebensmittel,
    }
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("sicherung.json", json.dumps(daten, ensure_ascii=False, indent=1))
        for r in rezepte:
            for name in sorted(dateinamen(r)):
                pfad = dateiordner / name
                if pfad.exists():
                    z.write(pfad, f"dateien/{name}")
    return puffer.getvalue()


def wiederherstellen(db: Datenbank, dateiordner: Path, inhalt: bytes) -> dict:
    if len(inhalt) > MAX_ZIP:
        raise SicherungsFehler("Die Datei ist zu groß.")
    try:
        z = zipfile.ZipFile(io.BytesIO(inhalt))
        daten = json.loads(z.read("sicherung.json"))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as e:
        raise SicherungsFehler("Das ist keine Sicherung von Granny's Kitchen Box.") from e
    if daten.get("format") != FORMAT:
        raise SicherungsFehler("Das ist keine Sicherung von Granny's Kitchen Box.")
    con = db.con
    zaehler = {"rezepte": 0, "uebersprungen": 0, "kochbuecher": 0, "plan": 0, "sitzungen": 0, "dateien": 0}

    # Eigene Lebensmittel (2.0): fehlende ergänzen, vorhandene nicht überschreiben
    zaehler["lebensmittel"] = 0
    for lm in daten.get("lebensmittel", []):
        try:
            if con.execute("SELECT 1 FROM lebensmittel WHERE schluessel=? AND eigen=1", (lm["schluessel"],)).fetchone():
                continue
            con.execute("""INSERT OR REPLACE INTO lebensmittel (schluessel, name, synonyme, abteilung, naehrwerte, allergene,
                           histamin, stueck_g, dichte, merkmale, gruppe, eigen, geaendert) VALUES (?,?,?,?,?,?,?,?,?,?,?,1,?)""",
                        (lm["schluessel"], lm["name"], lm.get("synonyme", "[]"), lm.get("abteilung", "sonstiges"),
                         lm.get("naehrwerte", "{}"), lm.get("allergene", "[]"), lm.get("histamin", 0), lm.get("stueck_g"),
                         lm.get("dichte", 1), lm.get("merkmale", ""), lm.get("gruppe", ""), lm.get("geaendert", "")))
            zaehler["lebensmittel"] += 1
        except (KeyError, Exception):  # noqa: BLE001 – einzelne kaputte Einträge überspringen
            continue

    # Kochbücher: gleiche Namen zusammenlegen
    kb_map: dict[int, int] = {}
    vorhanden_kb = {r["name"].lower(): r["id"] for r in con.execute("SELECT id, name FROM kochbuecher")}
    standard = con.execute("SELECT id, name FROM kochbuecher WHERE standard=1").fetchone()
    # Standard-Kochbuch zuerst: Es kann hier den Namen wechseln, danach ist der alte Name wieder frei
    for k in sorted(daten.get("kochbuecher", []), key=lambda k: not k.get("standard")):
        if k.get("standard") and standard:  # Standard-Kochbuch auf das hiesige legen (2.5)
            kb_map[k["id"]] = standard["id"]
            # Hier noch nicht umbenannt: den Namen aus der Sicherung übernehmen
            if standard["name"] == STANDARD_NAME and k["name"].lower() not in vorhanden_kb:
                con.execute("UPDATE kochbuecher SET name=? WHERE id=?", (k["name"], standard["id"]))
                if vorhanden_kb.get(STANDARD_NAME.lower()) == standard["id"]:
                    del vorhanden_kb[STANDARD_NAME.lower()]
                vorhanden_kb[k["name"].lower()] = standard["id"]
            continue
        if k["name"].lower() in vorhanden_kb:
            kb_map[k["id"]] = vorhanden_kb[k["name"].lower()]
        else:
            cur = con.execute("INSERT INTO kochbuecher (name, beschreibung) VALUES (?, ?)", (k["name"], k.get("beschreibung", "")))
            kb_map[k["id"]] = vorhanden_kb[k["name"].lower()] = cur.lastrowid
            zaehler["kochbuecher"] += 1

    # Rezepte: doppelte (Titel + Zutaten gleich) überspringen
    def fingerabdruck(titel: str, zutaten: list) -> str:
        return json.dumps([titel.strip().lower(), [(z["name"], z.get("menge"), z.get("einheit")) for z in zutaten]], ensure_ascii=False)

    bekannt = {fingerabdruck(r.titel, [z.model_dump() for z in r.zutaten]): r.id for r in db.alle()}
    im_papierkorb = {fingerabdruck(r.titel, [z.model_dump() for z in r.zutaten]): r.id for r in db.geloeschte()}
    schon_da = {r[0] for r in con.execute("SELECT id FROM rezepte")}  # auch im Papierkorb
    r_map: dict[int, int] = {}
    quelle: dict[int, dict] = {}  # Rezept aus der Sicherung zu jeder alten ID
    namen_im_zip = set(z.namelist())
    for r in daten.get("rezepte", []):
        alt_id = r.pop("id")
        for k in ("erstellt", "geaendert", "warnungen", "analyse"):
            r.pop(k, None)
        quelle[alt_id] = r
        fa = fingerabdruck(r["titel"], r.get("zutaten", []))
        if fa in bekannt:
            r_map[alt_id] = bekannt[fa]
            zaehler["uebersprungen"] += 1
            continue
        if fa in im_papierkorb:
            zurueck = db.wiederherstellen(im_papierkorb[fa])
            zurueck.kochbuch_ids = sorted({*zurueck.kochbuch_ids, *(kb_map[i] for i in r.get("kochbuch_ids", []) if i in kb_map)})
            db.speichern(zurueck.id, RezeptBasis(**zurueck.model_dump(include=set(RezeptBasis.model_fields))))
            r_map[alt_id] = bekannt[fa] = zurueck.id
            zaehler["rezepte"] += 1
            continue
        for name in dateinamen(r):
            ziel = dateiordner / name
            if f"dateien/{name}" in namen_im_zip and not ziel.exists():
                ziel.write_bytes(z.read(f"dateien/{name}"))
                zaehler["dateien"] += 1
        r["kochbuch_ids"] = [kb_map[i] for i in r.get("kochbuch_ids", []) if i in kb_map]
        neu = db.anlegen(RezeptBasis(**r))
        r_map[alt_id] = bekannt[fa] = neu.id
        zaehler["rezepte"] += 1

    # Verlinkte Mischungen (Rubs) und Varianten auf die neuen IDs umbiegen. Rezepte, die es hier schon gab
    # (auch aus dem Papierkorb geholte), haben hiesige IDs: nur ersetzen, wenn das Ziel nicht mehr da ist.
    for alt_id, neu_id in r_map.items():
        neu = db.holen(neu_id)
        if not neu:
            continue
        geaendert = False
        behalten = schon_da if neu_id in schon_da else set()
        for zt, alt in zip(neu.zutaten, quelle[alt_id].get("zutaten", [])):
            if zt.rezept_id is not None and zt.rezept_id not in behalten:
                zt.rezept_id = r_map.get(alt.get("rezept_id"))
                geaendert = True
        if neu.variante_von is not None and neu.variante_von not in behalten:
            neu.variante_von = r_map.get(quelle[alt_id].get("variante_von"))
            geaendert = True
        if geaendert:
            db.speichern(neu_id, RezeptBasis(**neu.model_dump(include=set(RezeptBasis.model_fields))))

    # Wochenplan
    for p in daten.get("plan", []):
        rid = r_map.get(p["rezept_id"]) if p.get("rezept_id") else None
        if p.get("rezept_id") and rid is None:
            continue
        doppelt = con.execute("SELECT 1 FROM plan WHERE datum=? AND mahlzeit=? AND IFNULL(rezept_id,0)=? AND titel=?",
                              (p["datum"], p["mahlzeit"], rid or 0, p.get("titel", ""))).fetchone()
        if doppelt:
            continue
        con.execute("INSERT INTO plan (datum, mahlzeit, rezept_id, titel, portionen, notiz, erstellt, uhrzeit) VALUES (?,?,?,?,?,?,?,?)",
                    (p["datum"], p["mahlzeit"], rid, p.get("titel", ""), p.get("portionen"), p.get("notiz", ""), p["erstellt"], p.get("uhrzeit")))
        zaehler["plan"] += 1

    # Kochsitzungen (Statistik)
    for s in daten.get("sitzungen", []):
        rid = r_map.get(s["rezept_id"])
        if rid is None:
            continue
        if con.execute("SELECT 1 FROM sitzungen WHERE rezept_id=? AND start=?", (rid, s["start"])).fetchone():
            continue
        con.execute("""INSERT INTO sitzungen (rezept_id, portionen, start, ende, status, ereignisse, auswertung, bewertung, notiz)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (rid, s["portionen"], s["start"], s.get("ende"), "gespeichert", s.get("ereignisse", "[]"),
                     s.get("auswertung"), s.get("bewertung"), s.get("notiz")))
        zaehler["sitzungen"] += 1
    con.commit()
    return zaehler


def rezept_export(r: dict, dateiordner: Optional[Path] = None) -> dict:
    """Ein Rezept im Referenzformat (CLAUDE.md 3.3) plus Einordnung.
    Mit dateiordner wird ein lokal gespeichertes Bild verkleinert mitgegeben
    (bild_daten als data:-URL), damit die .granny-Datei das Foto enthält."""
    felder = ("titel", "beschreibung", "grund_portionen", "portionen_einheit", "zutaten", "schritte",
              "notizen", "tags", "quelle_url")
    aus = {k: r[k] for k in felder if r.get(k) not in (None, "", [])}
    # lebensmittel (Schlüssel) ist portabel; rezept_id (lokale ID) und pruefen nicht
    aus["zutaten"] = [{k: v for k, v in z.items() if v is not None and k not in ("rezept_id", "pruefen")} for z in r["zutaten"]]
    if r.get("art") == "mischung":
        aus["art"] = "mischung"
    aus["schritte"] = [{k: v for k, v in s.items() if v is not None} for s in r["schritte"]]
    aus["format"] = "grannys-kitchen-box-rezept"
    bild = r.get("bild") or ""
    from .youtube import ist_youtube_bild  # noqa: PLC0415

    if ist_youtube_bild(r.get("bild_quelle")) or ist_youtube_bild(bild):
        bild = ""  # fremdes Video-Vorschaubild nicht weitergeben (2.3)
    if bild.startswith(("http://", "https://")):
        aus["bild"] = bild
    elif dateiordner is not None and bild.startswith("api/dateien/"):
        try:
            roh = (dateiordner / bild.rsplit("/", 1)[-1]).read_bytes()
            klein = bild_normalisieren(roh, max_kante=1200)
            aus["bild_daten"] = "data:image/jpeg;base64," + base64.b64encode(klein).decode()
        except Exception:  # Bild fehlt oder kaputt: Rezept trotzdem exportieren
            pass
    if r.get("bild_quelle") and ("bild" in aus or "bild_daten" in aus):
        aus["bild_quelle"] = r["bild_quelle"]
    return aus
