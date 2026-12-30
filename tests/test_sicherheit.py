"""Schutz vor fremden Webseiten (2.3.3)."""

FREMD = {"Sec-Fetch-Site": "cross-site", "Origin": "https://boese.example"}


def test_fremde_webseite_darf_nichts_aendern(client):
    assert client.post("/api/kochbuecher", json={"name": "X"}, headers=FREMD).status_code == 403
    assert [k["name"] for k in client.get("/api/kochbuecher").json()] == ["Meine Rezepte"]


def test_eigene_oberflaeche_und_automationen_gehen(client):
    eigene = {"Sec-Fetch-Site": "same-origin", "Origin": "http://testserver"}
    assert client.post("/api/kochbuecher", json={"name": "A"}, headers=eigene).status_code == 201
    # z. B. rest_command aus Home Assistant: ohne Browser-Angaben, Add-on-Hostname
    assert client.post("/api/kochbuecher", json={"name": "B"}, headers={"Host": "abc-ha-kochbuch:8099"}).status_code == 201
    assert client.get("/api/ha/heute", headers={"Host": "abc-ha-kochbuch:8099"}).status_code == 200


def test_windows_nur_vom_eigenen_rechner(client, monkeypatch):
    monkeypatch.setenv("KOCHBUCH_MODUS", "windows")
    for host in ("127.0.0.1:8099", "localhost:8099"):
        eigene = {"Host": host, "Origin": f"http://{host}"}
        assert client.get("/api/info", headers=eigene).status_code == 200
        assert client.post("/api/kochbuecher", json={"name": host}, headers=eigene).status_code == 201
    assert client.get("/api/einstellungen", headers={"Host": "boese.example"}).status_code == 403
    assert client.post("/api/kochbuecher", json={"name": "X"},
                       headers={"Host": "127.0.0.1:8099", "Origin": "https://boese.example"}).status_code == 403


def test_http_im_heimnetz_ohne_sec_fetch(client):
    """Bei http (kein localhost) schickt der Browser kein Sec-Fetch-Site – dann zählt Origin."""
    lan = {"Host": "192.168.1.5:8099"}
    for herkunft in ("https://boese.example", "null"):
        assert client.post("/api/kochbuecher", json={"name": "X"}, headers={**lan, "Origin": herkunft}).status_code == 403
    assert [k["name"] for k in client.get("/api/kochbuecher").json()] == ["Meine Rezepte"]
    erlaubt = [
        {**lan, "Origin": "http://192.168.1.5:8099"},                                     # Tablet direkt
        {"Host": "app:8099", "X-Forwarded-Host": "kochen.lan", "Origin": "http://kochen.lan"},      # Reverse-Proxy
        {"Host": "app:8099", "X-Ingress-Path": "/api/hassio_ingress/x", "Origin": "http://ha.lan:8123"},  # HA-Seitenleiste
    ]
    for i, kopf in enumerate(erlaubt):
        assert client.post("/api/kochbuecher", json={"name": f"K{i}"}, headers=kopf).status_code == 201
