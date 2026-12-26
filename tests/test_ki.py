"""Stufe 3: KI-Import – gemeinsame Schnittstelle, Prüfung, Wiederholung, Ersatz-Dienst.

Die echten Dienste werden simuliert (kein API-Key im Test). Geprüft wird,
dass jede Anfrage im Format des jeweiligen Anbieters gebaut ist und die
Antworten richtig gelesen werden.
"""

import asyncio
import io
import json
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image

from app import ki
from app.einstellungen import Einstellungen

GUT = {
    "titel": "Omas Apfelkuchen", "beschreibung": "Saftiger Rührkuchen mit Äpfeln",
    "grund_portionen": 12, "portionen_einheit": "Stück", "portionen_hinweis": "„ergibt 12 Stück“",
    "zutaten": [
        {"id": "1", "menge": 250, "einheit": "g", "name": "Mehl"},
        {"id": "2", "menge": 3, "einheit": "", "name": "Eier"},
        {"id": "3", "menge": 0.5, "einheit": "Päckchen", "name": "Backpulver"},
        {"id": "4", "menge": 2, "einheit": "tbsp", "name": "Zucker"},
    ],
    "schritte": [
        {"id": "a", "titel": "Teig", "text": "{1} mit {2}, {3} und {4} verrühren.", "timer_sekunden": None},
        {"id": "b", "titel": "Backen", "text": "45 Minuten backen.", "timer_sekunden": 2700},
    ],
    "notizen": "Rezept von Oma Erna",
    "unsicher": [{"stelle": "Zutat 0001 Menge", "hinweis": "250 oder 350 g?"}],
}


def jpg() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(b, "JPEG")
    return b.getvalue()


def test_pruefen_normalisiert():
    e, fehler = ki.pruefen(GUT)
    assert fehler == []
    assert [z["id"] for z in e["zutaten"]] == ["0001", "0002", "0003", "0004"]
    assert e["schritte"][0]["text"] == "{0001} mit {0002}, {0003} und {0004} verrühren."
    assert e["zutaten"][2] == {"id": "0003", "menge": 0.5, "einheit": None, "name": "Päckchen Backpulver"}
    assert e["zutaten"][3]["einheit"] == "EL"
    assert e["schritte"][1] == {"id": "s2", "titel": "Backen", "text": "45 Minuten backen.", "timer_sekunden": 2700}
    assert e["grund_portionen"] == 12 and e["portionen_einheit"] == "Stück" and e["portionen_bestaetigt"] is False
    assert e["unsicher"][0]["hinweis"] == "250 oder 350 g?"


def test_pruefen_findet_fehler():
    schlecht = dict(GUT, titel="", schritte=[{"id": "s1", "titel": "X", "text": "{0009} rühren", "timer_sekunden": None}])
    _, fehler = ki.pruefen(schlecht)
    assert any("Titel" in f for f in fehler) and any("{0009}" in f for f in fehler)


def test_json_lesen_mit_codeblock():
    assert ki.json_lesen('Hier:\n```json\n{"a": 1}\n```') == {"a": 1}


def _einst(**kw):
    return Einstellungen(**kw)


def test_openai_format_und_wiederholung():
    anfragen = []
    antworten = [json.dumps(dict(GUT, titel="")), json.dumps(GUT)]

    def handler(req: httpx.Request):
        body = json.loads(req.content)
        anfragen.append((req, body))
        return httpx.Response(200, json={"choices": [{"message": {"content": antworten[len(anfragen) - 1]}}]})

    e = _einst(ki_anbieter="openai", ki_api_key="sk-test")
    pdf = b"%PDF-1.4 test"
    entwurf = asyncio.run(ki.auslesen(e, [ki.Datei(jpg(), "image/jpeg"), ki.Datei(pdf, "application/pdf")],
                                      transport=httpx.MockTransport(handler)))
    assert entwurf["titel"] == "Omas Apfelkuchen" and entwurf["ki_versuche"] == 2
    req, body = anfragen[0]
    assert str(req.url) == "https://api.openai.com/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-test"
    assert body["model"] == "gpt-6-sol"
    assert body["response_format"]["json_schema"]["strict"] is True
    teile = body["messages"][1]["content"]
    assert teile[0]["type"] == "image_url" and teile[0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert teile[1]["type"] == "file" and teile[1]["file"]["file_data"].startswith("data:application/pdf;base64,")
    # zweite Anfrage enthält die Fehlerbeschreibung
    assert "Titel fehlt" in anfragen[1][1]["messages"][-1]["content"]


def test_gemini_format():
    gesehen = {}

    def handler(req):
        gesehen["url"] = str(req.url)
        gesehen["key"] = req.headers["x-goog-api-key"]
        gesehen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(GUT)}]}}]})

    e = _einst(ki_anbieter="gemini", ki_api_key="g-key")
    entwurf = asyncio.run(ki.auslesen(e, [ki.Datei(jpg(), "image/jpeg")], transport=httpx.MockTransport(handler)))
    assert gesehen["url"].endswith("/v1beta/models/gemini-3.8-flash:generateContent")
    assert gesehen["key"] == "g-key"
    assert gesehen["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert gesehen["body"]["contents"][0]["parts"][0]["inline_data"]["mime_type"] == "image/jpeg"
    assert entwurf["ki_dienst"] == "Google Gemini · gemini-3.8-flash"


def test_ollama_pdf_wird_zu_bildern():
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument.new()
    pdf.new_page(200, 300)
    puffer = io.BytesIO()
    pdf.save(puffer)
    gesehen = {}

    def handler(req):
        gesehen["url"] = str(req.url)
        gesehen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"message": {"content": json.dumps(GUT)}, "done": True})

    e = _einst(ki_anbieter="ollama", ki_basis_url="http://nas:11434")
    asyncio.run(ki.auslesen(e, [ki.Datei(puffer.getvalue(), "application/pdf")], transport=httpx.MockTransport(handler)))
    assert gesehen["url"] == "http://nas:11434/api/chat"
    assert len(gesehen["body"]["messages"][1]["images"]) == 1
    assert gesehen["body"]["format"]["type"] == "object"


def _ollama_frage(handler, prompt="Rezept"):
    return asyncio.run(ki.json_anfrage(_einst(ki_anbieter="ollama"), ki.ANWEISUNG, prompt, ki.SCHEMA,
                                       transport=httpx.MockTransport(handler)))


def test_ollama_bekommt_genug_platz():
    """Ohne num_ctx nimmt Ollama oft 4096 Token, dann bricht die Antwort ab (2.4.1)."""
    platz = []

    def handler(req):
        platz.append(json.loads(req.content)["options"]["num_ctx"])
        return httpx.Response(200, json={"message": {"content": json.dumps(GUT)}, "done": True, "done_reason": "stop"})

    _ollama_frage(handler)
    _ollama_frage(handler, "x" * 30_000)
    _ollama_frage(handler, "x" * 500_000)
    assert 8192 < platz[0] < platz[1] < platz[2] == ki.OLLAMA_KONTEXT_MAX
    assert platz[1] >= 10_000 + ki.OLLAMA_ANTWORT_TOKEN
    mit_bild = [{"role": "user", "content": "", "images": ["a", "b"]}]
    assert ki.ollama_kontext(mit_bild) == 2 * ki.OLLAMA_TOKEN_JE_BILD + ki.OLLAMA_ANTWORT_TOKEN


def test_ollama_abgeschnittene_antwort_verstaendlich():
    anfragen = []

    def handler(req):
        anfragen.append(1)
        return httpx.Response(200, json={"message": {"content": json.dumps(GUT, indent=2)[:300]}, "done": True, "done_reason": "length"})

    with pytest.raises(ki.KIFehler, match="kein Ende gefunden") as f:
        _ollama_frage(handler)
    assert "JSON" not in str(f.value) and len(anfragen) == 2


def test_ollama_zu_wenig_speicher_faellt_zurueck():
    optionen = []

    def handler(req, grund="stop"):
        optionen.append(json.loads(req.content)["options"])
        if "num_ctx" in optionen[-1]:
            return httpx.Response(500, json={"error": "model requires more system memory (9 GiB) than is available"})
        return httpx.Response(200, json={"message": {"content": json.dumps(GUT)}, "done": True, "done_reason": grund})

    assert _ollama_frage(handler)["titel"] == GUT["titel"]
    assert len(optionen) == 2
    with pytest.raises(ki.KIFehler, match="Arbeitsspeicher"):
        _ollama_frage(lambda r: handler(r, "length"))


def _strom(*teile, ende=True):
    zeilen = [json.dumps({"message": t}) for t in teile] + ([json.dumps({"done": True, "done_reason": "stop"})] if ende else [])
    return httpx.Response(200, content="\n".join(zeilen).encode())


def test_ollama_antwort_als_datenstrom():
    """Als Datenstrom gilt das Zeitlimit nur für Stille, nicht für die ganze Antwort (2.4.2)."""
    from app import fortschritt

    text = json.dumps(GUT, ensure_ascii=False)
    gesehen = {}

    def handler(req):
        gesehen.update(json.loads(req.content))
        return _strom({"thinking": "hm"}, *({"content": text[i:i + 7]} for i in range(0, len(text), 7)))

    async def lauf():
        fortschritt.beginnen("strom-test")
        return await ki.json_anfrage(_einst(ki_anbieter="ollama"), "s", "p", ki.SCHEMA, transport=httpx.MockTransport(handler))

    assert asyncio.run(lauf())["titel"] == GUT["titel"] and gesehen["stream"] is True
    assert [s["text"] for s in fortschritt.lesen("strom-test")["schritte"]][1:] == ["KI denkt nach", "KI schreibt die Antwort"]


@pytest.mark.parametrize("fehler, meldung", [
    (httpx.ConnectError("All connection attempts failed"), "Läuft Ollama"),
    (httpx.ConnectTimeout(""), "Läuft Ollama"),
    (httpx.ReadTimeout(""), "20 Minuten"),
    (httpx.ReadError(""), "mittendrin abgebrochen"),
])
def test_ollama_fehler_werden_unterschieden(fehler, meldung):
    def handler(req):
        raise fehler

    with pytest.raises(ki.KIFehler, match=meldung):
        _ollama_frage(handler)


def test_ollama_strom_mit_fehlern():
    for antwort, meldung in [
        (_strom({"content": '{"titel":'}, ende=False), "mittendrin beendet"),
        (httpx.Response(200, json={"error": "runner crashed"}), "runner crashed"),
        (httpx.Response(200, content=b"<html>"), "unlesbar"),
    ]:
        with pytest.raises(ki.KIFehler, match=meldung):
            _ollama_frage(lambda req: antwort)


def test_wiederholung_erkennen():
    zutat = '{"id": "%04d", "menge": 1, "einheit": "g", "name": "%s"}, '
    namen = "Mehl Milch Ei Salz Zucker Butter Hefe Öl Quark Zimt".split()
    assert ki.wiederholt_sich("{" + " " * 500)
    assert ki.wiederholt_sich("[" + "".join(zutat % (i, "Salz") for i in range(5, 40)))
    assert not ki.wiederholt_sich("[" + "".join(zutat % (i, "Salz") for i in range(5)))
    assert not ki.wiederholt_sich("".join(zutat % (i, n) for i, n in enumerate(namen * 2)))
    for ind in (None, 2, 4):
        text = json.dumps(GUT, indent=ind, ensure_ascii=False)
        assert not any(ki.wiederholt_sich(text[:n]) for n in range(len(text)))


@pytest.mark.parametrize("feld", ["content", "thinking"])
def test_ollama_schleife_neuer_versuch_mit_zufall(feld):
    """Bei Ralf schrieb das Modell beim Foto-Import weiter, bis der Platz voll war (2.4.3)."""
    optionen = []

    def handler(req):
        optionen.append(json.loads(req.content)["options"])
        if len(optionen) == 1:
            return _strom(*({feld: '{"name": "Salz", "nr": %d}, ' % i} for i in range(10, 99)))
        return _strom({"content": json.dumps(GUT)})

    assert _ollama_frage(handler)["titel"] == GUT["titel"]
    assert [o["temperature"] for o in optionen] == [0, 0.7] and optionen[0]["num_ctx"] == optionen[1]["num_ctx"]


def test_ollama_bricht_schleife_selbst_ab():
    """Echte Meldung von Ollama 0.40 (2.4.4)."""
    antworten = [httpx.Response(200, content=b'{"message": {"content": "{"}}\n'
                                             b'{"error": "prediction aborted, token repeat limit reached"}'),
                 _strom({"content": json.dumps(GUT)})]
    assert _ollama_frage(lambda req: antworten.pop(0))["titel"] == GUT["titel"]
    assert not antworten


def test_ollama_denkendes_modell_verstaendlich():
    """„qwen3-vl“ ohne „-instruct“ füllt den Platz mit Nachdenken, ein neuer Versuch bringt nichts (2.4.4)."""
    anfragen = []

    def handler(req):
        anfragen.append(1)
        return httpx.Response(200, json={"message": {"thinking": "Okay, let's see"}, "done": True, "done_reason": "length"})

    with pytest.raises(ki.KIFehler, match="qwen3-vl:4b denkt erst lange nach.*qwen3-vl:8b-instruct"):
        asyncio.run(ki.json_anfrage(_einst(ki_anbieter="ollama", ki_modell="qwen3-vl:4b"), "s", "p", ki.SCHEMA,
                                    transport=httpx.MockTransport(handler)))
    assert len(anfragen) == 1


def test_ollama_schreibt_nie_endlos():
    """Bei Ralf schrieb das 2b-Modell fast eine halbe Stunde leicht abgewandelte Sätze (2.4.6)."""
    gesehen = {}

    def handler(req):
        gesehen.update(json.loads(req.content))
        return _strom({"content": json.dumps(GUT)})

    _ollama_frage(handler)
    assert gesehen["options"]["num_predict"] == ki.OLLAMA_ANTWORT_TOKEN and gesehen["shift"] is False
    p = gesehen["format"]["properties"]
    assert p["unsicher"]["maxItems"] == 15 and p["zutaten"]["maxItems"] == 50
    assert p["schritte"]["items"]["properties"]["text"]["maxLength"] == 1000
    assert "maxItems" not in json.dumps(ki.SCHEMA)  # andere Dienste bekommen das Schema unverändert


def test_ollama_2b_empfiehlt_4b():
    with pytest.raises(ki.KIFehler, match="qwen3-vl:4b-instruct eintragen"):
        asyncio.run(ki.json_anfrage(_einst(ki_anbieter="ollama", ki_modell="qwen3-vl:2b-instruct"), "s", "p", ki.SCHEMA,
                                    transport=httpx.MockTransport(lambda r: httpx.Response(
                                        200, json={"message": {"content": "{"}, "done": True, "done_reason": "length"}))))


def test_ki_ausgabe_mitlesen(client):
    """Rohtext nur, wenn der Schalter an ist; Schrittwechsel stehen dazwischen."""
    from app import fortschritt

    async def lauf():
        fortschritt.beginnen("mitlesen-1")
        antworten = [_strom(*[{"content": "Salz "}] * 200), _strom({"content": json.dumps(GUT)})]
        await ki.json_anfrage(_einst(ki_anbieter="ollama"), "s", "p", ki.SCHEMA,
                              transport=httpx.MockTransport(lambda r: antworten.pop(0)))

    asyncio.run(lauf())
    adresse = "/api/import/fortschritt/mitlesen-1"
    assert "ausgabe" not in client.get(adresse).json()
    client.put("/api/einstellungen", json={"ki_mitlesen": True})
    text = client.get(adresse).json()["ausgabe"]
    assert text.startswith("Salz Salz") and "--- KI hat sich verrannt" in text and text.endswith(json.dumps(GUT))


def test_ollama_altes_standardmodell_geht_weiter():
    """Leeres Modellfeld und nur das bis 2.4.3 vorgegebene „qwen3-vl“ geladen."""
    modelle = []

    def handler(req):
        modelle.append(json.loads(req.content)["model"])
        if modelle[-1] != "qwen3-vl":
            return httpx.Response(404, json={"error": f"model '{modelle[-1]}' not found"})
        return _strom({"content": json.dumps(GUT)})

    assert _ollama_frage(handler)["titel"] == GUT["titel"]
    assert modelle == ["qwen3-vl:8b-instruct", "qwen3-vl"]


def test_ersatzdienst_bei_fehler():
    def handler(req):
        if "openai" in str(req.url):
            return httpx.Response(401, json={"error": "bad key"})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(GUT)}]}}]})

    e = _einst(ki_anbieter="openai", ki_api_key="falsch", ki_ersatz_anbieter="gemini", ki_ersatz_api_key="g")
    entwurf = asyncio.run(ki.auslesen(e, [ki.Datei(jpg(), "image/jpeg")], transport=httpx.MockTransport(handler)))
    assert entwurf["ki_dienst"].startswith("Google Gemini")


def test_kein_dienst_eingerichtet():
    with pytest.raises(ki.KIFehler, match="Kein KI-Dienst"):
        asyncio.run(ki.auslesen(_einst(), [ki.Datei(jpg(), "image/jpeg")]))
    with pytest.raises(ki.KIFehler, match="API-Key"):
        asyncio.run(ki.auslesen(_einst(ki_anbieter="claude"), [ki.Datei(jpg(), "image/jpeg")]))


def test_claude_anfrage(monkeypatch):
    import anthropic

    gesehen = {}

    class FakeBeta:
        async def create(self, **kw):
            gesehen.update(kw)
            return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(GUT))])

    class FakeClient:
        def __init__(self, **kw):
            gesehen["client"] = kw
            self.beta = SimpleNamespace(messages=FakeBeta())

    monkeypatch.setattr(anthropic, "AsyncAnthropic", FakeClient)
    e = _einst(ki_anbieter="claude", ki_api_key="sk-ant-test")
    entwurf = asyncio.run(ki.auslesen(e, [ki.Datei(b"%PDF-1.4", "application/pdf"), ki.Datei(jpg(), "image/jpeg")]))
    assert gesehen["client"]["api_key"] == "sk-ant-test"
    assert gesehen["model"] == "claude-opus-5-5"
    assert gesehen["output_config"]["format"]["type"] == "json_schema"
    inhalt = gesehen["messages"][0]["content"]
    assert inhalt[0]["type"] == "document" and inhalt[1]["type"] == "image" and inhalt[2]["type"] == "text"
    assert entwurf["ki_dienst"] == "Claude (Anthropic) · claude-opus-5-5"


def test_claude_ablehnung(monkeypatch):
    import anthropic

    class FakeClient:
        def __init__(self, **kw):
            async def create(**kw):
                return SimpleNamespace(stop_reason="refusal", content=[])
            self.beta = SimpleNamespace(messages=SimpleNamespace(create=create))

    monkeypatch.setattr(anthropic, "AsyncAnthropic", FakeClient)
    with pytest.raises(ki.KIFehler, match="abgelehnt"):
        asyncio.run(ki.auslesen(_einst(ki_anbieter="claude", ki_api_key="x"), [ki.Datei(jpg(), "image/jpeg")]))


def test_import_endpunkt(client):
    import app.main as main

    def handler(req):
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(GUT)}}]})

    main.app.state.ki_transport = httpx.MockTransport(handler)
    client.put("/api/einstellungen", json={"ki_anbieter": "openai", "ki_api_key": "sk"})
    r = client.post("/api/import/ki", files=[("dateien", ("oma.jpg", jpg(), "image/jpeg"))], data={"wunsch": ""})
    assert r.status_code == 200, r.text
    e = r.json()
    assert len(e["originale"]) == 1 and e["bild"] == f"api/dateien/{e['originale'][0]}"
    assert client.get("/" + e["bild"]).headers["content-type"] == "image/jpeg"
    # speichern mit Bestätigung
    e["portionen_bestaetigt"] = True
    gespeichert = client.post("/api/rezepte", json=e).json()
    assert gespeichert["originale"] == e["originale"]
    # falscher Dateityp
    r = client.post("/api/import/ki", files=[("dateien", ("x.txt", b"hallo", "text/plain"))])
    assert r.status_code == 422 and "nicht unterstützt" in r.json()["detail"]


def test_datei_upload_und_pfadschutz(client):
    r = client.post("/api/dateien", files={"datei": ("foto.png", jpg(), "image/png")}).json()
    assert r["url"].startswith("api/dateien/") and r["typ"] == "image/jpeg"
    assert client.get("/api/dateien/..%2Fkochbuch.db").status_code == 404


def test_webbild_wird_lokal_gespeichert(client):
    """Bild aus dem Netz: beim Speichern herunterladen, Herkunft für die Quellenangabe merken."""
    import app.main as main

    def handler(req):
        if req.url.path == "/koefte.jpg":
            return httpx.Response(200, content=jpg(), headers={"content-type": "image/jpeg"})
        return httpx.Response(404)

    main.app.state.bild_transport = httpx.MockTransport(handler)
    r = client.get("/api/rezepte/1").json()
    r["bild"] = "https://beispiel.de/koefte.jpg"
    neu = client.put("/api/rezepte/1", json=r).json()
    assert neu["bild"].startswith("api/dateien/") and neu["bild"].endswith(".jpg")
    assert neu["bild_quelle"] == "https://beispiel.de/koefte.jpg"
    assert client.get("/" + neu["bild"]).headers["content-type"] == "image/jpeg"

    # Nicht erreichbar oder kein Bild: Adresse bleibt einfach stehen
    neu["bild"], neu["bild_quelle"] = "https://beispiel.de/fehlt.jpg", None
    kaputt = client.put("/api/rezepte/1", json=neu).json()
    assert kaputt["bild"] == "https://beispiel.de/fehlt.jpg" and kaputt["bild_quelle"] is None


def test_menge_null_wird_leer():
    """Kleine Modelle schreiben für „etwas Öl“ die Menge 0 – angezeigt würde sonst „0 l Öl“."""
    e, _ = ki.pruefen({"titel": "Pfanne", "zutaten": [{"id": "0001", "menge": 0.0, "einheit": "l", "name": "Öl"}],
                       "schritte": [{"id": "s1", "titel": "Braten", "text": "{0001} erhitzen."}]})
    assert e["zutaten"][0]["menge"] is None and e["zutaten"][0]["einheit"] is None
    # „Prise Salz“ ohne Zahl bleibt eine Prise
    e, _ = ki.pruefen({"titel": "Pfanne", "zutaten": [{"id": "0001", "menge": None, "einheit": "Prise", "name": "Salz"}],
                       "schritte": [{"id": "s1", "titel": "Würzen", "text": "{0001} dazu."}]})
    assert e["zutaten"][0]["menge"] is None and e["zutaten"][0]["einheit"] == "Prise"
