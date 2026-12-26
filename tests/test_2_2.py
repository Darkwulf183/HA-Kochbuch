"""Version 2.2: Fortschrittsanzeige, Texterkennung ohne KI, lokale KI (Ollama)."""
import asyncio
import io
import json
from pathlib import Path

import httpx
import pytest
from PIL import Image, ImageDraw, ImageFont

from test_ki import GUT, jpg

REZEPT_TEXT = """Pfannkuchen

Zutaten für 2 Personen:
200 g Mehl
2 Eier
300 ml Milch
1 Prise Salz

Zubereitung:
1. Mehl, Eier, Milch und Salz glatt verrühren. 10 Minuten ruhen lassen.
2. In einer heißen Pfanne nacheinander dünne Pfannkuchen ausbacken."""


def rezept_bild() -> bytes:
    schrift = None
    for pfad in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(pfad).exists():
            schrift = ImageFont.truetype(pfad, 34)
            break
    if schrift is None:
        pytest.skip("keine TrueType-Schrift für das Testbild")
    im = Image.new("RGB", (1500, 900), "white")
    ImageDraw.Draw(im).multiline_text((40, 40), REZEPT_TEXT, font=schrift, fill="black", spacing=12)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=92)
    return b.getvalue()


# ---------------------------------------------------------------- Texterkennung

def test_text_wird_zum_entwurf():
    from app import texterkennung

    e = texterkennung.entwurf_aus_text(REZEPT_TEXT)
    assert e["titel"] == "Pfannkuchen"
    assert e["grund_portionen"] == 2
    assert [(z["menge"], z["einheit"]) for z in e["zutaten"][:3]] == [(200, "g"), (2, None), (300, "ml")]
    assert len(e["schritte"]) == 2 and e["schritte"][0]["timer_sekunden"] == 600
    assert "{0001}" in e["schritte"][0]["text"]
    assert any("Texterkennung" in h for h in e["import_hinweise"])


def test_text_ohne_struktur_landet_in_notizen():
    from app import texterkennung

    e = texterkennung.entwurf_aus_text("Omas Kuchen\nden Teig gut rühren und backen bis er fertig ist")
    assert e["notizen"].startswith("Erkannter Text:") and "Teig" in e["notizen"]
    assert e["schritte"] and e["zutaten"] == []


def test_kein_text():
    from app import texterkennung

    with pytest.raises(texterkennung.TexterkennungFehler, match="Handschrift"):
        texterkennung.entwurf_aus_text("  \n ")


def test_texterkennung_echt(client):
    from app import texterkennung

    if not texterkennung.verfuegbar():
        pytest.skip("Tesseract ist hier nicht installiert")
    assert client.get("/api/info").json()["texterkennung"] is True
    r = client.post("/api/import/texterkennung", files=[("dateien", ("seite.jpg", rezept_bild(), "image/jpeg"))],
                    data={"vorgang": "ocr-test-123"})
    assert r.status_code == 200, r.text
    e = r.json()
    assert "Pfannkuchen" in e["titel"]
    namen = " ".join(z["name"] for z in e["zutaten"])
    assert "Mehl" in namen and "Milch" in namen
    assert e["originale"] and e["bild"]
    f = client.get("/api/import/fortschritt/ocr-test-123").json()
    texte = [s["text"] for s in f["schritte"]]
    assert f["fertig"] and any("Texterkennung" in t for t in texte) and texte[-1] == "Vorschau wird gebaut"


def test_fotos_ohne_tesseract(client, monkeypatch):
    from app import texterkennung

    monkeypatch.setattr(texterkennung, "programm", lambda: None)
    r = client.post("/api/import/texterkennung", files=[("dateien", ("x.jpg", jpg(), "image/jpeg"))])
    assert r.status_code == 422 and "Tesseract" in r.json()["detail"]
    assert client.get("/api/info").json()["texterkennung"] is False


def test_pdf_mit_text_geht_ohne_tesseract(client, monkeypatch):
    from app import texterkennung

    monkeypatch.setattr(texterkennung, "programm", lambda: None)
    monkeypatch.setattr(texterkennung, "pdf_text", lambda daten, max_seiten=10: [REZEPT_TEXT])
    puffer = io.BytesIO()
    Image.new("RGB", (200, 200), "white").save(puffer, "PDF")
    r = client.post("/api/import/texterkennung", files=[("dateien", ("r.pdf", puffer.getvalue(), "application/pdf"))])
    assert r.status_code == 200, r.text
    assert r.json()["titel"] == "Pfannkuchen" and len(r.json()["zutaten"]) == 4


# ---------------------------------------------------------------- Fortschritt

def test_fortschritt_beim_ki_import(client):
    import app.main as main

    gesehen = {}

    def handler(req):
        # während die KI „rechnet“, fragt das Frontend den Stand ab
        from app import fortschritt
        gesehen.update(json.loads(json.dumps(fortschritt.lesen("abc-123456"))))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(GUT)}}]})

    main.app.state.ki_transport = httpx.MockTransport(handler)
    client.put("/api/einstellungen", json={"ki_anbieter": "openai", "ki_api_key": "sk"})
    r = client.post("/api/import/ki", files=[("dateien", ("oma.jpg", jpg(), "image/jpeg"))],
                    data={"vorgang": "abc-123456"})
    assert r.status_code == 200, r.text
    assert gesehen["bekannt"] and not gesehen["fertig"]
    assert gesehen["schritte"][-1]["text"].startswith("KI liest das Rezept (OpenAI"), gesehen
    ende = client.get("/api/import/fortschritt/abc-123456").json()
    assert ende["fertig"] and [s["text"] for s in ende["schritte"]][0] == "Fotos werden vorbereitet"
    assert ende["schritte"][-1]["text"] == "Vorschau wird gebaut"
    # ohne Vorgang und mit unsinniger ID: nichts gemerkt, kein Fehler
    assert client.get("/api/import/fortschritt/gibtsnicht").json()["bekannt"] is False
    r = client.post("/api/import/ki", files=[("dateien", ("oma.jpg", jpg(), "image/jpeg"))], data={"vorgang": "../x"})
    assert r.status_code == 200


def test_fortschritt_meldet_nachbessern():
    from app import fortschritt, ki
    from app.einstellungen import Einstellungen

    antworten = iter([{"titel": ""}, GUT])

    def handler(req):
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(next(antworten))}}]})

    async def ablauf():
        fortschritt.beginnen("nachbessern-1")
        await ki.auslesen(Einstellungen(ki_anbieter="openai", ki_api_key="sk"), [ki.Datei(jpg(), "image/jpeg")],
                          transport=httpx.MockTransport(handler))
        return fortschritt.lesen("nachbessern-1")

    texte = [s["text"] for s in asyncio.run(ablauf())["schritte"]]
    assert any("Versuch 2 von 3" in t for t in texte)


# ---------------------------------------------------------------- Lokale KI

class FakeOllama:
    def __init__(self, vorhanden=(), unbekannt=()):
        self.vorhanden = set(vorhanden)
        self.unbekannt = set(unbekannt)
        self.gezogen = []

    def __call__(self, req):
        if req.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40"})
        if req.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": n} for n in self.vorhanden]})
        if req.url.path == "/api/pull":
            modell = json.loads(req.content)["model"]
            self.gezogen.append(modell)
            if modell in self.unbekannt:
                return httpx.Response(200, content=b'{"status":"pulling manifest"}\n{"error":"pull model manifest: file does not exist (not found)"}\n')
            zeilen = [{"status": "pulling manifest"},
                      {"status": "pulling abc", "digest": "sha256:a", "total": 3000, "completed": 1000},
                      {"status": "pulling abc", "digest": "sha256:a", "total": 3000, "completed": 3000},
                      {"status": "verifying sha256 digest"}, {"status": "success"}]
            self.vorhanden.add(modell)
            return httpx.Response(200, content="\n".join(json.dumps(z) for z in zeilen).encode())
        return httpx.Response(404)


def _lokale_ki(tmp_path, fake, start=None):
    from app.einstellungen import Einstellungen
    from app.lokale_ki import LokaleKI

    speicher = {"e": start or Einstellungen()}

    def speichern(neu):
        speicher["e"] = Einstellungen(**{**speicher["e"].model_dump(), **neu})
        return speicher["e"]

    return LokaleKI(tmp_path, lambda: speicher["e"], speichern, transport=httpx.MockTransport(fake)), speicher


def test_lokale_ki_vom_setup(tmp_path):
    fake = FakeOllama(unbekannt={"qwen3-vl:4b-instruct"})
    (tmp_path / "lokale-ki.json").write_text('{"modell": "qwen3-vl:4b-instruct", "ram_gb": 16}', encoding="utf-8")
    lk, speicher = _lokale_ki(tmp_path, fake)

    async def ablauf():
        lk.beim_start()
        await lk.task
        return lk.status()

    s = asyncio.run(ablauf())
    assert s["status"] == "fertig" and s["modell"] == "qwen3-vl:4b", s
    assert fake.gezogen == ["qwen3-vl:4b-instruct", "qwen3-vl:4b"]  # Rückfall ohne „-instruct“
    assert speicher["e"].ki_anbieter == "ollama" and speicher["e"].ki_modell == "qwen3-vl:4b"
    datei = json.loads((tmp_path / "lokale-ki.json").read_text())
    assert datei["fertig"] is True
    assert (tmp_path / "lokale-ki-geladen.txt").read_text().split() == ["qwen3-vl:4b"]  # für den Deinstaller
    # nächster Start: nichts mehr laden
    lk2, _ = _lokale_ki(tmp_path, fake)
    lk2.beim_start()
    assert lk2.task is None and lk2.status()["status"] == "fertig"


def test_lokale_ki_als_ersatz(tmp_path):
    from app.einstellungen import Einstellungen

    fake = FakeOllama(vorhanden={"qwen3-vl:8b-instruct"})
    lk, speicher = _lokale_ki(tmp_path, fake, Einstellungen(ki_anbieter="claude", ki_api_key="x"))

    async def ablauf():
        lk.starten("qwen3-vl:8b-instruct")
        await lk.task

    asyncio.run(ablauf())
    assert fake.gezogen == []  # schon vorhanden
    assert not (tmp_path / "lokale-ki-geladen.txt").exists()  # nicht von uns geladen
    assert speicher["e"].ki_anbieter == "claude"
    assert speicher["e"].ki_ersatz_anbieter == "ollama" and speicher["e"].ki_ersatz_modell == "qwen3-vl:8b-instruct"


def test_lokale_ki_fehler(tmp_path, monkeypatch):
    from app import lokale_ki

    monkeypatch.setattr(lokale_ki, "WARTEN_AUF_OLLAMA", 0)
    lk, _ = _lokale_ki(tmp_path, lambda req: httpx.Response(503))

    async def ablauf():
        lk.starten("qwen3-vl:2b")
        await lk.task

    asyncio.run(ablauf())
    assert lk.status()["status"] == "fehler" and "Ollama antwortet nicht" in lk.status()["text"]


def test_lokale_ki_endpunkte(client):
    assert client.get("/api/lokale-ki").json()["status"] == "aus"
    r = client.post("/api/lokale-ki/laden", json={"modell": "qwen3-vl", "url": "ftp://x"})
    assert r.status_code == 422


X509 = 'pull model manifest: Get "https://registry.ollama.ai/v2/x": tls: failed to verify certificate: x509: certificate signed by unknown authority'
DNS = 'max retries exceeded: Get "https://abc.r2.cloudflarestorage.com/data?X-Amz-Signature=geheim": lookup abc.r2.cloudflarestorage.com: no such host'


class WackligesOllama(FakeOllama):
    """Die ersten Downloads scheitern mit den angegebenen Meldungen."""

    def __init__(self, fehler):
        super().__init__()
        self.fehler = list(fehler)

    def __call__(self, req):
        if req.url.path == "/api/pull" and self.fehler:
            self.gezogen.append(json.loads(req.content)["model"])
            return httpx.Response(200, content=json.dumps({"error": self.fehler.pop(0)}).encode())
        return super().__call__(req)


def test_lokale_ki_netzfehler_neuer_versuch(tmp_path, monkeypatch):
    from app import lokale_ki

    monkeypatch.setattr(lokale_ki, "PAUSEN", (0, 0))
    (tmp_path / "lokale-ki.json").write_text('{"modell": "qwen3-vl:2b-instruct"}', encoding="utf-8")
    fake = WackligesOllama([X509, DNS])
    lk, _ = _lokale_ki(tmp_path, fake)

    async def ablauf():
        lk.beim_start()
        await lk.task

    asyncio.run(ablauf())
    assert lk.status()["status"] == "fertig" and not lk.status()["detail"]
    assert fake.gezogen == ["qwen3-vl:2b-instruct"] * 3


def test_lokale_ki_netzfehler_bleibt(tmp_path, monkeypatch):
    from app import lokale_ki

    monkeypatch.setattr(lokale_ki, "PAUSEN", (0,))
    fake = WackligesOllama([DNS] * 5)
    lk, _ = _lokale_ki(tmp_path, fake)

    async def ablauf():
        lk.starten("qwen3-vl:2b")
        await lk.task

    asyncio.run(ablauf())
    s = lk.status()
    assert s["status"] == "fehler" and "nicht gefunden" in s["text"] and len(fake.gezogen) == 2
    assert "no such host" in s["detail"] and "geheim" not in s["detail"]
    assert s["naechster_start"] is False  # von Hand gestartet, kein Auftrag vom Setup


def test_lokale_ki_knopf_nimmt_setup_modell(tmp_path):
    """Knopf während der Pause: sofort neu, mit dem Modell vom Setup; danach ist der Auftrag erledigt."""
    (tmp_path / "lokale-ki.json").write_text('{"modell": "qwen3-vl:2b-instruct"}', encoding="utf-8")
    fake = WackligesOllama([X509])
    lk, _ = _lokale_ki(tmp_path, fake)
    assert lk.standard_modell("http://localhost:11434/") == "qwen3-vl:2b-instruct"
    assert lk.standard_modell("http://nas:11434") == "qwen3-vl:8b-instruct"

    async def ablauf():
        lk.beim_start()
        while lk.status()["status"] != "pausiert":
            await asyncio.sleep(0.01)
        assert "Zertifikat" in lk.status()["text"] and lk.status()["naechster_start"] is True
        lk.starten(lk.standard_modell("http://localhost:11434"))
        await lk.task

    asyncio.run(ablauf())
    assert lk.status()["status"] == "fertig" and lk.status()["naechster_start"] is False


# ---------------------------------------------------------------- „Ollama testen“ (2.4)

REZEPT = {"titel": "Pfannkuchen", "grund_portionen": 2, "zutaten": [{"id": "0001", "menge": 200, "einheit": "g", "name": "Mehl"}],
          "schritte": [{"id": "s1", "titel": "Rühren", "text": "{0001} verrühren.", "timer_sekunden": None}]}


class ChatOllama(FakeOllama):
    def __init__(self, vorhanden=(), vram=0, status=200):
        super().__init__(vorhanden)
        self.vram, self.status, self.gefragt = vram, status, []

    def __call__(self, req):
        if req.url.path == "/api/chat":
            d = json.loads(req.content)
            self.gefragt.append(d["model"])
            assert d["messages"][1]["images"]
            if self.status != 200:
                return httpx.Response(self.status, text="model requires more system memory")
            return httpx.Response(200, json={"message": {"content": json.dumps(REZEPT)}, "done": True})
        if req.url.path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": n, "size": 100, "size_vram": self.vram} for n in self.gefragt]})
        return super().__call__(req)


def _ollama_test(client, fake, **body):
    client.app.state.lokale_ki.transport = httpx.MockTransport(fake)
    return client.post("/api/lokale-ki/test", json=body)


def test_ollama_testen_auch_neben_anderem_dienst(client):
    client.put("/api/einstellungen", json={"ki_anbieter": "claude", "ki_api_key": "x"})
    fake = ChatOllama({"qwen3-vl:4b"}, vram=100)
    r = _ollama_test(client, fake, modell="qwen3-vl:4b", vorgang="ollama-test-1")
    assert r.status_code == 200, r.text
    m = r.json()["meldung"]
    assert "Pfannkuchen" in m and "auf der Grafikkarte" in m and "noch nicht als KI-Dienst" in m
    assert fake.gefragt == ["qwen3-vl:4b"]
    f = client.get("/api/import/fortschritt/ollama-test-1").json()
    assert f["fertig"] and "Verbindung zu Ollama" in f["schritte"][0]["text"]
    client.put("/api/einstellungen", json={"ki_ersatz_anbieter": "ollama"})
    m = _ollama_test(client, ChatOllama({"qwen3-vl:4b"}), modell="qwen3-vl:4b").json()["meldung"]
    assert "auf dem Prozessor" in m and "noch nicht" not in m


def test_ollama_testen_fehler(client):
    def aus(req):
        raise httpx.ConnectError("refused")

    r = _ollama_test(client, aus)
    assert r.status_code == 422 and "Ollama antwortet nicht" in r.json()["detail"]
    r = _ollama_test(client, ChatOllama({"llama3:8b"}), modell="qwen3-vl:4b")
    assert "qwen3-vl:4b fehlt" in r.json()["detail"] and "llama3:8b" in r.json()["detail"]
    assert "noch kein Modell" in _ollama_test(client, ChatOllama()).json()["detail"]
    r = _ollama_test(client, ChatOllama({"qwen3-vl:latest"}, status=500))
    assert "Beispielbild" in r.json()["detail"] and "system memory" in r.json()["detail"]
    assert _ollama_test(client, ChatOllama(), url="ftp://x").status_code == 422


def test_ollama_testen_waehrend_download(tmp_path):
    """„Wird gerade heruntergeladen“ nur für das Modell, das wirklich geladen wird."""
    from app import ki

    lk, _ = _lokale_ki(tmp_path, WackligesOllama([X509]))

    async def meldung(modell, url="http://localhost:11434"):
        try:
            return await lk.testen(modell, url)
        except ki.KIFehler as e:
            return str(e)

    async def ablauf():
        lk.starten("qwen3-vl:2b-instruct", "http://localhost:11434/")
        while lk.status()["status"] != "pausiert":
            await asyncio.sleep(0.01)
        assert "gerade noch heruntergeladen" in await meldung("qwen3-vl:2b-instruct")
        assert "gerade noch heruntergeladen" in await meldung("qwen3-vl:2b")
        assert "llava:7b fehlt" in await meldung("llava:7b")
        assert "qwen3-vl:2b fehlt" in await meldung("qwen3-vl:2b", "http://nas:11434")
        await lk.stoppen()

    asyncio.run(ablauf())


def test_hinweis_modell_zu_gross(client, monkeypatch):
    """Nur ein Hinweis vor dem Laden, und nur, wenn Ollama auf diesem PC läuft (2.4.7)."""
    from app import lokale_ki

    def hinweis(modell, url=""):
        r = client.post("/api/lokale-ki/hinweis", json={"modell": modell, "url": url})
        assert r.status_code == 200
        return r.json()["hinweis"]

    assert lokale_ki.arbeitsspeicher_gb() > 0
    monkeypatch.setattr(lokale_ki, "arbeitsspeicher_gb", lambda: 8)
    assert hinweis("qwen3-vl:2b-instruct") == ""
    assert "12 GB" in hinweis("qwen3-vl:4b-instruct") and "2b-instruct" in hinweis("qwen3-vl:4b-instruct")
    assert "16 GB" in hinweis("qwen3-vl:8b-instruct")
    assert "38 GB" in hinweis("qwen3-vl:30b")
    assert hinweis("eigenes-modell") == ""  # Größe unbekannt
    assert hinweis("qwen3-vl:8b-instruct", "http://192.168.178.20:11434") == ""  # anderer Rechner
    # passende Grafikkarte laut Setup
    client.app.state.lokale_ki.datei.write_text('{"modell": "qwen3-vl:4b-instruct", "vram_gb": 6}', encoding="utf-8")
    assert hinweis("qwen3-vl:4b-instruct") == ""
    monkeypatch.setattr(lokale_ki, "arbeitsspeicher_gb", lambda: 0)  # nicht ermittelbar
    assert hinweis("qwen3-vl:8b-instruct") == ""


def test_ersatz_modell_laden_laesst_hauptdienst(tmp_path):
    """Beide Dienste Ollama mit verschiedenen Modellen: Laden ändert nur den passenden Eintrag."""
    from app.einstellungen import Einstellungen

    lk, speicher = _lokale_ki(tmp_path, FakeOllama(), Einstellungen(
        ki_anbieter="ollama", ki_modell="qwen3-vl:4b-instruct",
        ki_ersatz_anbieter="ollama", ki_ersatz_modell="qwen3-vl:2b-instruct"))
    assert "Ersatz" in lk._eintragen("qwen3-vl:2b", "http://localhost:11434", "qwen3-vl:2b-instruct")
    assert speicher["e"].ki_modell == "qwen3-vl:4b-instruct" and speicher["e"].ki_ersatz_modell == "qwen3-vl:2b"


def test_ersatz_ohne_modellnamen_laesst_hauptdienst(tmp_path):
    """Leeres Modell heißt Standardmodell – auch beim Zuordnen nach dem Laden."""
    from app.einstellungen import Einstellungen

    lk, speicher = _lokale_ki(tmp_path, FakeOllama(), Einstellungen(
        ki_anbieter="ollama", ki_modell="qwen3-vl:4b-instruct", ki_ersatz_anbieter="ollama", ki_ersatz_modell=""))
    assert "Ersatz" in lk._eintragen("qwen3-vl:8b-instruct", "http://localhost:11434")
    assert speicher["e"].ki_modell == "qwen3-vl:4b-instruct"


def test_arbeitsspeicher_windows_zaehlt_eingebauten(monkeypatch):
    """Eingebaute Grafik zweigt Speicher ab: Ein PC mit 8 GB soll trotzdem als 8 GB zählen."""
    from types import SimpleNamespace

    from app import lokale_ki

    def eingebaut(zeiger):
        zeiger._obj.value = 8 * 1024 ** 2  # KB
        return 1

    monkeypatch.setattr(lokale_ki.sys, "platform", "win32")
    monkeypatch.setattr(lokale_ki.ctypes, "windll", SimpleNamespace(
        kernel32=SimpleNamespace(GetPhysicallyInstalledSystemMemory=eingebaut)), raising=False)
    assert lokale_ki.arbeitsspeicher_gb() == 8


def test_zweites_modell_waehrend_download_wird_gemeldet(tmp_path):
    """Haupt- und Ersatz-Modell kurz nacheinander: Das zweite darf nicht stillschweigend ausfallen."""
    from app import ki

    lk, _ = _lokale_ki(tmp_path, FakeOllama())

    async def ablauf():
        lk.starten("qwen3-vl:4b-instruct")
        with pytest.raises(ki.KIFehler, match="4b-instruct"):
            lk.starten("qwen3-vl:2b-instruct")
        lk.starten("qwen3-vl:4b-instruct", "http://localhost:11434/")  # dasselbe noch einmal: nur der Stand
        await lk.stoppen()

    asyncio.run(ablauf())
