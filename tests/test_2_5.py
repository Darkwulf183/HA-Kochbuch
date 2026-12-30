"""Version 2.5: Standard-Kochbuch, KI-Lampe, neue Einstellungen."""

import asyncio
import sqlite3

import httpx
import pytest

from app import ki
from app.einstellungen import Einstellungen
from app.organisation import Organisation


def _buecher(client):
    return {k["name"]: k for k in client.get("/api/kochbuecher").json()}


# ---------------------------------------------------------------- Standard-Kochbuch

def test_standard_kochbuch_umbenennen_aber_nicht_loeschen(client):
    k = _buecher(client)["Meine Rezepte"]
    assert k["standard"] and k["anzahl"] == 1  # Testrezept ohne Kochbuch
    r = client.delete(f"/api/kochbuecher/{k['id']}")
    assert r.status_code == 409 and "Umbenennen" in r.json()["detail"]
    assert client.put(f"/api/kochbuecher/{k['id']}", json={"name": "Familie"}).status_code == 200
    assert client.put(f"/api/kochbuecher/{k['id']}", json={"name": "   "}).status_code == 422
    assert _buecher(client)["Familie"]["standard"] and len(_buecher(client)) == 1


def test_rezepte_ohne_kochbuch_gehoeren_zum_standard(client):
    suppen = client.post("/api/kochbuecher", json={"name": "Suppen"}).json()["id"]
    r = client.get("/api/rezepte/1").json()
    client.put("/api/rezepte/1", json={**r, "kochbuch_ids": [suppen]})
    b = _buecher(client)
    assert (b["Meine Rezepte"]["anzahl"], b["Suppen"]["anzahl"]) == (0, 1)
    client.delete(f"/api/kochbuecher/{suppen}")  # Rezept fällt zurück ins Standard-Kochbuch
    assert _buecher(client)["Meine Rezepte"]["anzahl"] == 1
    client.put("/api/rezepte/1", json={**r, "kochbuch_ids": [999]})  # Kochbuch gibt es nicht (mehr)
    assert _buecher(client)["Meine Rezepte"]["anzahl"] == 1


def test_update_von_2_4():
    """Vorhandene Kochbücher bleiben; „Meine Rezepte“ gibt es danach genau einmal, auch nach Neustart."""
    for vorher in ([], ["Suppen"], ["Suppen", "meine rezepte"]):
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        con.execute("CREATE TABLE rezepte (id INTEGER, kochbuch_ids TEXT, geloescht TEXT)")
        con.execute("CREATE TABLE kochbuecher (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, beschreibung TEXT NOT NULL DEFAULT '')")
        con.executemany("INSERT INTO kochbuecher (name) VALUES (?)", [(n,) for n in vorher])
        Organisation(con)
        buecher = Organisation(con).kochbuecher()
        assert len(buecher) == len({n.lower() for n in vorher} | {"meine rezepte"})
        assert [b["standard"] for b in buecher].count(True) == 1 and buecher[0]["name"].lower() == "meine rezepte"


def test_sicherung_mit_umbenanntem_standard(client):
    k = _buecher(client)["Meine Rezepte"]["id"]
    r = client.get("/api/rezepte/1").json()
    client.put("/api/rezepte/1", json={**r, "kochbuch_ids": [k]})
    client.put(f"/api/kochbuecher/{k}", json={"name": "Familie"})
    zip_ = client.get("/api/sicherung").content

    def einspielen():
        client.delete("/api/rezepte/1")
        client.delete("/api/papierkorb")
        return client.post("/api/sicherung", files={"datei": ("s.zip", zip_, "application/zip")}).json()

    client.put(f"/api/kochbuecher/{k}", json={"name": "Meine Rezepte"})  # wie frisch installiert
    assert einspielen()["kochbuecher"] == 0
    assert list(_buecher(client)) == ["Familie"] and _buecher(client)["Familie"]["anzahl"] == 1
    client.put(f"/api/kochbuecher/{k}", json={"name": "Zuhause"})  # hier selbst umbenannt: Name bleibt
    einspielen()
    assert list(_buecher(client)) == ["Zuhause"]


def test_sicherung_standard_umbenannt_und_alter_name_neu_vergeben(client):
    """„Meine Rezepte“ heißt jetzt „Familie“, dazu ein neues Kochbuch „Meine Rezepte“: bleibt getrennt."""
    k = _buecher(client)["Meine Rezepte"]["id"]
    client.put(f"/api/kochbuecher/{k}", json={"name": "Familie"})
    neu = client.post("/api/kochbuecher", json={"name": "Meine Rezepte"}).json()["id"]
    r = client.get("/api/rezepte/1").json()
    client.put("/api/rezepte/1", json={**r, "kochbuch_ids": [neu]})
    zip_ = client.get("/api/sicherung").content
    # wie frisch installiert
    client.delete("/api/rezepte/1")
    client.delete("/api/papierkorb")
    client.delete(f"/api/kochbuecher/{neu}")
    client.put(f"/api/kochbuecher/{k}", json={"name": "Meine Rezepte"})
    client.post("/api/sicherung", files={"datei": ("s.zip", zip_, "application/zip")})
    b = _buecher(client)
    assert b["Familie"]["standard"] and b["Familie"]["anzahl"] == 0
    assert not b["Meine Rezepte"]["standard"] and b["Meine Rezepte"]["anzahl"] == 1


def test_neue_einstellungen(client):
    e = client.get("/api/einstellungen").json()
    assert e["startseite_kochbuecher"] is True and e["kosten_hinweis_gesehen"] is False
    e = client.put("/api/einstellungen", json={"startseite_kochbuecher": False, "kosten_hinweis_gesehen": True}).json()
    assert e["startseite_kochbuecher"] is False and e["kosten_hinweis_gesehen"] is True


# ---------------------------------------------------------------- KI-Lampe

def _status(antwort, **einst):
    anfragen = []

    def handler(req):
        anfragen.append(req)
        a = antwort(req)
        if isinstance(a, Exception):
            raise a
        return a
    s = asyncio.run(ki.status(Einstellungen(**einst), transport=httpx.MockTransport(handler)))
    return s, anfragen


def test_lampe_ohne_ki(client):
    assert client.get("/api/ki/status").json()["status"] == "aus"
    client.put("/api/einstellungen", json={"ki_anbieter": "claude"})  # ausgewählt, aber kein Key
    s = client.get("/api/ki/status").json()
    assert s["status"] == "fehler" and "API-Key" in s["meldung"]


@pytest.mark.parametrize("name,adresse,kopf", [
    ("claude", "https://api.anthropic.com/v1/models/claude-opus-5-5", ("x-api-key", "k1")),
    ("openai", "https://api.openai.com/v1/models", ("authorization", "Bearer k1")),
    ("gemini", "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash", ("x-goog-api-key", "k1")),
])
def test_lampe_dienste(name, adresse, kopf):
    s, anfragen = _status(lambda r: httpx.Response(200, json={}), ki_anbieter=name, ki_api_key="k1")
    assert s["status"] == "ok" and s["dienst"] == ki.ANBIETER[name]["name"]
    assert len(anfragen) == 1 and anfragen[0].method == "GET"  # nur Modell-Liste, kostet nichts
    assert str(anfragen[0].url) == adresse and anfragen[0].headers[kopf[0]] == kopf[1]
    s, _ = _status(lambda r: httpx.Response(401), ki_anbieter=name, ki_api_key="k1")
    assert s["status"] == "fehler" and "ungültig" in s["meldung"]
    s, _ = _status(lambda r: httpx.ConnectError("k1 weg"), ki_anbieter=name, ki_api_key="k1")
    assert s["status"] == "fehler" and "nicht erreichbar" in s["meldung"] and "k1" not in str(s)


def test_lampe_gemini_falscher_key():
    s, _ = _status(lambda r: httpx.Response(400, json={"error": {"message": "API key not valid."}}), ki_anbieter="gemini", ki_api_key="k")
    assert "ungültig" in s["meldung"]


def test_lampe_eingeschraenkter_key_gilt_als_verbunden():
    """Ein OpenAI-Key ohne Recht auf die Modell-Liste kann trotzdem Rezepte auslesen."""
    s, _ = _status(lambda r: httpx.Response(403), ki_anbieter="openai", ki_api_key="k")
    assert s["status"] == "ok"


def test_lampe_ollama():
    def mit(*modelle):
        return lambda r: httpx.Response(200, json={"models": [{"name": m} for m in modelle]})
    e = {"ki_anbieter": "ollama", "ki_modell": "qwen3-vl:4b-instruct"}
    assert _status(mit("qwen3-vl:4b-instruct"), **e)[0]["status"] == "ok"
    assert "noch nicht geladen" in _status(mit("llama3"), **e)[0]["meldung"]
    assert _status(mit("qwen3-vl:latest"), ki_anbieter="ollama")[0]["status"] == "ok"  # alte Vorgabe bis 2.4.3
    assert "Läuft Ollama" in _status(lambda r: httpx.ConnectError("x"), **e)[0]["meldung"]
    assert "kein Ollama" in _status(lambda r: httpx.Response(200, text="<html>"), **e)[0]["meldung"]


def test_lampe_ersatz_dienst():
    s, _ = _status(lambda r: httpx.Response(401 if "openai" in r.url.host else 200), ki_anbieter="openai", ki_api_key="a",
                   ki_ersatz_anbieter="gemini", ki_ersatz_api_key="b")
    assert s["status"] == "ok" and s["ersatz"] and s["dienst"] == "Google Gemini" and "ungültig" in s["meldung"]


def test_lampe_unbekannter_dienst_oder_kaputte_adresse():
    assert _status(lambda r: httpx.Response(200), ki_anbieter="weg")[0]["status"] == "fehler"
    s = asyncio.run(ki.status(Einstellungen(ki_anbieter="ollama", ki_basis_url="http://[kaputt")))
    assert s["status"] == "fehler"
