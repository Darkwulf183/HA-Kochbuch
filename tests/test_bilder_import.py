"""2.2.2: Rezeptfotos beim Import (4.1a) – Web-Bilder zuverlässig lokal speichern,
auch aus Exporten anderer Apps."""

import io
import json

import httpx
from PIL import Image

from app import fremdimport


def jpg() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (40, 30), "orange").save(b, "JPEG")
    return b.getvalue()


def test_cdn_bild_mit_octet_stream_und_referer(client):
    """Viele CDNs melden application/octet-stream und wollen Browser-Kennung + Referer."""
    import app.main as main

    gesehen = {}

    def handler(req):
        gesehen.update(ua=req.headers.get("user-agent", ""), referer=req.headers.get("referer"))
        if "Mozilla" not in gesehen["ua"] or gesehen["referer"] != "https://www.beispiel.de/rezept/1":
            return httpx.Response(403)
        return httpx.Response(200, content=jpg(), headers={"content-type": "application/octet-stream"})

    main.app.state.bild_transport = httpx.MockTransport(handler)
    r = client.get("/api/rezepte/1").json()
    r["bild"], r["quelle_url"] = "https://cdn.beispiel.de/bild", "https://www.beispiel.de/rezept/1"
    neu = client.put("/api/rezepte/1", json=r).json()
    assert neu["bild"].startswith("api/dateien/") and neu["bild_quelle"] == "https://cdn.beispiel.de/bild"


def test_html_statt_bild_bleibt_adresse(client):
    import app.main as main

    main.app.state.bild_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, text="<html>Zugriff verweigert</html>", headers={"content-type": "text/html"}))
    r = client.get("/api/rezepte/1").json()
    r["bild"] = "https://cdn.beispiel.de/bild.jpg"
    assert client.put("/api/rezepte/1", json=r).json()["bild"] == "https://cdn.beispiel.de/bild.jpg"


def test_web_bild_aus_schema():
    assert fremdimport.web_bild("https://x.de/a.jpg") == "https://x.de/a.jpg"
    assert fremdimport.web_bild([{"@type": "ImageObject", "url": "https://x.de/o.jpg"}]) == "https://x.de/o.jpg"
    assert fremdimport.web_bild("Xy3z") is None  # Mealie-Bild-ID
    assert fremdimport.web_bild(None) is None


def test_fremdimport_webbilder_werden_gespeichert(client):
    """Nextcloud-recipe.json und Plan-to-Eat-CSV verweisen auf Web-Bilder: in der
    Vorschau sichtbar, beim Speichern lokal abgelegt."""
    import app.main as main

    main.app.state.bild_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, content=jpg(), headers={"content-type": "image/jpeg"}))
    nextcloud = {"@type": "Recipe", "name": "Linsen", "recipeYield": 2, "image": "https://x.de/linsen.jpg",
                 "recipeIngredient": ["200 g Linsen"], "recipeInstructions": ["Kochen."]}
    e = client.post("/api/import/fremd", files={"datei": ("recipe.json", json.dumps(nextcloud).encode(), "application/json")}).json()["entwuerfe"][0]
    assert e["bild"] == "https://x.de/linsen.jpg"
    csvtext = "Title,Servings,Ingredients,Directions,Photo Url\nReis,4,200 g Reis,Kochen.,https://x.de/reis.jpg\n"
    p = client.post("/api/import/fremd", files={"datei": ("plan.csv", csvtext.encode(), "text/csv")}).json()["entwuerfe"][0]
    assert p["bild"] == "https://x.de/reis.jpg"
    s = client.post("/api/import/fremd/speichern", json={"entwuerfe": [e, p]}).json()
    assert s["angelegt"] == 2
    for rid in s["ids"]:
        r = client.get(f"/api/rezepte/{rid}").json()
        assert r["bild"].startswith("api/dateien/") and r["bild_quelle"].startswith("https://x.de/")
