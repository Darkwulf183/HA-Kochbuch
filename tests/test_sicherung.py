"""Stufe 5: Sicherung, Wiederherstellung, Rezept-Export."""

import io
import json
import zipfile
from datetime import date

from test_ki import jpg


def _befuellen_und_sichern(client):
    # Daten anlegen: Kochbuch, Foto, Plan, Kochsitzung, Geheimnis
    kb = client.post("/api/kochbuecher", json={"name": "Omas Rezepte"}).json()
    foto = client.post("/api/dateien", files={"datei": ("k.jpg", jpg(), "image/jpeg")}).json()
    r = client.get("/api/rezepte/1").json()
    r.update(kochbuch_ids=[kb["id"]], bild=foto["url"], tags=["Ofen"])
    client.put("/api/rezepte/1", json=r)
    client.post("/api/plan", json={"datum": date.today().isoformat(), "rezept_id": 1, "portionen": 4})
    s = client.post("/api/sitzungen", json={"rezept_id": 1, "portionen": 4}).json()
    client.post(f"/api/sitzungen/{s['id']}/abschluss", json={"speichern": True, "bewertung": 5})
    client.put("/api/einstellungen", json={"ki_api_key": "sk-geheim", "ha_token": "geheim"})

    antwort = client.get("/api/sicherung")
    assert antwort.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(antwort.content))
    daten = json.loads(z.read("sicherung.json"))
    assert "geheim" not in z.read("sicherung.json").decode()
    assert f"dateien/{foto['name']}" in z.namelist()
    assert len(daten["rezepte"]) == 1 and len(daten["sitzungen"]) == 1

    # In dieselbe Datenbank: nichts doppelt
    erg = client.post("/api/sicherung", files={"datei": ("s.zip", antwort.content, "application/zip")}).json()
    assert erg["rezepte"] == 0 and erg["uebersprungen"] == 1 and erg["plan"] == 0 and erg["sitzungen"] == 0
    return antwort.content


def test_sicherung_rundreise(client):
    _befuellen_und_sichern(client)


def test_wiederherstellen_in_leere_app(client, tmp_path, monkeypatch):
    inhalt = _befuellen_und_sichern(client)
    # „neue“ App: Rezept und alles löschen
    for r in client.get("/api/rezepte").json():
        client.delete(f"/api/rezepte/{r['id']}")
    client.delete("/api/papierkorb")
    for k in client.get("/api/kochbuecher").json():
        client.delete(f"/api/kochbuecher/{k['id']}")
    erg = client.post("/api/sicherung", files={"datei": ("s.zip", inhalt, "application/zip")}).json()
    assert erg["rezepte"] == 1 and erg["kochbuecher"] == 1 and erg["sitzungen"] == 1
    r = client.get("/api/rezepte").json()[0]
    kb = client.get("/api/kochbuecher").json()[0]
    assert r["kochbuch_ids"] == [kb["id"]] and r["tags"] == ["Ofen"]
    assert client.get("/" + r["bild"]).status_code == 200
    assert client.get(f"/api/rezepte/{r['id']}/statistik").json()["anzahl"] == 1
    heute = date.today().isoformat()
    # der alte Eintrag zeigt auf das gelöschte Rezept, dazu kommt der wiederhergestellte
    assert r["id"] in [p["rezept_id"] for p in client.get(f"/api/plan?von={heute}&bis={heute}").json()]


def test_keine_sicherung(client):
    r = client.post("/api/sicherung", files={"datei": ("x.zip", b"kein zip", "application/zip")})
    assert r.status_code == 422 and "keine Sicherung" in r.json()["detail"]


def test_rezept_export_referenzformat(client):
    r = client.get("/api/rezepte/1/export")
    assert r.headers["content-disposition"] == 'attachment; filename="izmir-kofte.granny"'
    assert client.get("/api/rezepte/1/export?endung=json").headers["content-disposition"].endswith('.json"')
    d = r.json()
    assert d["titel"] == "İzmir Köfte" and d["grund_portionen"] == 4 and d["format"] == "grannys-kitchen-box-rezept"
    assert d["zutaten"][1] == {"id": "0002", "menge": 1, "name": "Zwiebel, fein gerieben", "lebensmittel": "zwiebel"}
    assert "id" not in d and "bild" not in d


def test_granny_datei_mit_foto_hin_und_zurueck(client):
    foto = client.post("/api/dateien", files={"datei": ("k.jpg", jpg(), "image/jpeg")}).json()
    r = client.get("/api/rezepte/1").json()
    r["bild"] = foto["url"]
    client.put("/api/rezepte/1", json=r)
    d = client.get("/api/rezepte/1/export").json()
    assert d["bild_daten"].startswith("data:image/jpeg;base64,")
    # Empfänger: Entwurf mit dem Bild als data:-URL speichern -> Bild landet lokal
    neu = {k: d[k] for k in ("titel", "grund_portionen", "zutaten", "schritte")}
    neu.update(titel="Geteilt", bild=d["bild_daten"], portionen_bestaetigt=True)
    gespeichert = client.post("/api/rezepte", json=neu).json()
    assert gespeichert["bild"].startswith("api/dateien/")
    assert client.get("/" + gespeichert["bild"]).status_code == 200


def test_vormerken_fuer_doppelklick(client):
    d = client.get("/api/rezepte/1/export").json()
    vid = client.post("/api/import/vormerken", json=d).json()["id"]
    assert client.get(f"/api/import/vorgemerkt/{vid}").json()["titel"] == "İzmir Köfte"
    assert client.get(f"/api/import/vorgemerkt/{vid}").status_code == 404  # nur einmal
    assert client.post("/api/import/vormerken", json={"x": 1}).status_code == 422
