"""Release 2.0: Lebensmittel, Nährwerte, Profil, Gewürze, Vorschläge,
Meal-Prep, Kochstart, Tagesbilanz, REST für HA, Import aus anderen Apps."""

import asyncio
import base64
import gzip
import importlib
import io
import json
import sqlite3
import zipfile
from datetime import date, datetime, timedelta

import httpx
import pytest

import fake_ha
from app.einstellungen import Profil
from app.lebensmittel import LebensmittelSpeicher, gramm
from app.naehrwerte import nutri_score, rezept_analysieren

KOEFTE = 1


def _speicher():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    return LebensmittelSpeicher(con)


# ---------------------------------------------------------------- Lebensmittel und Nährwerte

def test_zuordnung_koefte_vollstaendig(client):
    r = client.get(f"/api/rezepte/{KOEFTE}").json()
    assert all(z["lebensmittel"] and not z["pruefen"] for z in r["zutaten"])
    nach_name = {z["name"]: z["lebensmittel"] for z in r["zutaten"]}
    assert nach_name["Knoblauchzehen, gepresst"] == "knoblauch"
    assert nach_name["Pul Biber (Chiliflocken), optional"] == "chiliflocken"
    assert nach_name["grüne Spitzpaprika (Sivri Biber)"] == "paprika_gruen"


def test_analyse_koefte_plausibel(client):
    a = client.get(f"/api/rezepte/{KOEFTE}").json()["analyse"]
    assert a["abdeckung"]["zuverlaessig"] and not a["abdeckung"]["fehlend"]
    assert 450 < a["portion"]["kcal"] < 800, a["portion"]
    assert a["nutri_score"]["schaetzung"] and a["nutri_score"]["klasse"] in "ABCDE"
    assert sum(a["makros"].values()) in (99, 100, 101)
    assert a["gruppe"] == "rind"
    assert a["be"] == round(a["portion"]["kh"] / 12, 1)
    assert a["profil"]["ampel"] is None  # kein Profil eingerichtet


def test_gramm_umrechnung():
    s = _speicher()
    assert gramm(2, "EL", "Öl", s.holen("oel")) == pytest.approx(27.6)
    assert gramm(2, None, "Knoblauchzehen", s.holen("knoblauch")) == 8
    assert gramm(1, None, "Dose Kichererbsen", s.holen("kichererbsen")) == 400
    assert gramm(1, "Prise", "Salz", s.holen("salz")) == 0.4
    assert gramm(None, "g", "Salz", s.holen("salz")) is None
    assert gramm(3, None, "Unbekanntes", None) is None


def test_nutri_score_grenzen():
    assert nutri_score({"kcal": 30, "zucker": 2, "ges_fett": 0, "salz": 0, "ballaststoffe": 3, "eiweiss": 1}, 90)["klasse"] == "A"
    assert nutri_score({"kcal": 550, "zucker": 50, "ges_fett": 18, "salz": 0.3, "ballaststoffe": 2, "eiweiss": 6}, 0)["klasse"] == "E"


def test_unbekannte_zutat_wird_markiert(client):
    r = client.post("/api/rezepte", json={
        "titel": "Test", "grund_portionen": 2, "portionen_bestaetigt": True,
        "zutaten": [{"id": "0001", "menge": 100, "einheit": "g", "name": "Xylofix-Paste"},
                    {"id": "0002", "menge": 200, "einheit": "g", "name": "Rinderhackfleisch vom Metzger"}],
        "schritte": [{"id": "s1", "titel": "Los", "text": "{0001} und {0002}"}]}).json()
    z1, z2 = r["zutaten"]
    assert z1["lebensmittel"] is None and z1["pruefen"]
    assert z2["lebensmittel"] == "rinderhack" and z2["pruefen"]  # unsicherer Treffer → prüfen
    assert "Xylofix-Paste" in r["analyse"]["abdeckung"]["fehlend"]
    # bewusst ohne Zuordnung
    r["zutaten"][0]["lebensmittel"] = ""
    r["zutaten"][0]["pruefen"] = False
    r["zutaten"][1]["pruefen"] = False
    r2 = client.put(f"/api/rezepte/{r['id']}", json={**r, "portionen_bestaetigt": True}).json()
    assert r2["zutaten"][0]["lebensmittel"] == "" and not r2["zutaten"][0]["pruefen"]
    assert r2["zutaten"][1]["lebensmittel"] == "rinderhack" and not r2["zutaten"][1]["pruefen"]


def test_eigenes_lebensmittel(client):
    neu = client.put("/api/lebensmittel", json={"name": "Omas Pflaumenmus", "abteilung": "konserven",
                                                "naehrwerte": {"kcal": 200, "kh": 48, "zucker": 45}, "allergene": ["sulfit", "quatsch"]}).json()
    assert neu["schluessel"].startswith("eigen_") and neu["eigen"] and neu["allergene"] == ["sulfit"]
    assert client.post("/api/lebensmittel/zuordnen", json={"name": "Omas Pflaumenmus"}).json()["schluessel"] == neu["schluessel"]
    # Grundlebensmittel ändern und zurücksetzen
    zw = next(x for x in client.get("/api/lebensmittel").json() if x["schluessel"] == "zwiebel")
    zw["stueck_g"] = 120
    assert client.put("/api/lebensmittel", json=zw).json()["eigen"]
    client.delete("/api/lebensmittel/zwiebel")
    zw = next(x for x in client.get("/api/lebensmittel").json() if x["schluessel"] == "zwiebel")
    assert zw["stueck_g"] == 80 and not zw["eigen"]
    assert client.delete(f"/api/lebensmittel/{neu['schluessel']}").status_code == 204


def test_cola_und_currywurst_werden_erkannt():
    s = _speicher()
    for name, ziel in [("Coca-Cola", "cola"), ("Coca Cola", "cola"), ("Cola light", "cola_zero"),
                       ("Fanta", "limonade"), ("Currywurst", "wurst"), ("Curryketchup", "ketchup"),
                       ("Aprikosenmarmelade", "marmelade"), ("Kirschkonfitüre", "marmelade"), ("Nutella", "nussnougat"),
                       ("Prosecco", "sekt"), ("Espresso", "kaffee"), ("Sauce Hollandaise", "sosse_hell"),
                       ("Kohlrabi", "kohlrabi"), ("Zwiebelmett", "hack_gemischt"),
                       ("Chilliflocken", "chiliflocken"), ("Chili-Flocken", "chiliflocken"), ("Kumin", "kreuzkuemmel"),
                       ("Zimt gemahlen", "zimt"), ("getrockneter Thymian", "thymian"), ("Getrocknete Tomaten", "tomaten_getr"),
                       ("Glas eingelegte Peperoni", "peperoni"), ("Cornichons", "gewuerzgurken"), ("Packung Nudeln", "nudeln"),
                       ("1 Glas Kirschen", "kirschen"), ("Msp. Muskat", "muskat")]:
        assert s.zuordnen(name) == (ziel, True), name


def test_offene_zutaten_werden_nachzugeordnet(client):
    r = client.post("/api/rezepte", json={
        "titel": "Brause-Test", "grund_portionen": 2, "portionen_bestaetigt": True,
        "zutaten": [{"id": "0001", "menge": 200, "einheit": "ml", "name": "Xylofix-Trunk"},
                    {"id": "0002", "menge": 1, "name": "Glibberzeug"}],
        "schritte": [{"id": "s1", "titel": "Los", "text": "{0001} und {0002}"}]}).json()
    assert r["zutaten"][0]["lebensmittel"] is None and r["zutaten"][0]["pruefen"]
    r["zutaten"][1]["lebensmittel"] = ""  # bewusst ohne Zuordnung bleibt so
    client.put(f"/api/rezepte/{r['id']}", json=r)
    neu = client.put("/api/lebensmittel", json={"name": "Xylofix-Trunk", "abteilung": "getraenke",
                                                "naehrwerte": {"kcal": 40, "kh": 10, "zucker": 10}}).json()
    assert neu["nachzugeordnet"] == 1
    r2 = client.get(f"/api/rezepte/{r['id']}").json()
    assert r2["zutaten"][0]["lebensmittel"] == neu["schluessel"] and not r2["zutaten"][0]["pruefen"]
    assert r2["zutaten"][1]["lebensmittel"] == ""
    assert r2["analyse"]["portion"]["kcal"] == 40


def test_nachzuordnen_beim_start():
    from app.db import Datenbank
    from app.migration import offene_nachzuordnen
    from app.models import RezeptBasis
    db = Datenbank(":memory:")
    s = LebensmittelSpeicher(db.con)
    r = db.anlegen(RezeptBasis(titel="Currywurst", grund_portionen=2, portionen_bestaetigt=True,
                               zutaten=[{"id": "0001", "menge": 330, "einheit": "ml", "name": "Coca-Cola", "pruefen": True}],
                               schritte=[]))
    assert db.holen(r.id).zutaten[0].lebensmittel is None
    assert offene_nachzuordnen(db, s) == 1
    assert db.holen(r.id).zutaten[0].lebensmittel == "cola"
    assert offene_nachzuordnen(db, s) == 0
    # gelb (unbestätigt) mit falschem Treffer → sicherer Treffer ersetzt ihn; bestätigte bleiben
    r2 = db.anlegen(RezeptBasis(titel="Pizza", grund_portionen=2, portionen_bestaetigt=True, schritte=[], zutaten=[
        {"id": "0001", "menge": 1, "name": "Glas eingelegte Peperoni", "lebensmittel": "paprika_gruen", "pruefen": True},
        {"id": "0002", "menge": 1, "name": "Peperoni", "lebensmittel": "paprika_gruen", "pruefen": False}]))
    assert offene_nachzuordnen(db, s) == 1
    z = db.holen(r2.id).zutaten
    assert (z[0].lebensmittel, z[0].pruefen) == ("peperoni", False) and z[1].lebensmittel == "paprika_gruen"


# ---------------------------------------------------------------- Profil und Ampel

def test_profil_ampel(client):
    client.put("/api/einstellungen", json={"profil": {"allergien": ["ei"], "gluten": True, "mag_nicht": ["Paprika"]}})
    p = client.get(f"/api/rezepte/{KOEFTE}").json()["analyse"]["profil"]
    assert p["ampel"] == "rot"
    gruende = {t["grund"]: t["zutaten"] for t in p["treffer"]}
    assert gruende["Allergie: Eier"] == ["Ei"]
    assert "Paniermehl oder eingeweichtes Toastbrot" in gruende["Gluten"]
    assert "grüne Spitzpaprika (Sivri Biber)" in p["mag_nicht"]
    assert "keine ärztliche Beratung" in p["hinweis"]
    client.put("/api/einstellungen", json={"profil": {"laktose": True}})
    assert client.get(f"/api/rezepte/{KOEFTE}").json()["analyse"]["profil"]["ampel"] == "gruen"


def test_histamin_eigene_liste():
    s = _speicher()
    r = {"grund_portionen": 1, "zutaten": [{"id": "0001", "menge": 1, "name": "Tomaten", "lebensmittel": "tomate"}]}
    assert rezept_analysieren(r, s, Profil(histamin=True))["profil"]["ampel"] == "gelb"
    assert rezept_analysieren(r, s, Profil(histamin=True, histamin_liste={"tomate": 0}))["profil"]["ampel"] == "gruen"
    p = rezept_analysieren(r, s, Profil(histamin=True, histamin_liste={"tomate": 1}))["profil"]
    assert p["ampel"] == "gruen" and p["hinweise"][0]["zutaten"] == ["Tomaten"]


def test_allergie_und_ungepruefte_zutat_ist_gelb():
    s = _speicher()
    r = {"grund_portionen": 1, "zutaten": [{"id": "0001", "menge": 1, "name": "Zauberpulver", "lebensmittel": None}]}
    p = rezept_analysieren(r, s, Profil(allergien=["nuss"]))["profil"]
    assert p["ampel"] == "gelb" and p["ungeprueft"] == ["Zauberpulver"]


def test_ersatz_und_variante(client):
    client.put("/api/einstellungen", json={"profil": {"gluten": True, "allergien": ["ei"]}})
    v = client.post("/api/ersatz", json={"rezept_id": KOEFTE}).json()
    nach = {x["zutat"]: x for x in v["vorschlaege"]}
    assert nach["Paniermehl oder eingeweichtes Toastbrot"]["lebensmittel"] == "paniermehl_gf"
    assert "Ei" in nach
    auswahl = [nach["Paniermehl oder eingeweichtes Toastbrot"]]
    neu = client.post("/api/ersatz/anwenden", json={"rezept_id": KOEFTE, "auswahl": auswahl, "als_variante": True,
                                                    "titel": "İzmir Köfte (glutenfrei)"}).json()
    assert neu["id"] != KOEFTE and neu["variante_von"] == KOEFTE and neu["titel"].endswith("(glutenfrei)")
    assert neu["zutaten"][3]["name"] == "glutenfreies Paniermehl" and neu["zutaten"][3]["id"] == "0004"
    assert "Gluten" not in {t["grund"] for t in neu["analyse"]["profil"]["treffer"]}
    # Original unverändert
    assert client.get(f"/api/rezepte/{KOEFTE}").json()["zutaten"][3]["lebensmittel"] == "paniermehl"
    # Eiersatz wechselt die Einheit: 1 Ei → 1 EL Leinsamen
    ei = client.post("/api/ersatz/anwenden", json={"rezept_id": KOEFTE, "auswahl": [nach["Ei"]], "als_variante": True,
                                                   "titel": "ohne Ei"}).json()
    z = ei["zutaten"][4]
    assert (z["menge"], z["einheit"], z["lebensmittel"]) == (1, "EL", "leinsamen")


def test_einstellungen_essenszeit_pruefung(client):
    assert client.put("/api/einstellungen", json={"essenszeiten": {"Abendessen": "19:00"}}).status_code == 200
    assert client.put("/api/einstellungen", json={"essenszeiten": {"Abendessen": "abends"}}).status_code == 422


def test_ersatz_mit_ki(client):
    import app.main as main
    client.put("/api/einstellungen", json={"ki_anbieter": "openai", "ki_api_key": "sk", "profil": {"mag_nicht": ["Kreuzkümmel"]}})
    antwort = {"vorschlaege": [{"zutat_id": "0007", "ersatz": "Koriander gemahlen", "faktor": 1, "begruendung": "ähnlich warm"}]}
    main.app.state.ki_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(antwort)}}]}))
    v = client.post("/api/ersatz", json={"rezept_id": KOEFTE, "ki": True}).json()
    assert v["vorschlaege"][0]["ersatz"] == "Koriander gemahlen" and v["vorschlaege"][0]["quelle"] == "ki"
    assert not v["ohne_vorschlag"]


# ---------------------------------------------------------------- Gewürze

def _rub(client, titel="Köfte-Gewürz"):
    return client.post("/api/rezepte", json={
        "titel": titel, "grund_portionen": 1, "portionen_einheit": "Glas", "portionen_bestaetigt": True, "art": "mischung",
        "zutaten": [{"id": "0001", "menge": 2, "einheit": "TL", "name": "Kreuzkümmel"},
                    {"id": "0002", "menge": 2, "einheit": "TL", "name": "Paprikapulver edelsüß"},
                    {"id": "0003", "menge": 1, "einheit": "TL", "name": "Pfeffer"},
                    {"id": "0004", "menge": 1, "einheit": "TL", "name": "Sumach"}],
        "schritte": [{"id": "s1", "titel": "Mischen", "text": "{0001}, {0002}, {0003} und {0004} mischen."}]}).json()


def test_gewuerze_und_rub(client):
    rub = _rub(client)
    assert rub["art"] == "mischung" and rub["analyse"]["nutri_score"] is None
    client.put("/api/gewuerze/schrank", json={"schrank": ["kreuzkuemmel", "paprikapulver", "pfeffer"]})
    g = client.get("/api/gewuerze").json()
    m = g["mischungen"][0]
    assert m["fehlt"] == ["Sumach"] and not m["mischbar"]
    assert any(x["schluessel"] == "kreuzkuemmel" and x["im_schrank"] for x in g["gewuerze"])
    rg = client.get(f"/api/rezepte/{KOEFTE}/gewuerze").json()
    assert rg["empfehlung"]["gruppe"] == "rind"
    assert any(x["schluessel"] == "kreuzkuemmel" and x["im_rezept"] and x["im_schrank"] for x in rg["empfehlung"]["gewuerze"])
    e = rg["ersatz"][0]
    assert e["mischung_id"] == rub["id"] and set(e["ersetzt"]) == {"Kreuzkümmel", "Paprikapulver"}
    assert e["menge_tl"] == 2.5 and "Sumach" in e["zusaetzlich"]


def test_rub_verlinkt_und_selbst_mischen(client):
    rub = _rub(client)
    r = client.post("/api/rezepte", json={
        "titel": "Grillhähnchen", "grund_portionen": 2, "portionen_bestaetigt": True,
        "zutaten": [{"id": "0001", "menge": 400, "einheit": "g", "name": "Hähnchenbrust"},
                    {"id": "0002", "menge": 3, "einheit": "TL", "name": "Köfte-Gewürz", "rezept_id": rub["id"]}],
        "schritte": [{"id": "s1", "titel": "Würzen", "text": "{0001} mit {0002} einreiben."}]}).json()
    assert r["zutaten"][1]["lebensmittel"] is None and not r["zutaten"][1]["pruefen"]
    assert r["analyse"]["abdeckung"]["zuverlaessig"]
    sm = client.get(f"/api/rezepte/{r['id']}/gewuerze").json()["selbst_mischen"][0]
    assert sm["mischung"] == "Köfte-Gewürz"
    assert {g["name"]: g["menge_tl"] for g in sm["gewuerze"]}["Kreuzkümmel"] == 1
    # Profil prüft auch die Gewürze im Rub
    client.put("/api/einstellungen", json={"profil": {"mag_nicht": ["Sumach"]}})
    assert client.get(f"/api/rezepte/{r['id']}").json()["analyse"]["profil"]["mag_nicht"] == ["Sumach"]


# ---------------------------------------------------------------- Vorschläge

def test_vorschlaege_ohne_ki(client):
    client.put("/api/einstellungen", json={"profil": {"allergien": ["ei"]}})
    v = client.post("/api/vorschlaege", json={"vorraete": "Kartoffeln, Hackfleisch", "ki": False}).json()
    assert v["lokal"] == [] and not v["ki_moeglich"]  # Köfte enthält Ei → raus
    client.put("/api/einstellungen", json={"profil": {}})
    v = client.post("/api/vorschlaege", json={"vorraete": "Kartoffeln, Rinderhack", "minuten": 180}).json()
    k = v["lokal"][0]
    assert k["titel"] == "İzmir Köfte" and "noch nie gekocht" in k["gruende"] and len(k["vorrat_treffer"]) == 2
    assert client.post("/api/vorschlaege", json={"minuten": 30, "ki": False}).json()["lokal"] == []
    assert "İzmir Köfte" in client.get("/api/ha/vorschlag").json()["text"]


def test_vorschlaege_mit_ki_und_neues_rezept(client):
    import app.main as main
    from test_ki import GUT
    client.put("/api/einstellungen", json={"ki_anbieter": "openai", "ki_api_key": "sk"})
    antworten = iter([
        {"vorschlaege": [{"rezept_id": 999, "begruendung": "x"}], "passt_nichts": False, "kommentar": ""},
        {"vorschlaege": [{"rezept_id": 1, "begruendung": "Deftig für kalte Tage."}], "passt_nichts": False, "kommentar": "Guten Appetit"},
        GUT,
    ])
    main.app.state.ki_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(next(antworten))}}]}))
    v = client.post("/api/vorschlaege", json={"vorraete": ""}).json()
    assert v["ki"]["vorschlaege"][0]["titel"] == "İzmir Köfte" and v["ki"]["vorschlaege"][0]["begruendung"].startswith("Deftig")
    e = client.post("/api/vorschlaege/neu", json={"vorraete": "Eier"}).json()
    assert e["titel"] and e["zutaten"][0].get("lebensmittel") is not None and "KI-Vorschlag" in e["tags"]


# ---------------------------------------------------------------- Plan, Meal-Prep, Bilanz, Kochstart

def test_mealprep_und_bilanz(client):
    heute = date.today()
    tage = [(heute + timedelta(days=i)).isoformat() for i in range(3)]
    m = client.post("/api/mealprep", json={"rezept_id": KOEFTE, "portionen": 3, "tage": tage, "mahlzeit": "Mittagessen"}).json()
    assert len(m["eintraege"]) == 3 and "Meal-Prep" in m["eintraege"][0]["notiz"]
    assert client.get(f"/api/rezepte/{KOEFTE}").json()["zuletzt_gewaehlte_portionen"] == 3
    client.put("/api/einstellungen", json={"profil": {"ziel_kcal": 2000}})
    b = client.get(f"/api/plan/bilanz?von={tage[0]}&bis={tage[2]}").json()
    kcal = client.get(f"/api/rezepte/{KOEFTE}").json()["analyse"]["portion"]["kcal"]
    assert b["tage"][tage[0]]["kcal"] == round(kcal) and b["ziel"]["kcal"] == 2000


def test_plan_uhrzeit_und_essenszeiten(client):
    d = date.today().isoformat()
    e = client.post("/api/plan", json={"datum": d, "mahlzeit": "Abendessen", "rezept_id": KOEFTE, "uhrzeit": "19:15"}).json()
    assert e["uhrzeit"] == "19:15" and e["essenszeit"] == "19:15"
    client.put("/api/einstellungen", json={"essenszeiten": {"Frühstück": "07:00", "Mittagessen": "12:00", "Abendessen": "18:00"}})
    e2 = client.post("/api/plan", json={"datum": d, "mahlzeit": "Mittagessen", "rezept_id": KOEFTE}).json()
    assert e2["essenszeit"] == "12:00"
    assert "DTSTART:" + d.replace("-", "") + "T191500" in client.get("/api/plan.ics").text
    ks = client.get(f"/api/plan/kochstart?von={d}&bis={d}").json()
    assert {k["essen"][-5:] for k in ks} == {"19:15", "12:00"}
    assert client.post("/api/plan", json={"datum": d, "titel": "x", "uhrzeit": "25:00"}).status_code == 422


@pytest.fixture
def ha_client(tmp_path, monkeypatch):
    monkeypatch.setenv("KOCHBUCH_DATEN", str(tmp_path))
    monkeypatch.setenv("KOCHBUCH_TIMER_SCHLEIFE", "0")
    monkeypatch.delenv("SUPERVISOR_TOKEN", raising=False)
    importlib.reload(fake_ha)
    import app.main as main
    importlib.reload(main)
    main.app.state.ha_transport = httpx.ASGITransport(app=fake_ha.app)
    from fastapi.testclient import TestClient
    with TestClient(main.app) as c:
        c.put("/api/einstellungen", json={"ha_url": "http://ha.test", "ha_token": "test-token",
                                          "push_dienste": ["mobile_app_ralfs_iphone"], "kochstart_erinnerung": True,
                                          "kochstart_letzter_aufruf": True, "kochstart_vorlauf_min": 30})
        c.fake = fake_ha.app.state
        c.main = main
        yield c


def test_kochstart_zwei_stufen(ha_client):
    c = ha_client
    d = date.today()
    e = c.post("/api/plan", json={"datum": d.isoformat(), "mahlzeit": "Abendessen", "rezept_id": KOEFTE, "uhrzeit": "18:30"}).json()
    h = c.main.app.state.hintergrund
    k = h.kochstart_plan(d, d)[0]
    # Köfte: 4 Timer (68 min) + 7 Schritte × 5 min = 103 min → Start 16:47
    assert k["start"].strftime("%H:%M") == "16:47"
    vorher = k["erinnerung"] - timedelta(minutes=1)
    assert asyncio.run(h.kochstart_pruefen(vorher)) == []
    s1 = asyncio.run(h.kochstart_pruefen(k["erinnerung"] + timedelta(minutes=2)))
    assert [x["stufe"] for x in s1] == ["erinnerung"] and "In 30 Minuten" in s1[0]["text"]
    assert asyncio.run(h.kochstart_pruefen(k["erinnerung"] + timedelta(minutes=3))) == []  # nicht doppelt
    s2 = asyncio.run(h.kochstart_pruefen(k["letzter_aufruf"] + timedelta(minutes=1)))
    assert [x["stufe"] for x in s2] == ["letzter_aufruf"] and "Jetzt" in s2[0]["text"]
    push = [a for a in c.fake.aufrufe if a[0] == "notify"]
    assert len(push) == 2 and push[0][2]["title"] == "Bald kochen"
    assert ("kochbuch_kochstart" in [t for t, _ in c.fake.ereignisse])
    # Stufe 1 ausgeschaltet → nur letzter Aufruf
    c.put("/api/einstellungen", json={"kochstart_erinnerung": False})
    e2 = c.post("/api/plan", json={"datum": d.isoformat(), "mahlzeit": "Mittagessen", "rezept_id": KOEFTE, "uhrzeit": "12:30"}).json()
    k2 = next(x for x in h.kochstart_plan(d, d) if x["plan_id"] == e2["id"])
    assert asyncio.run(h.kochstart_pruefen(k2["erinnerung"] + timedelta(minutes=1))) == []
    assert e["id"] != e2["id"]


def test_tagesbilanz_sensor_und_ha_heute(ha_client):
    c = ha_client
    c.put("/api/einstellungen", json={"profil": {"ziel_kcal": 1800}})
    c.post("/api/plan", json={"datum": date.today().isoformat(), "mahlzeit": "Abendessen", "rezept_id": KOEFTE})
    asyncio.run(c.main.app.state.hintergrund.tagesbilanz_senden(erzwingen=True))
    s = c.fake.zustaende["sensor.kochbuch_tagesbilanz"]
    assert int(s["state"]) > 400 and s["attributes"]["ziel_kcal"] == 1800 and s["attributes"]["unit_of_measurement"] == "kcal"
    h = c.get("/api/ha/heute").json()
    assert h["gerichte"][0]["rezept"] == "İzmir Köfte" and "Kochstart" in h["text"]
    assert c.post("/api/ha/kochstart-test").status_code == 200


# ---------------------------------------------------------------- Umstellung auf 2.0 mit Sicherung

def test_umstellung_von_1_5(tmp_path, monkeypatch):
    # Datenbank wie in 1.5: ohne Lebensmittel, ohne meta
    con = sqlite3.connect(tmp_path / "kochbuch.db")
    from app.db import SCHEMA
    con.executescript(SCHEMA)
    zutaten = [{"id": "0001", "menge": 2, "name": "Zwiebeln"}, {"id": "0002", "menge": 1, "einheit": "EL", "name": "Wundergewürz"}]
    con.execute("INSERT INTO rezepte (titel, grund_portionen, portionen_bestaetigt, zutaten, schritte, erstellt, geaendert) VALUES (?,?,?,?,?,?,?)",
                ("Altes Rezept", 2, 1, json.dumps(zutaten), "[]", "2026-12-01", "2026-12-01"))
    con.commit()
    con.close()
    monkeypatch.setenv("KOCHBUCH_DATEN", str(tmp_path))
    monkeypatch.setenv("KOCHBUCH_TIMER_SCHLEIFE", "0")
    monkeypatch.delenv("SUPERVISOR_TOKEN", raising=False)
    import app.main as main
    importlib.reload(main)
    from fastapi.testclient import TestClient
    with TestClient(main.app) as c:
        m = c.get("/api/migration").json()
        assert m["bericht"]["rezepte"] == 1 and m["bericht"]["zu_pruefen"] == 1 and not m["gesehen"]
        assert m["bericht"]["rezepte_pruefen"][0]["titel"] == "Altes Rezept"
        sich = c.get("/api/sicherungen").json()
        assert len(sich) == 1 and sich[0]["name"].startswith("vor-2.0-")
        zipd = c.get(f"/api/sicherungen/{sich[0]['name']}")
        assert json.loads(zipfile.ZipFile(io.BytesIO(zipd.content)).read("sicherung.json"))["rezepte"][0]["titel"] == "Altes Rezept"
        r = c.get("/api/rezepte/1").json()
        assert r["zutaten"][0]["lebensmittel"] == "zwiebel" and r["zutaten"][1]["pruefen"]
        assert len(c.get("/api/rezepte").json()) == 1  # kein Testrezept dazu
        c.post("/api/migration/gesehen")
        assert c.get("/api/migration").json()["gesehen"]
    # zweiter Start: keine neue Sicherung
    importlib.reload(main)
    with TestClient(main.app) as c:
        assert len(c.get("/api/sicherungen").json()) == 1


def test_sicherung_mit_eigenen_lebensmitteln_und_rub(client, tmp_path):
    client.put("/api/lebensmittel", json={"name": "Omas Gewürzsalz", "merkmale": "G", "naehrwerte": {"salz": 80}})
    rub = _rub(client)
    client.post("/api/rezepte", json={"titel": "Mit Rub", "grund_portionen": 1, "portionen_bestaetigt": True,
                                      "zutaten": [{"id": "0001", "menge": 1, "einheit": "TL", "name": "Köfte-Gewürz", "rezept_id": rub["id"]}],
                                      "schritte": []})
    zipd = client.get("/api/sicherung").content
    import app.main as main
    importlib.reload(main)
    from fastapi.testclient import TestClient
    (tmp_path / "neu").mkdir()
    import os
    os.environ["KOCHBUCH_DATEN"] = str(tmp_path / "neu")
    os.environ["KOCHBUCH_TESTREZEPT"] = "0"
    try:
        with TestClient(main.app) as c:
            e = c.post("/api/sicherung", files={"datei": ("s.zip", zipd, "application/zip")}).json()
            assert e["lebensmittel"] == 1 and e["rezepte"] == 3
            rezepte = {r["titel"]: r for r in c.get("/api/rezepte").json()}
            assert rezepte["Mit Rub"]["zutaten"][0]["rezept_id"] == rezepte["Köfte-Gewürz"]["id"]
            assert any(x["name"] == "Omas Gewürzsalz" for x in c.get("/api/lebensmittel").json())
    finally:
        os.environ.pop("KOCHBUCH_TESTREZEPT", None)


# ---------------------------------------------------------------- Import aus anderen Apps

def _zip(dateien: dict) -> bytes:
    p = io.BytesIO()
    with zipfile.ZipFile(p, "w") as z:
        for n, d in dateien.items():
            z.writestr(n, d)
    return p.getvalue()


def _png():
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (20, 20), "orange").save(b, "PNG")
    return b.getvalue()


def _fremd(client, name, inhalt):
    r = client.post("/api/import/fremd", files={"datei": (name, inhalt, "application/octet-stream")})
    assert r.status_code == 200, r.text
    return r.json()


def test_import_paprika(client):
    rezept = {"name": "Pfannkuchen", "ingredients": "200 g Mehl\n2 Eier\n300 ml Milch", "servings": "4 Portionen",
              "directions": "Mehl, Eier und Milch verrühren. 10 Minuten ruhen lassen.\n\nIn der Pfanne ausbacken.",
              "categories": ["Frühstück"], "photo_data": base64.b64encode(_png()).decode(), "source_url": "https://example.org/p"}
    d = _fremd(client, "export.paprikarecipes", _zip({"Pfannkuchen.paprikarecipe": gzip.compress(json.dumps(rezept).encode())}))
    e = d["entwuerfe"][0]
    assert d["quelle"] == "Paprika" and e["grund_portionen"] == 4 and e["bild"].startswith("api/dateien/")
    assert [z["lebensmittel"] for z in e["zutaten"]] == ["mehl", "ei", "milch"]
    assert e["schritte"][0]["timer_sekunden"] == 600 and "{0001}" in e["schritte"][0]["text"]
    assert e["tags"] == ["Frühstück"]


def test_import_mealie_tandoor_nextcloud_plantoeat_copymethat(client):
    mealie = {"name": "Mealie-Suppe", "slug": "mealie-suppe", "recipeYield": "2 servings",
              "recipeIngredient": [{"quantity": 500, "unit": {"name": "ml"}, "food": {"name": "Brühe"}, "note": ""},
                                   {"quantity": 1, "unit": None, "food": {"name": "Karotte"}, "note": "gewürfelt"}],
              "recipeInstructions": [{"title": "Kochen", "text": "Alles 20 Minuten kochen."}], "tags": [{"name": "Suppe"}]}
    d = _fremd(client, "mealie.zip", _zip({"recipes/mealie-suppe/mealie-suppe.json": json.dumps(mealie),
                                          "recipes/mealie-suppe/images/original.png": _png()}))
    e = d["entwuerfe"][0]
    assert d["quelle"] == "Mealie" and e["grund_portionen"] == 2 and e["schritte"][0]["titel"] == "Kochen"
    assert e["zutaten"][1]["name"] == "Karotte, gewürfelt" and e["bild"] and e["tags"] == ["Suppe"]

    tandoor = {"name": "Tandoor-Curry", "servings": 3, "keywords": [{"name": "Curry"}], "steps": [
        {"name": "Anbraten", "instruction": "Zwiebel anbraten.", "ingredients": [
            {"food": {"name": "Zwiebel"}, "unit": None, "amount": 1, "note": "", "is_header": False}]},
        {"name": "", "instruction": "Mit Kokosmilch 15 Minuten köcheln.", "ingredients": [
            {"food": {"name": "Kokosmilch"}, "unit": {"name": "ml"}, "amount": 400, "note": ""}]}]}
    innen = _zip({"recipe.json": json.dumps(tandoor), "image.png": _png()})
    e = _fremd(client, "tandoor.zip", _zip({"1.zip": innen}))["entwuerfe"][0]
    assert e["quelle_app"] == "Tandoor" and e["grund_portionen"] == 3 and len(e["zutaten"]) == 2 and e["bild"]
    assert e["schritte"][1]["timer_sekunden"] == 900

    nextcloud = {"@type": "Recipe", "name": "NC-Salat", "recipeYield": 2, "recipeIngredient": ["1 Gurke", "2 EL Olivenöl"],
                 "recipeInstructions": ["Gurke schneiden.", "Mit Olivenöl mischen."], "keywords": "Salat,Sommer"}
    e = _fremd(client, "nc.zip", _zip({"NC-Salat/recipe.json": json.dumps(nextcloud), "NC-Salat/full.jpg": _png()}))["entwuerfe"][0]
    assert e["quelle_app"] == "Nextcloud Cookbook" and e["tags"] == ["Salat", "Sommer"] and e["bild"]

    csvtext = 'Title,Servings,Ingredients,Directions,Tags,Original URL\n"Plan-Reis",4,"250 g Reis\n500 ml Wasser","Reis waschen.\nReis 12 Minuten kochen.",Beilage,https://example.org/r\n'
    e = _fremd(client, "plantoeat.csv", csvtext.encode())["entwuerfe"][0]
    assert e["quelle_app"] == "Plan to Eat" and e["grund_portionen"] == 4 and e["zutaten"][0]["lebensmittel"] == "reis"
    assert e["quelle_url"] == "https://example.org/r"

    htmltext = """<html><body><div class="recipe"><div id="name">CMT-Toast</div><div id="recipeYield">Servings: 2</div>
      <a id="original_link" href="https://example.org/t">Link</a><img class="recipeImage" src="images/toast.png">
      <ul><li class="recipeIngredient">2 Scheiben Toastbrot</li><li class="recipeIngredient">20 g Butter</li></ul>
      <ol><li class="instruction">Toast mit Butter 3 Minuten rösten.</li></ol></div></body></html>"""
    d = _fremd(client, "cmt.zip", _zip({"recipes.html": htmltext, "images/toast.png": _png()}))
    e = d["entwuerfe"][0]
    assert d["quelle"] == "Copy Me That" and e["titel"] == "CMT-Toast" and e["grund_portionen"] == 2 and e["bild"]
    assert e["quelle_url"] == "https://example.org/t"


def test_import_mealie_sicherung_und_speichern(client):
    db = {"recipes": [{"id": "r1", "name": "Aus Mealie-Backup", "recipe_yield": "6", "description": "lecker"}],
          "recipes_ingredients": [{"recipe_id": "r1", "position": 0, "quantity": 2, "unit_id": "u1", "food_id": "f1", "note": ""}],
          "ingredient_units": [{"id": "u1", "name": "Esslöffel", "abbreviation": "EL"}],
          "ingredient_foods": [{"id": "f1", "name": "Zucker"}],
          "recipe_instructions": [{"recipe_id": "r1", "position": 0, "title": "", "text": "Zucker karamellisieren."}]}
    e = _fremd(client, "mealie-backup.zip", _zip({"database.json": json.dumps(db)}))["entwuerfe"][0]
    assert e["zutaten"][0] == {"id": "0001", "menge": 2, "einheit": "EL", "name": "Zucker", "lebensmittel": "zucker", "pruefen": False}
    kb = client.post("/api/kochbuecher", json={"name": "Aus Mealie"}).json()
    ohne = dict(e, titel="Ohne Portionen", grund_portionen=None)
    s = client.post("/api/import/fremd/speichern", json={"entwuerfe": [e, ohne], "kochbuch_id": kb["id"]}).json()
    assert s["angelegt"] == 1 and len(s["fehler"]) == 1
    r = client.get(f"/api/rezepte/{s['ids'][0]}").json()
    assert r["kochbuch_ids"] == [kb["id"]] and r["portionen_bestaetigt"]


def test_import_unbekannt(client):
    r = client.post("/api/import/fremd", files={"datei": ("x.txt", b"hallo", "text/plain")})
    assert r.status_code == 422
    r = client.post("/api/import/fremd", files={"datei": ("x.json", json.dumps({"foo": 1}).encode(), "application/json")})
    assert r.status_code == 422 and "keine Rezepte" in r.json()["detail"]


def test_ki_import_mischung(client):
    import app.main as main
    from test_ki import GUT, jpg
    client.put("/api/einstellungen", json={"ki_anbieter": "openai", "ki_api_key": "sk"})
    gesehen = []

    def handler(req):
        gesehen.append(json.loads(req.content)["messages"][0]["content"])
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(GUT)}}]})
    main.app.state.ki_transport = httpx.MockTransport(handler)
    e = client.post("/api/import/ki", files=[("dateien", ("rub.jpg", jpg(), "image/jpeg"))], data={"mischung": "true"}).json()
    assert e["art"] == "mischung" and "Gewürzmischung" in gesehen[0]


def test_ki_lebensmittel_schaetzen(client):
    import app.main as main
    client.put("/api/einstellungen", json={"ki_anbieter": "openai", "ki_api_key": "sk"})
    antwort = {"name": "Drachenfrucht", "abteilung": "obst_gemuese", "naehrwerte": {"kcal": 53, "eiweiss": 1.9, "kh": 11, "zucker": 10,
               "fett": 0.7, "ges_fett": 0, "ballaststoffe": 1, "salz": 0}, "allergene": [], "histamin": 1, "stueck_g": 5,
               "dichte": 0.6, "gewuerz": False, "obst_gemuese": True, "laktose": False, "hinweis": ""}
    main.app.state.ki_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(antwort)}}]}))
    v = client.post("/api/ki/lebensmittel", json={"name": "Drachenfrucht"}).json()
    assert v["naehrwerte"]["kcal"] == 53 and v["merkmale"] == "O" and v["histamin"] == 1
    # nichts gespeichert, bis der Nutzer es speichert
    assert not any(x["name"] == "Drachenfrucht" for x in client.get("/api/lebensmittel").json())


def test_ha_rezepte_suche(client):
    assert client.get("/api/ha/rezepte?q=köfte").json()[0]["titel"] == "İzmir Köfte"
    assert client.get("/api/ha/rezepte?q=nichtda").json() == []


def test_analyse_entwurf(client):
    a = client.post("/api/analyse", json={"grund_portionen": 2, "zutaten": [{"name": "Reis", "menge": 200, "einheit": "g"}]}).json()
    assert a["zutaten"][0]["lebensmittel"] == "reis" and a["analyse"]["portion"]["kcal"] == 350
