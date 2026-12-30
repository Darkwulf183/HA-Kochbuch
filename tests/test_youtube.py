"""2.1: YouTube-Import – ohne KI nur aus der Beschreibung, mit KI auch aus dem Transkript.

YouTube und der KI-Dienst werden simuliert (kein Netz im Test)."""

import asyncio
import json

import httpx
import pytest

from app import youtube
from app.einstellungen import Einstellungen

BESCHREIBUNG = """Heute machen wir die beste Linsensuppe 🍲 – schnell und einfach!

Zutaten für 4 Personen:
- 250 g rote Linsen
- 1 Zwiebel
• 2 Knoblauchzehen
- 1 EL Tomatenmark
- 1 l Gemüsebrühe
- ½ TL Kreuzkümmel
Salz: 1 TL

Zubereitung:
1. Zwiebel und Knoblauchzehen würfeln und in etwas Öl anschwitzen.
2. Tomatenmark und Kreuzkümmel kurz mitrösten, Linsen und Gemüsebrühe dazugeben.
3. 20 Minuten köcheln lassen, dann pürieren und mit Salz abschmecken.

▶ Mein Equipment: https://example.org/shop
00:00 Intro
01:12 Zubereitung
#linsensuppe #rezept"""

NUR_INTRO = "Heute koche ich für euch! Abonniert den Kanal 😊\nhttps://instagram.com/x"


def seite(titel="Linsensuppe in 30 Minuten | Schnell & einfach 🍲", beschreibung=BESCHREIBUNG, kanal="Kochkanal"):
    pr = {"playabilityStatus": {"status": "OK"},
          "videoDetails": {"videoId": "44GSyPL-FvY", "title": titel, "author": kanal,
                           "shortDescription": beschreibung, "lengthSeconds": "600",
                           "thumbnail": {"thumbnails": [{"url": "https://i.ytimg.com/vi/x/hq.jpg"}]}},
          "captions": {"playerCaptionsTracklistRenderer": {"captionTracks": [{"languageCode": "de", "kind": "asr"}]}}}
    return f"<html><script>var ytInitialPlayerResponse = {json.dumps(pr)};var meta = {{}};</script></html>"


def yt_transport(html, gesehen=None):
    def handler(req: httpx.Request):
        if gesehen is not None:
            gesehen.append(req)
        assert req.url.host == "www.youtube.com"
        return httpx.Response(200, text=html)
    return httpx.MockTransport(handler)


@pytest.mark.parametrize("url,vid", [
    ("https://www.youtube.com/watch?v=44GSyPL-FvY", "44GSyPL-FvY"),
    ("https://youtube.com/watch?feature=share&v=44GSyPL-FvY&t=10", "44GSyPL-FvY"),
    ("https://youtu.be/44GSyPL-FvY?si=abc", "44GSyPL-FvY"),
    ("https://m.youtube.com/shorts/44GSyPL-FvY", "44GSyPL-FvY"),
    ("https://www.youtube.com/live/44GSyPL-FvY", "44GSyPL-FvY"),
    ("https://www.chefkoch.de/rezepte/123", None),
    ("https://www.youtube.com/@kochkanal", None),
    ("https://notyoutube.com/watch?v=44GSyPL-FvY", None),
])
def test_video_id(url, vid):
    assert youtube.video_id(url) == vid


def test_beschreibung_auswerten():
    t = youtube.beschreibung_auswerten(BESCHREIBUNG)
    assert t["zutaten"] == ["250 g rote Linsen", "1 Zwiebel", "2 Knoblauchzehen", "1 EL Tomatenmark",
                            "1 l Gemüsebrühe", "½ TL Kreuzkümmel", "Salz: 1 TL"]
    assert len(t["schritte"]) == 3 and t["schritte"][2].startswith("20 Minuten köcheln")
    assert t["portionen"][0] == 4


def test_beschreibung_ohne_ueberschrift_und_gruppen():
    text = "Mega lecker!\n\n500g Mehl\n2 Eier\n250 ml Milch\nPrise Salz\n\nViel Spaß beim Nachmachen"
    assert youtube.beschreibung_auswerten(text)["zutaten"] == ["500g Mehl", "2 Eier", "250 ml Milch"]
    gruppen = "Zutaten\nFür den Teig:\n200 g Mehl\n1 Ei\n\nFür die Füllung:\n300 g Quark\n\nAbonniert!"
    assert youtube.beschreibung_auswerten(gruppen)["zutaten"] == ["200 g Mehl", "1 Ei", "300 g Quark"]
    assert youtube.beschreibung_auswerten(NUR_INTRO)["zutaten"] == []


def test_ohne_ki_aus_der_beschreibung():
    gesehen = []
    e = asyncio.run(youtube.entwurf_aus_video("https://youtu.be/44GSyPL-FvY", Einstellungen(ki_anbieter=""),
                                              web_transport=yt_transport(seite(), gesehen)))
    assert gesehen[0].url.params["v"] == "44GSyPL-FvY"
    assert e["titel"] == "Linsensuppe in 30 Minuten"
    assert e["grund_portionen"] == 4 and e["portionen_bestaetigt"] is False
    assert e["zutaten"][0] == {"id": "0001", "menge": 250, "einheit": "g", "name": "rote Linsen"}
    assert e["zutaten"][5]["menge"] == 0.5 and e["zutaten"][5]["einheit"] == "TL"
    assert e["zutaten"][6] == {"id": "0007", "menge": 1, "einheit": "TL", "name": "Salz"}
    assert "{0002}" in e["schritte"][0]["text"]  # Platzhalter gesetzt
    assert e["schritte"][2]["timer_sekunden"] == 1200
    # Vorschaubild nur als Vorschlag – übernommen wird es erst mit Haken in der Vorschau
    assert e["bild"] is None and e["bild_vorschlag"] == "https://i.ytimg.com/vi/x/hq.jpg"
    assert e["bild_vorschlag_quelle"] == "https://www.youtube.com/watch?v=44GSyPL-FvY"
    assert e["quelle_url"] == "https://www.youtube.com/watch?v=44GSyPL-FvY"
    assert "Kochkanal" in e["notizen"] and "YouTube" in e["tags"]
    assert e["import_hinweise"][0].startswith("Ohne KI übernommen")


def test_ohne_ki_kein_rezept():
    with pytest.raises(youtube.KeinRezept) as f:
        asyncio.run(youtube.entwurf_aus_video("https://youtu.be/44GSyPL-FvY", Einstellungen(ki_anbieter=""),
                                              web_transport=yt_transport(seite(beschreibung=NUR_INTRO))))
    assert "keine Zutatenliste" in str(f.value) and "KI-Dienst" in str(f.value)


def test_nur_zutaten_ohne_anleitung():
    e = youtube.entwurf_ohne_ki({"id": "44GSyPL-FvY", "titel": "Pfannkuchen", "kanal": "",
                                 "beschreibung": "Zutaten:\n200 g Mehl\n2 Eier\n300 ml Milch"})
    assert len(e["zutaten"]) == 3 and e["schritte"][0]["titel"] == "Zubereitung"
    assert any("nur die Zutatenliste" in h for h in e["import_hinweise"])


KI_ANTWORT = {
    "titel": "Rote Linsensuppe", "beschreibung": "Cremige Suppe aus roten Linsen.",
    "grund_portionen": 4, "portionen_einheit": "Personen", "portionen_hinweis": "„Zutaten für 4 Personen“",
    "zutaten": [{"id": "0001", "menge": 250, "einheit": "g", "name": "rote Linsen"},
                {"id": "0002", "menge": 2, "einheit": "EL", "name": "Olivenöl"}],
    "schritte": [{"id": "s1", "titel": "Anschwitzen", "text": "{0002} erhitzen.", "timer_sekunden": None},
                 {"id": "s2", "titel": "Köcheln", "text": "{0001} 20 Minuten köcheln.", "timer_sekunden": 1200}],
    "notizen": "", "unsicher": [{"stelle": "Zutat 0002 Menge", "hinweis": "nur im Video gesagt"}],
}


def ki_transport(antworten, anfragen):
    def handler(req):
        anfragen.append(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(antworten[len(anfragen) - 1])}}]})
    return httpx.MockTransport(handler)


def test_mit_ki_und_transkript():
    anfragen = []

    async def transkript(vid):
        return {"text": "hallo leute heute machen wir linsensuppe zwei esslöffel olivenöl", "sprache": "de",
                "automatisch": True}, ""

    e = asyncio.run(youtube.entwurf_aus_video(
        "https://www.youtube.com/watch?v=44GSyPL-FvY", Einstellungen(ki_anbieter="openai", ki_api_key="sk"),
        web_transport=yt_transport(seite()), ki_transport=ki_transport([KI_ANTWORT], anfragen),
        transkript_holen=transkript))
    prompt = anfragen[0]["messages"][-1]["content"]
    text = prompt if isinstance(prompt, str) else json.dumps(prompt, ensure_ascii=False)
    assert "zwei esslöffel olivenöl" in text and "250 g rote Linsen" in text
    assert "YouTube-Kochvideo" in anfragen[0]["messages"][0]["content"]
    assert e["titel"] == "Rote Linsensuppe" and len(e["schritte"]) == 2
    assert e["unsicher"][0]["hinweis"] == "nur im Video gesagt"
    assert e["bild"] is None and e["quelle_domain"] == "youtube.com" and e["ki_dienst"]
    assert any("Gesprochenem" in h for h in e["import_hinweise"])


def test_mit_ki_ohne_transkript_und_kein_rezept():
    async def kein(vid):
        return None, "Das Video hat keine Untertitel."

    e = asyncio.run(youtube.entwurf_aus_video(
        "https://youtu.be/44GSyPL-FvY", Einstellungen(ki_anbieter="openai", ki_api_key="sk"),
        web_transport=yt_transport(seite()), ki_transport=ki_transport([KI_ANTWORT], []), transkript_holen=kein))
    assert any("Kein Transkript" in h and "keine Untertitel" in h for h in e["import_hinweise"])

    leer = dict(KI_ANTWORT, titel="", zutaten=[], schritte=[])
    with pytest.raises(youtube.KeinRezept):
        asyncio.run(youtube.entwurf_aus_video(
            "https://youtu.be/44GSyPL-FvY", Einstellungen(ki_anbieter="openai", ki_api_key="sk"),
            web_transport=yt_transport(seite(beschreibung=NUR_INTRO)), ki_transport=ki_transport([leer], []),
            transkript_holen=kein))


def test_ki_fehler_faellt_auf_beschreibung_zurueck():
    def kaputt(req):
        return httpx.Response(500, text="Serverfehler")

    async def kein(vid):
        return None, ""

    e = asyncio.run(youtube.entwurf_aus_video(
        "https://youtu.be/44GSyPL-FvY", Einstellungen(ki_anbieter="openai", ki_api_key="sk"),
        web_transport=yt_transport(seite()), ki_transport=httpx.MockTransport(kaputt), transkript_holen=kein))
    assert len(e["zutaten"]) == 7 and "KI konnte das Video nicht auslesen" in e["import_hinweise"][0]


def test_ki_abwaehlbar():
    """Mit eingerichteter KI kann man trotzdem nur die Beschreibung nehmen (ki=False)."""
    e = asyncio.run(youtube.entwurf_aus_video(
        "https://youtu.be/44GSyPL-FvY", Einstellungen(ki_anbieter="openai", ki_api_key="sk"), ki_nutzen=False,
        web_transport=yt_transport(seite())))
    assert "ki_dienst" not in e and len(e["zutaten"]) == 7


def test_untertitel_formate():
    json3 = json.dumps({"events": [{"segs": [{"utf8": "Hallo "}, {"utf8": "Leute"}]}, {"segs": [{"utf8": "\n"}]},
                                   {"segs": [{"utf8": "[Musik] 200 Gramm Mehl"}]}]})
    assert youtube._untertitel_text(json3, "json3") == "Hallo Leute 200 Gramm Mehl"
    vtt = "WEBVTT\nKind: captions\n\n00:00.000 --> 00:01.000\nzwei <c>Eier</c>\n\n00:01.000 --> 00:02.000\nzwei Eier\nund Milch\n"
    assert youtube._untertitel_text(vtt, "vtt") == "zwei Eier und Milch"


def test_spur_waehlen():
    info = {"subtitles": {}, "automatic_captions": {"de": [{"ext": "json3"}], "en-orig": [{"ext": "vtt"}],
                                                     "en": [{"ext": "vtt"}]}}
    assert youtube._spur_waehlen(info)[0] == "en" and youtube._spur_waehlen(info)[2] is True
    info["subtitles"] = {"de": [{"ext": "vtt"}], "live_chat": [{"ext": "json"}]}
    # englisches Video mit deutscher Übersetzung: das Original zählt, übersetzen soll die KI
    assert youtube._spur_waehlen(info)[::2] == ("en", True)
    info["subtitles"]["en-GB"] = [{"ext": "vtt"}]
    assert youtube._spur_waehlen(info)[::2] == ("en-GB", False)
    # Originalsprache unbekannt: eigene Untertitel des Kanals, Deutsch zuerst
    assert youtube._spur_waehlen({"subtitles": info["subtitles"]})[::2] == ("de", False)
    assert youtube._spur_waehlen({}) is None


def test_automatisch_vertontes_video_nimmt_originalsprache(monkeypatch):
    """YouTube vertont Videos automatisch: dann gibt es mehrere „-orig“-Spuren (Ralf, 26.12.2026)."""
    spur = [{"ext": "json3", "url": "x"}]
    auto = {"en-orig": spur, "en": spur, "de-orig": spur, "de": spur}
    assert youtube._spur_waehlen({"automatic_captions": auto}, "de-DE")[0] == "de"
    assert youtube._spur_waehlen({"automatic_captions": auto}, "en-US")[0] == "en"
    assert youtube._spur_waehlen({"automatic_captions": auto})[0] == "de"  # unbekannt: Deutsch
    formate = [{"language": "de-DE", "language_preference": -1}, {"language": "en-US", "language_preference": 10}]
    assert youtube._spur_waehlen({"automatic_captions": auto, "formats": formate})[0] == "en"

    pr = {"playabilityStatus": {"status": "OK"}, "videoDetails": {"title": "Zwiebel Wurst Pfanne"},
          "captions": {"playerCaptionsTracklistRenderer": {
              "audioTracks": [{"audioTrackId": "en-US.10"}, {"audioTrackId": "de-DE.4"}]}}}
    html = f"<script>var ytInitialPlayerResponse = {json.dumps(pr)};</script>"
    gefragt = []

    def holen(vid, original=""):
        gefragt.append(original)
        return {"text": "ein Kilo Zwiebeln", "sprache": "de", "automatisch": True}

    monkeypatch.setattr(youtube, "_transkript_holen", holen)
    e = Einstellungen(ki_anbieter="openai", ki_api_key="sk")
    asyncio.run(youtube.entwurf_aus_video("https://youtu.be/EUpyPU_v1-E", e, web_transport=yt_transport(html),
                                          ki_transport=ki_transport([KI_ANTWORT], [])))
    assert gefragt == ["de-DE"]


def test_endpunkt_youtube(client):
    import app.main as main

    main.app.state.web_transport = yt_transport(seite())
    r = client.post("/api/import/link", json={"url": "https://youtu.be/44GSyPL-FvY"})
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["titel"] == "Linsensuppe in 30 Minuten" and e["zutaten"][0]["lebensmittel"]
    # speichern (Vorschau-Felder werden im Frontend entfernt; das Modell ignoriert sie)
    e["portionen_bestaetigt"] = True
    for k in ("import_hinweise", "portionen_quelle", "quelle_domain"):
        e.pop(k)
    assert client.post("/api/rezepte", json=e).status_code in (200, 201)

    main.app.state.web_transport = yt_transport(seite(beschreibung=NUR_INTRO))
    r = client.post("/api/import/link", json={"url": "https://youtu.be/44GSyPL-FvY"})
    assert r.status_code == 422 and "keine Zutatenliste" in r.json()["detail"]


def test_videoseite_ohne_daten():
    with pytest.raises(youtube.importer.ImportFehler) as f:
        asyncio.run(youtube.video_laden("44GSyPL-FvY", yt_transport("<html>Bitte zustimmen</html>")))
    assert "keine Videodaten" in str(f.value)


def test_vorschaubild_groesstes_und_ersatz():
    details = {"thumbnail": {"thumbnails": [{"url": "https://i.ytimg.com/a.jpg", "width": 120, "height": 90},
                                            {"url": "https://i.ytimg.com/b.jpg", "width": 1280, "height": 720},
                                            {"url": "http://unsicher/c.jpg", "width": 4000, "height": 3000}]}}
    assert youtube.vorschaubild(details, "44GSyPL-FvY") == "https://i.ytimg.com/b.jpg"
    assert youtube.vorschaubild({}, "44GSyPL-FvY") == "https://i.ytimg.com/vi/44GSyPL-FvY/hqdefault.jpg"


def test_vorschaubild_mit_haken_speichern_aber_nicht_teilen(client):
    """Mit Haken: Bild wird lokal gespeichert, Quelle = Video. In der .granny-Datei fehlt es."""
    import app.main as main

    main.app.state.web_transport = yt_transport(seite())
    main.app.state.bild_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, content=_jpg(), headers={"content-type": "image/jpeg"}))
    e = client.post("/api/import/link", json={"url": "https://youtu.be/44GSyPL-FvY"}).json()
    # so macht es die Vorschau beim Haken
    e["bild"], e["bild_quelle"] = e.pop("bild_vorschlag"), e.pop("bild_vorschlag_quelle")
    e["portionen_bestaetigt"] = True
    for k in ("import_hinweise", "portionen_quelle", "quelle_domain"):
        e.pop(k)
    r = client.post("/api/rezepte", json=e).json()
    assert r["bild"].startswith("api/dateien/") and r["bild_quelle"] == "https://www.youtube.com/watch?v=44GSyPL-FvY"
    export = client.get(f"/api/rezepte/{r['id']}/export").json()
    assert "bild" not in export and "bild_daten" not in export and "bild_quelle" not in export
    # eigenes Foto wird weiterhin mitgegeben
    r["bild_quelle"] = None
    client.put(f"/api/rezepte/{r['id']}", json=r)
    assert "bild_daten" in client.get(f"/api/rezepte/{r['id']}/export").json()


def _jpg() -> bytes:
    import io

    from PIL import Image

    b = io.BytesIO()
    Image.new("RGB", (40, 30), "red").save(b, "JPEG")
    return b.getvalue()


def test_beschreibung_ohne_werbung():
    text = """Zwiebel Wurst Pfanne grillen – so einfach!
Mit dem Code "Klaus5" bekommt ihr 5% Rabatt
Grillzange*: https://amzn.to/abc
2er Set Handschuhe https://amzn.to/def
Mein Vakuumierer:
https://amzn.to/ghi

Zutaten:
1 kg Zwiebeln
1 kg Bratwurst (https://metzger.example/wurst)
Salz www.salz.example

Zubereitung:
Alles anbraten."""
    ohne = youtube.beschreibung_ohne_werbung(text)
    assert ohne == """Zwiebel Wurst Pfanne grillen – so einfach!

Zutaten:
1 kg Zwiebeln
1 kg Bratwurst
Salz

Zubereitung:
Alles anbraten."""
    # alles in einem Absatz: nur der Link fällt weg
    absatz = "Für den Teig 500 g Mehl mit 300 ml Wasser verkneten und gehen lassen. " * 3 + "Mehr: https://x.example/y"
    assert "500 g Mehl" in youtube.beschreibung_ohne_werbung(absatz)
    assert "https" not in youtube.beschreibung_ohne_werbung(absatz)
    assert youtube.beschreibung_ohne_werbung(BESCHREIBUNG).startswith(BESCHREIBUNG.split("▶")[0].strip())


def test_beschreibung_ohne_werbung_behaelt_zutaten_nach_leerzeile():
    text = """Zutaten:

2 Zwiebeln https://a.example/b

Für die Soße:
3 Tomaten (https://a.example/c)

Mein Messer:
https://a.example/d
2er Set Handschuhe https://a.example/e"""
    assert youtube.beschreibung_ohne_werbung(text) == "Zutaten:\n\n2 Zwiebeln\n\nFür die Soße:\n3 Tomaten"


@pytest.mark.parametrize("zahl,text,belegt", [
    (4, "Zutaten für 4 Personen", True), (4, "das reicht locker für vier hungrige Leute", True),
    (12, "ergibt etwa zwölf Muffins", True), (4, "this serves four", True), (1, "für eine Person", True),
    (4, "Portionen: 4", True), (2, "Personen (ca.): 2", True), (4, "Servings: 4", True), (4, "Zutaten für 4 Pers.:", True),
    (4, "Portionen: 40", False), (4, "ein Kilo Zwiebeln, 4 Minuten braten", False), (4, "14 Personen", False), (4, "", False),
])
def test_portionen_belegt(zahl, text, belegt):
    assert youtube._portionen_belegt(zahl, text) is belegt


def test_erfundene_portionen_werden_leer():
    async def transkript(vid):
        return {"text": "ein kilo zwiebeln und ein kilo wurst", "sprache": "de", "automatisch": True}, ""

    e = asyncio.run(youtube.entwurf_aus_video(
        "https://youtu.be/44GSyPL-FvY", Einstellungen(ki_anbieter="openai", ki_api_key="sk"),
        web_transport=yt_transport(seite(beschreibung=NUR_INTRO)), transkript_holen=transkript,
        ki_transport=ki_transport([{**KI_ANTWORT, "grund_portionen": 4}], [])))
    assert e["grund_portionen"] is None and "vermutet 4" in e["portionen_quelle"]


def test_untertitel_in_originalsprache_abfragen(monkeypatch):
    """In der Originalsprache fragen, bei falscher Sprache oder Fehler ein weiterer Zugang."""
    gefragt = []

    def abfragen(antworten):
        def f(vid, original, zusatz):
            gefragt.append(zusatz)
            a = antworten[len(gefragt) - 1]
            if isinstance(a, Exception):
                raise a
            return a and {"text": "x", "sprache": a, "automatisch": True}
        gefragt.clear()
        monkeypatch.setattr(youtube, "_untertitel_abfragen", f)

    abfragen(["de"])
    assert youtube._transkript_holen("x", "de-DE")["sprache"] == "de" and gefragt == [{"lang": ["de"]}]
    abfragen(["en", "de"])
    assert youtube._transkript_holen("x", "de-DE")["sprache"] == "de" and "web" in gefragt[1]["player_client"]
    abfragen(["en", RuntimeError("weg")])
    assert youtube._transkript_holen("x", "de-DE")["sprache"] == "en" and len(gefragt) == 2
    abfragen([RuntimeError("Unsupported language code"), RuntimeError("x"), "xx"])
    assert youtube._transkript_holen("x", "xx")["sprache"] == "xx" and gefragt[2] == {}
    abfragen(["en"])
    assert youtube._transkript_holen("x")["sprache"] == "en" and gefragt == [{}]
    abfragen([RuntimeError("weg")] * 3)
    with pytest.raises(RuntimeError):
        youtube._transkript_holen("x", "de")


@pytest.mark.parametrize("menge,einheit,name,text,belegt", [
    (1, "kg", "Zwiebeln", "man braucht im Prinzip 1 kg Zwiebeln und ungefähr 1 bis 1,5 kg Bratwurst", True),
    (1.5, "kg", "Bratwurst", "man braucht im Prinzip 1 kg Zwiebeln und ungefähr 1 bis 1,5 kg Bratwurst", True),
    (500, "g", "Mehl", "ein halbes Kilo Mehl", True), (500, "g", "Mehl", "Mehl: 500g", True),
    (3, None, "Eier", "dann drei frische Eier dazu", True), (2, "EL", "Öl", "zwei gute Esslöffel Öl", True),
    (1, "EL", "Öl", "ein bisschen Öl in die Pfanne, 1 kg Zwiebeln", False),
    (1, "Prise", "Salz", "da ist schon Salz drin", False), (5, "g", "Hefe", "15 g Hefe", False),
    (5, "g", "Hefe", "1,5 g Hefe", False),
    (1, None, "Ei", "Zutaten: 1 Ei, 200 g Mehl", True), (1, None, "Ei (Größe M)", "dann ein Ei dazu", True),
    (1, None, "Ei", "1 Zwiebel einlegen", False), (1, None, "Zwiebel", "einfach Zwiebeln dazu", False),
    (1, "kg", "Mehl", "1,5 kg Mehl", False), (1, "TL", "Salz", "1/2 TL Salz", False), (1, "TL", "Salz", "1 1/2 TL Salz", False),
    (0.125, "l", "Milch", "1/8 l Milch", True), (125, "ml", "Milch", "1/8 Liter Milch", True),
    (0.33, "TL", "Salz", "1/3 TL Salz", True), (0.33, "l", "Bier", "0,33 l Bier", True), (0.67, "Tasse", "Reis", "⅔ Tasse Reis", True),
    (1000, "g", "Mehl", "1.000 g Mehl", True), (1, "kg", "Mehl", "1.000 g Mehl", True), (1000, "g", "Mehl", "11.000 g Mehl", False),
    (1.5, "TL", "Salz", "1 1/2 TL Salz", True), (1, "g", "Salz", "1" + ",1" * 20000, False),  # muss auch schnell fertig sein
])
def test_menge_belegt(menge, einheit, name, text, belegt):
    assert youtube._menge_belegt(menge, einheit, name, text) is belegt


def test_geschaetzte_mengen_und_werbung_in_notizen():
    async def transkript(vid):
        return {"text": "you need 250 g red lentils and a bit of oil", "sprache": "en", "automatisch": True}, ""

    antwort = {**KI_ANTWORT, "unsicher": [], "notizen": "Schmeckt mit Brot. Mit dem Gutscheincode zehn gibt es 10 % Rabatt. Hält 3 Tage."}
    e = asyncio.run(youtube.entwurf_aus_video(
        "https://youtu.be/44GSyPL-FvY", Einstellungen(ki_anbieter="openai", ki_api_key="sk"),
        web_transport=yt_transport(seite(beschreibung=NUR_INTRO)), transkript_holen=transkript,
        ki_transport=ki_transport([antwort], [])))
    assert [u["stelle"] for u in e["unsicher"]] == ["Olivenöl"]
    assert e["notizen"].startswith("Schmeckt mit Brot. Hält 3 Tage.") and "Gutschein" not in e["notizen"]
