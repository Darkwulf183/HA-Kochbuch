import json
import re
from pathlib import Path

SEED = json.loads((Path(__file__).parents[1] / "kochbuch/app/seed/izmir_koefte.json").read_text(encoding="utf-8"))
STATIC = Path(__file__).parents[1] / "kochbuch/app/static"


def neues_rezept(**extra):
    d = {"titel": "Test", "grund_portionen": 2, "portionen_bestaetigt": True,
         "zutaten": [{"id": "0001", "menge": 200, "einheit": "g", "name": "Mehl"}],
         "schritte": [{"id": "s1", "titel": "Rühren", "text": "{0001} rühren."}]}
    d.update(extra)
    return d


def test_testrezept_beim_start(client):
    rezepte = client.get("/api/rezepte").json()
    assert len(rezepte) == 1
    r = rezepte[0]
    assert r["titel"] == "İzmir Köfte"
    assert r["grund_portionen"] == 4 and r["portionen_bestaetigt"] is True
    assert len(r["zutaten"]) == 18 and len(r["schritte"]) == 7
    assert sum(s.get("timer_sekunden") or 0 for s in r["schritte"]) == 68 * 60
    assert r["warnungen"] == []


def test_crud(client):
    r = client.post("/api/rezepte", json=neues_rezept()).json()
    assert r["id"] and r["portionen_einheit"] == "Personen"
    r["titel"] = "Geändert"
    assert client.put(f"/api/rezepte/{r['id']}", json=r).json()["titel"] == "Geändert"
    assert client.delete(f"/api/rezepte/{r['id']}").status_code == 204
    assert client.get(f"/api/rezepte/{r['id']}").status_code == 404


def test_grundportionen_pflicht(client):
    d = neues_rezept()
    del d["grund_portionen"]
    a = client.post("/api/rezepte", json=d)
    assert a.status_code == 422
    assert "wie viele Personen" in a.json()["detail"][0]
    assert client.post("/api/rezepte", json=neues_rezept(grund_portionen=0)).status_code == 422
    assert client.post("/api/rezepte", json=neues_rezept(grund_portionen=2.5)).status_code == 422


def test_import_braucht_bestaetigung(client):
    a = client.post("/api/rezepte", json=neues_rezept(portionen_bestaetigt=False))
    assert a.status_code == 422
    assert "bestätige" in a.json()["detail"][0]


def test_validierung_ids_und_einheiten(client):
    doppelt = neues_rezept(zutaten=[{"id": "0001", "name": "a"}, {"id": "0001", "name": "b"}])
    assert client.post("/api/rezepte", json=doppelt).status_code == 422
    falsch = neues_rezept(zutaten=[{"id": "0001", "menge": 1, "einheit": "Bund", "name": "Dill"}])
    assert client.post("/api/rezepte", json=falsch).status_code == 422


def test_unbekannter_platzhalter_warnt(client):
    r = client.post("/api/rezepte", json=neues_rezept(
        schritte=[{"id": "s1", "titel": "X", "text": "{0001} und {0099}"}])).json()
    assert len(r["warnungen"]) == 1 and "{0099}" in r["warnungen"][0]


def test_grundportionen_korrigieren_laesst_mengen(client):
    rid = client.get("/api/rezepte").json()[0]["id"]
    r = client.post(f"/api/rezepte/{rid}/grundportionen",
                    json={"neue_portionen": 6, "mengen_umrechnen": False}).json()
    assert r["grund_portionen"] == 6
    assert r["zutaten"][0]["menge"] == 500


def test_rezept_umrechnen(client):
    rid = client.get("/api/rezepte").json()[0]["id"]
    v = client.post(f"/api/rezepte/{rid}/grundportionen?vorschau=1",
                    json={"neue_portionen": 6, "mengen_umrechnen": True}).json()
    assert v["beispiele"][0] == "500 g Rinderhack (oder gemischt) → 750 g"
    assert client.get(f"/api/rezepte/{rid}").json()["grund_portionen"] == 4  # Vorschau speichert nicht
    r = client.post(f"/api/rezepte/{rid}/grundportionen",
                    json={"neue_portionen": 6, "mengen_umrechnen": True}).json()
    z = {x["id"]: x for x in r["zutaten"]}
    assert r["grund_portionen"] == 6
    assert z["0001"]["menge"] == 750
    assert z["0003"]["menge"] == 3        # Knoblauch 2 → 3
    assert z["0009"]["menge"] == 2.25     # Salz 1,5 TL → 2,25
    assert z["0017"]["menge"] == 600      # Wasser 400 ml → 600


def test_portionen_merken(client):
    rid = client.get("/api/rezepte").json()[0]["id"]
    r = client.post(f"/api/rezepte/{rid}/portionen-merken?portionen=6").json()
    assert r["zuletzt_gewaehlte_portionen"] == 6


def test_frontend_wird_ausgeliefert(client):
    assert "Granny's Kitchen Box" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/sw.js").status_code == 200
    assert client.get("/manifest.webmanifest").json()["lang"] == "de"


def test_nach_update_keine_alte_oberflaeche(client):
    """Alle Dateien der Oberfläche haben je Version eine eigene Adresse und werden nachgeprüft (2.4.8)."""
    version = client.get("/api/info").json()["version"]
    seite, sw = client.get("/"), client.get("/sw.js")
    for antwort in (seite, sw):
        assert "__VERSION__" not in antwort.text
        assert antwort.headers["cache-control"] == "no-cache"
    assert f'const CACHE = "kochbuch-{version}"' in sw.text
    adressen = re.findall(r'"(static/[^"]+)"', seite.text + sw.text)
    assert f"static/v{version}/einstellungen.js" in adressen
    for adresse in adressen:
        assert adresse.startswith(f"static/v{version}/")
        antwort = client.get("/" + adresse)
        assert antwort.status_code == 200 and antwort.headers["cache-control"] == "no-cache"
    # unverändert: nur kurze Rückfrage, kein erneutes Laden
    pruefung = client.get("/" + adressen[0], headers={"If-None-Match": client.get("/" + adressen[0]).headers["etag"]})
    assert pruefung.status_code == 304 and pruefung.headers["cache-control"] == "no-cache"
    # alle JS-Dateien stehen in der Offline-Liste des Service Workers
    for datei in STATIC.glob("*.js"):
        assert datei.name == "sw.js" or f"static/v{version}/{datei.name}" in adressen


def test_info_modus(client, monkeypatch):
    info = client.get("/api/info").json()
    assert info["modus"] == "server" and info["ha"] is False and info["version"]
    monkeypatch.setenv("KOCHBUCH_MODUS", "windows")
    assert client.get("/api/info", headers={"Host": "127.0.0.1:8099"}).json()["modus"] == "windows"


def test_thema_einstellung(client):
    assert client.get("/api/einstellungen").json()["thema"] == "auto"
    assert client.put("/api/einstellungen", json={"thema": "hell"}).status_code == 200
    assert client.get("/api/einstellungen").json()["thema"] == "hell"
    # Unsinn wird abgelehnt, alter Wert bleibt
    assert client.put("/api/einstellungen", json={"thema": "lila"}).status_code >= 400
    assert client.get("/api/einstellungen").json()["thema"] == "hell"
