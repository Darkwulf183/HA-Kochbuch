from pathlib import Path

import pytest

from app import importer
from app.importer import entwurf_aus_html, portionen_lesen, timer_erkennen, zutat_zerlegen

FIX = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("zeile, erwartet", [
    ("500 g Rinderhack (oder gemischt)", (500, "g", "Rinderhack (oder gemischt)")),
    ("2 Knoblauchzehen, gepresst", (2, None, "Knoblauchzehen, gepresst")),
    ("1,5 TL Salz", (1.5, "TL", "Salz")),
    ("½ TL Pfeffer", (0.5, "TL", "Pfeffer")),
    ("1½ teaspoons salt", (1.5, "TL", "salt")),
    ("1 1/2 Esslöffel Essig", (1.5, "EL", "Essig")),
    ("3 tablespoons Paniermehl", (3, "EL", "Paniermehl")),
    ("2 cups of flour", (2, "Tasse", "flour")),
    ("400 ml heißes Wasser", (400, "ml", "heißes Wasser")),
    ("1 Prise Zucker", (1, "Prise", "Zucker")),
    ("2-3 Tomaten", (2, None, "Tomaten")),
    ("1 Lorbeerblatt", (1, None, "Lorbeerblatt")),
    ("Petersilie", (None, None, "Petersilie")),
    ("1 Liter Milch", (1, "l", "Milch")),
])
def test_zutat_zerlegen(zeile, erwartet):
    assert zutat_zerlegen(zeile) == erwartet


def test_lange_zutatnamen_nicht_als_einheit():
    # „l“ darf nicht aus „Lauch“ eine Einheit machen, „g“ nicht aus „Gurke“
    assert zutat_zerlegen("1 Lauchstange") == (1, None, "Lauchstange")
    assert zutat_zerlegen("1 Gurke") == (1, None, "Gurke")
    assert zutat_zerlegen("2 Eier") == (2, None, "Eier")


@pytest.mark.parametrize("text, erwartet", [
    ("4 Portionen", (4, "Personen")),
    ("4 servings", (4, "Personen")),
    ("12 Stück", (12, "Stück")),
    ("1 Blech", (1, "Blech")),
    ("", (None, "Personen")),
    ("eine Familie", (None, "Personen")),
])
def test_portionen_lesen(text, erwartet):
    assert portionen_lesen(text) == erwartet


def test_timer_erkennen():
    assert timer_erkennen("15 Minuten ruhen lassen") == 900
    assert timer_erkennen("30-40 Minuten köcheln") == 2400
    assert timer_erkennen("1 Stunde backen") == 3600
    assert timer_erkennen("gut verrühren") is None


def test_entwurf_aus_html():
    e = entwurf_aus_html((FIX / "rezeptseite.html").read_text(encoding="utf-8"), "https://www.example.org/linsen")
    assert e["titel"] == "Omas Linsensuppe"
    assert e["grund_portionen"] == 4 and e["portionen_bestaetigt"] is False
    assert e["quelle_domain"] == "example.org"
    z = {x["name"]: x for x in e["zutaten"]}
    assert z["Tellerlinsen"] == {"id": "0001", "menge": 250, "einheit": "g", "name": "Tellerlinsen"}
    assert z["Gemüsebrühe"]["menge"] == 1.5 and z["Gemüsebrühe"]["einheit"] == "l"
    texte = [s["text"] for s in e["schritte"]]
    assert texte[0] == "Die {0002} im {0003} glasig dünsten."
    assert "{0001}" in texte[1] and "{0004}" in texte[1]
    assert e["schritte"][1]["timer_sekunden"] == 2400
    assert e["schritte"][2]["timer_sekunden"] == 300
    # jede Zutat höchstens einmal als Platzhalter
    alle = " ".join(texte)
    for zid in (x["id"] for x in e["zutaten"]):
        assert alle.count("{" + zid + "}") <= 1


def test_entwurf_ohne_portionen():
    e = entwurf_aus_html((FIX / "ohne_portionen.html").read_text(encoding="utf-8"), "https://example.com/p")
    assert e["grund_portionen"] is None
    assert e["zutaten"][0]["einheit"] == "Tasse"


def test_keine_rezeptseite():
    with pytest.raises(importer.ImportFehler):
        entwurf_aus_html("<html><body>nichts</body></html>", "https://example.com/")


def test_import_endpunkt_ohne_netz(client, monkeypatch):
    async def fake(url):
        return entwurf_aus_html((FIX / "rezeptseite.html").read_text(encoding="utf-8"), url)
    monkeypatch.setattr(importer, "entwurf_aus_url", fake)
    e = client.post("/api/import/link", json={"url": "https://example.org/linsen"}).json()
    assert e["titel"] == "Omas Linsensuppe"
    # ohne Bestätigung nicht speicherbar, mit Bestätigung schon
    assert client.post("/api/rezepte", json=e).status_code == 422
    e["portionen_bestaetigt"] = True
    assert client.post("/api/rezepte", json=e).status_code == 201


def test_import_ungueltiger_link(client):
    a = client.post("/api/import/link", json={"url": "ftp://example.org/x"})
    assert a.status_code == 422
