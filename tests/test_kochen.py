"""Stufe 2: Timer, HA-Anbindung, Kochsitzungen, Einkauf, Einstellungen."""

import importlib
import time

import httpx
import pytest

import fake_ha
from app import kochen as kochen_mod


@pytest.fixture
def ha_client(tmp_path, monkeypatch):
    """App mit simuliertem Home Assistant (über ASGI, ohne Netzwerk)."""
    monkeypatch.setenv("KOCHBUCH_DATEN", str(tmp_path))
    monkeypatch.setenv("KOCHBUCH_TIMER_SCHLEIFE", "0")
    monkeypatch.delenv("SUPERVISOR_TOKEN", raising=False)
    importlib.reload(fake_ha)
    import app.main as main
    importlib.reload(main)
    main.app.state.ha_transport = httpx.ASGITransport(app=fake_ha.app)
    from fastapi.testclient import TestClient

    with TestClient(main.app) as c:
        c.put("/api/einstellungen", json={
            "ha_url": "http://ha.test", "ha_token": "test-token",
            "timer_entitaeten": ["timer.kochbuch_timer_1", "timer.kochbuch_timer_2"],
            "tts_aktiv": True, "tts_entitaet": "tts.google_translate_de_de", "tts_media_player": "media_player.kueche",
            "push_aktiv": True, "push_dienste": ["mobile_app_ralfs_iphone"],
            "licht_aktiv": True, "licht_entitaet": "light.kueche"})
        c.fake = fake_ha.app.state
        c.kochen = main.app.state.kochen
        yield c


class Uhr:
    def __init__(self, monkeypatch):
        self.t = 1_800_000_000.0
        monkeypatch.setattr(kochen_mod, "_jetzt", lambda: self.t)

    def weiter(self, s):
        self.t += s


def test_einstellungen_geheimnisse_maskiert(ha_client):
    e = ha_client.get("/api/einstellungen").json()
    assert e["ha_token"] == "••••••••"
    # maskierter Wert überschreibt den echten Token nicht
    ha_client.put("/api/einstellungen", json={"ha_token": "••••••••", "ansage_text": "Fertig: {name}"})
    assert ha_client.get("/api/ha/status").json()["verbunden"] is True


def test_ha_status_und_entitaeten(ha_client):
    s = ha_client.get("/api/ha/status").json()
    assert s["verbunden"] and s["version"] == "2026.12.1"
    listen = ha_client.get("/api/ha/entitaeten?praefix=todo.").json()
    assert listen == [{"entity_id": "todo.einkaufsliste", "name": "Einkaufsliste"}]
    assert ha_client.get("/api/ha/notify-dienste").json() == ["mobile_app_ralfs_iphone"]


def test_ha_falscher_token(ha_client):
    ha_client.put("/api/einstellungen", json={"ha_token": "falsch"})
    s = ha_client.get("/api/ha/status").json()
    assert s["verbunden"] is False and "token" in s["fehler"].lower()


def test_timer_ablauf_mit_ansage_push_licht(ha_client, monkeypatch):
    uhr = Uhr(monkeypatch)
    t = ha_client.post("/api/timer", json={"name": "Backen", "sekunden": 2400, "schritt_id": "s7"}).json()
    assert t["status"] == "laeuft" and t["rest"] == 2400 and t["ha_entitaet"] == "timer.kochbuch_timer_1"
    assert ("timer", "start", {"entity_id": "timer.kochbuch_timer_1", "duration": "00:40:00"}) in ha_client.fake.aufrufe
    uhr.weiter(600)
    assert ha_client.get(f"/api/timer").json()[0]["rest"] == 1800
    uhr.weiter(1800)
    import asyncio
    monkeypatch.setattr(kochen_mod, "BLINK_SEKUNDEN", 0)

    async def ablauf():
        fertig = await ha_client.kochen.ablaeufe_pruefen()
        await ha_client.kochen._blinken  # läuft im Hintergrund
        return fertig

    fertig = asyncio.run(ablauf())
    assert [f["name"] for f in fertig] == ["Backen"]
    aufrufe = [(d, s) for d, s, _ in ha_client.fake.aufrufe]
    assert ("tts", "speak") in aufrufe and ("notify", "mobile_app_ralfs_iphone") in aufrufe and ("light", "turn_on") in aufrufe
    tts = next(x for d, s, x in ha_client.fake.aufrufe if d == "tts")
    assert tts["message"] == "Timer Backen ist abgelaufen."
    assert ha_client.fake.ereignisse[0][0] == "kochbuch_timer_abgelaufen"
    # abgelaufen bleibt sichtbar, bis quittiert
    liste = ha_client.get("/api/timer").json()
    assert liste[0]["status"] == "abgelaufen"
    ha_client.post(f"/api/timer/{t['id']}/quittieren")
    assert ha_client.get("/api/timer").json() == []


@pytest.mark.parametrize("vorher", ["on", "off"])
def test_licht_blinkt_und_steht_danach_wie_vorher(ha_client, monkeypatch, vorher):
    monkeypatch.setattr(kochen_mod, "BLINK_SEKUNDEN", 0)
    ha_client.fake.zustaende["light.kueche"]["state"] = vorher
    assert ha_client.post("/api/ha/test-meldung?nur=licht").json() == {"meldungen": []}
    licht = [s for d, s, _ in ha_client.fake.aufrufe if d == "light"]
    paar = ["turn_off", "turn_on"] if vorher == "on" else ["turn_on", "turn_off"]
    assert licht == paar * kochen_mod.BLINK_ANZAHL
    assert not any("flash" in x for _, _, x in ha_client.fake.aufrufe)
    assert [s for d, s, _ in ha_client.fake.aufrufe if d == "scene"] == ["create", "turn_on", "delete"]
    assert ha_client.fake.zustaende["light.kueche"]["state"] == vorher


def test_licht_abbruch_stellt_zustand_wieder_her(ha_client):
    import asyncio

    async def ablauf():
        k = ha_client.kochen
        erste = k._blinken_starten("light.kueche")
        await asyncio.sleep(0.3)
        assert k._blinken_starten("light.kueche") is erste  # zweiter Timer startet nicht neu
        assert ha_client.fake.zustaende["light.kueche"]["state"] == "off"
        await k.stoppen()

    asyncio.run(ablauf())
    assert ha_client.fake.zustaende["light.kueche"]["state"] == "on"


def test_licht_nicht_erreichbar_wird_gemeldet(ha_client):
    ha_client.fake.zustaende["light.kueche"]["state"] = "unavailable"
    m = ha_client.post("/api/ha/test-meldung?nur=licht").json()["meldungen"]
    assert m and "nicht erreichbar" in m[0]


def test_mehrere_timer_pause_plus_stopp(ha_client, monkeypatch):
    uhr = Uhr(monkeypatch)
    a = ha_client.post("/api/timer", json={"name": "Kartoffeln", "sekunden": 480}).json()
    b = ha_client.post("/api/timer", json={"name": "Köfte anbraten", "sekunden": 300}).json()
    c = ha_client.post("/api/timer", json={"name": "Dritter", "sekunden": 60}).json()
    assert (a["ha_entitaet"], b["ha_entitaet"], c["ha_entitaet"]) == ("timer.kochbuch_timer_1", "timer.kochbuch_timer_2", None)
    uhr.weiter(100)
    p = ha_client.post(f"/api/timer/{a['id']}/pause").json()
    assert p["status"] == "pausiert" and p["rest"] == 380
    uhr.weiter(1000)  # Pause zählt nicht
    f = ha_client.post(f"/api/timer/{a['id']}/fortsetzen").json()
    assert f["rest"] == 380
    plus = ha_client.post(f"/api/timer/{a['id']}/plus?sekunden=60").json()
    assert plus["rest"] == 440 and plus["dauer"] == 540
    assert ("timer", "change", {"entity_id": "timer.kochbuch_timer_1", "duration": "00:01:00"}) in ha_client.fake.aufrufe
    s = ha_client.post(f"/api/timer/{b['id']}/stopp").json()
    assert s["status"] == "gestoppt"
    assert ha_client.post(f"/api/timer/{b['id']}/unsinn").status_code == 404


def test_timer_ohne_ha_laeuft_trotzdem(client, monkeypatch):
    uhr = Uhr(monkeypatch)
    t = client.post("/api/timer", json={"name": "Ruhen", "sekunden": 900}).json()
    assert t["status"] == "laeuft" and t["ha_entitaet"] is None


def test_timer_helfer_anlegen_per_websocket(ha_client):
    """WebSocket-Teil gegen einen echten Server, da ASGITransport kein WS kann."""
    import socket
    import threading

    import uvicorn

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = uvicorn.Server(uvicorn.Config(fake_ha.app, port=port, log_level="error"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    while not server.started:
        time.sleep(0.05)
    try:
        import app.main as main
        main.app.state.ha_transport = None
        ha_client.put("/api/einstellungen", json={"ha_url": f"http://127.0.0.1:{port}"})
        e = ha_client.post("/api/ha/timer-helfer?anzahl=3").json()
        assert e["timer_entitaeten"] == [f"timer.kochbuch_timer_{i}" for i in (1, 2, 3)]
        assert "timer.kochbuch_timer_3" in fake_ha.app.state.zustaende
    finally:
        server.should_exit = True
        th.join(5)


def test_kochsitzung_komplett(ha_client, monkeypatch):
    uhr = Uhr(monkeypatch)
    rid = ha_client.get("/api/rezepte").json()[0]["id"]
    s = ha_client.post("/api/sitzungen", json={"rezept_id": rid, "portionen": 8}).json()
    sid = s["id"]
    assert ha_client.fake.zustaende["sensor.kochbuch_status"]["state"] == "kocht"
    # Schritt 1: 2 min arbeiten, dann 15-min-Timer
    uhr.weiter(120)
    t1 = ha_client.post("/api/timer", json={"name": "Köfte-Masse", "sekunden": 900, "sitzung_id": sid, "schritt_id": "s1"}).json()
    uhr.weiter(60)
    ha_client.post(f"/api/sitzungen/{sid}/ereignis", json={"typ": "schritt", "schritt_id": "s2"})
    uhr.weiter(300)
    # Telefon: 10 min Pause
    ha_client.post(f"/api/sitzungen/{sid}/ereignis", json={"typ": "pause_start"})
    uhr.weiter(600)
    ha_client.post(f"/api/sitzungen/{sid}/ereignis", json={"typ": "pause_ende"})
    import asyncio
    asyncio.run(ha_client.kochen.ablaeufe_pruefen())  # Timer 1 abgelaufen (900 s nach Start)
    uhr.weiter(100)
    ha_client.post(f"/api/sitzungen/{sid}/ereignis", json={"typ": "schritt", "schritt_id": "s1"})  # zurück
    uhr.weiter(50)
    ha_client.post(f"/api/sitzungen/{sid}/ereignis", json={"typ": "schritt", "schritt_id": "s7"})
    t7 = ha_client.post("/api/timer", json={"name": "Backen", "sekunden": 2400, "sitzung_id": sid, "schritt_id": "s7"}).json()
    uhr.weiter(2400)
    asyncio.run(ha_client.kochen.ablaeufe_pruefen())
    ha_client.post(f"/api/timer/{t7['id']}/plus?sekunden=300")  # +5 min nachbacken
    uhr.weiter(300)
    asyncio.run(ha_client.kochen.ablaeufe_pruefen())
    uhr.weiter(30)
    fertig = ha_client.post(f"/api/sitzungen/{sid}/abschluss", json={"speichern": True, "bewertung": 5, "notiz": "Ofen braucht länger"}).json()
    a = fertig["auswertung"]
    assert a["brutto_sekunden"] == 120 + 60 + 300 + 600 + 100 + 50 + 2400 + 300 + 30
    assert a["pause_sekunden"] == 600
    assert a["gesamt_sekunden"] == a["brutto_sekunden"] - 600
    # Wartezeit: Timer 1 lief 900 s, davon 600 s… nein: Pause wird abgezogen → 900 - (Überlappung mit Pause)
    # Timer 1: 120..1020, Pause 480..1080 → Überlappung 540 → 360 s Warten
    # Timer 7: 1230..3630 + Verlängerung 3630..3930 = 2700 s
    assert a["warte_sekunden"] == 360 + 2700
    assert a["aktiv_sekunden"] == a["gesamt_sekunden"] - a["warte_sekunden"]
    zeiten = {z["schritt_id"]: z["sekunden"] for z in a["schritt_zeiten"]}
    assert zeiten["s1"] == 120 + 60 + 50       # inkl. Rücksprung
    assert zeiten["s2"] == 300 + 0 + 100        # Pause abgezogen
    assert zeiten["s7"] == 2400 + 300 + 30
    backen = next(t for t in a["timer_laeufe"] if t["name"] == "Backen")
    assert backen == {"schritt_id": "s7", "name": "Backen", "geplant_sekunden": 2400, "tatsaechlich_sekunden": 2700,
                      "verlaengert_sekunden": 300, "vorzeitig_gestoppt": False}
    assert ha_client.fake.zustaende["sensor.kochbuch_status"]["state"] == "aus"
    # Statistik in der Übersicht
    st = ha_client.get(f"/api/rezepte/{rid}/statistik").json()
    assert st["anzahl"] == 1 and st["durchschnitt"] == a["gesamt_sekunden"] and st["portionen"] == [8]
    assert st["timer_zuletzt"]["s7"] == 2700
    assert st["schritte"]["s1"] == 230


def test_sitzung_verwerfen_und_loeschen(ha_client, monkeypatch):
    Uhr(monkeypatch)
    rid = ha_client.get("/api/rezepte").json()[0]["id"]
    s = ha_client.post("/api/sitzungen", json={"rezept_id": rid, "portionen": 4}).json()
    ha_client.post("/api/timer", json={"name": "x", "sekunden": 60, "sitzung_id": s["id"]})
    assert ha_client.post(f"/api/sitzungen/{s['id']}/abschluss", json={"speichern": False}).json() == {"verworfen": True}
    assert ha_client.get(f"/api/sitzungen/{s['id']}").status_code == 404
    assert ha_client.get("/api/timer").json() == []
    s2 = ha_client.post("/api/sitzungen", json={"rezept_id": rid, "portionen": 4}).json()
    ha_client.post(f"/api/sitzungen/{s2['id']}/abschluss", json={"speichern": True})
    k = ha_client.patch(f"/api/sitzungen/{s2['id']}", json={"gesamt_sekunden": 3600, "bewertung": 4}).json()
    assert k["auswertung"]["gesamt_sekunden"] == 3600 and k["bewertung"] == 4
    assert len(ha_client.get(f"/api/rezepte/{rid}/sitzungen").json()) == 1
    assert ha_client.delete(f"/api/sitzungen/{s2['id']}").status_code == 204
    assert ha_client.get(f"/api/rezepte/{rid}/statistik").json() == {"anzahl": 0}


def test_einkauf_auf_ha_liste(ha_client):
    rid = ha_client.get("/api/rezepte").json()[0]["id"]
    r = ha_client.post("/api/einkauf", json={"liste": "todo.einkaufsliste", "rezept_id": rid, "portionen": 6, "eintraege": [
        {"text": "750 g Rinderhack (oder gemischt)", "beschreibung": "für İzmir Köfte, 6 Personen"},
        {"text": "2 Zwiebel, fein gerieben"}]}).json()
    assert r == {"anzahl": 2, "ergaenzt": 0}
    assert ha_client.fake.todo[0] == {"entity_id": "todo.einkaufsliste", "item": "750 g Rinderhack (oder gemischt)",
                                      "description": "für İzmir Köfte, 6 Personen"}
    assert ha_client.get("/api/einstellungen").json()["einkauf_zielliste"] == "todo.einkaufsliste"
    assert ha_client.get(f"/api/rezepte/{rid}").json()["zuletzt_gewaehlte_portionen"] == 6


def test_testmeldung(ha_client):
    r = ha_client.post("/api/ha/test-meldung").json()
    assert r["meldungen"] == []
    assert any(d == "tts" for d, _, _ in ha_client.fake.aufrufe)


def test_push_test_und_rezepttitel(ha_client, monkeypatch):
    """Push-Test schickt nur die Push-Nachricht; beim Ablauf steht der Rezeptname im Titel."""
    r = ha_client.post("/api/ha/test-meldung?nur=push").json()
    assert r["meldungen"] == []
    aufrufe = [(d, s) for d, s, _ in ha_client.fake.aufrufe]
    assert ("notify", "mobile_app_ralfs_iphone") in aufrufe and ("tts", "speak") not in aufrufe

    uhr = Uhr(monkeypatch)
    rid = ha_client.get("/api/rezepte").json()[0]["id"]
    ha_client.post("/api/timer", json={"name": "Backen", "sekunden": 60, "schritt_id": "s7", "rezept_id": rid})
    uhr.weiter(61)
    import asyncio
    asyncio.run(ha_client.kochen.ablaeufe_pruefen())
    push = [x for d, s, x in ha_client.fake.aufrufe if d == "notify"][-1]
    assert push["title"] == "İzmir Köfte" and push["message"] == "Timer Backen ist abgelaufen."
