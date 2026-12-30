"""Stufe 4: Kochbücher, Wochenplan, Kalender-Feed, Einkauf mehrerer Rezepte."""

from datetime import date, timedelta

from app.organisation import zusammenfuehren
from test_kochen import ha_client  # noqa: F401  (Fixture)


def test_kochbuecher(client):
    k = client.post("/api/kochbuecher", json={"name": "Omas Rezepte"}).json()
    r = client.get("/api/rezepte/1").json()
    r["kochbuch_ids"] = [k["id"]]
    assert client.put("/api/rezepte/1", json=r).json()["kochbuch_ids"] == [k["id"]]
    standard, oma = client.get("/api/kochbuecher").json()
    assert oma == {"id": k["id"], "name": "Omas Rezepte", "beschreibung": "", "standard": False, "anzahl": 1}
    assert standard["name"] == "Meine Rezepte" and standard["standard"] and standard["anzahl"] == 0
    client.put(f"/api/kochbuecher/{k['id']}", json={"name": "Von Oma"})
    assert client.get("/api/kochbuecher").json()[1]["name"] == "Von Oma"
    # Kochbuch löschen lässt die Rezepte stehen
    assert client.delete(f"/api/kochbuecher/{k['id']}").status_code == 204
    r = client.get("/api/rezepte/1").json()
    assert r["titel"] == "İzmir Köfte" and r["kochbuch_ids"] == []


def test_wochenplan_und_kalender(client):
    heute = date.today()
    e = client.post("/api/plan", json={"datum": heute.isoformat(), "rezept_id": 1, "portionen": 6}).json()
    assert e["anzeige"] == "İzmir Köfte" and e["mahlzeit"] == "Abendessen"
    client.post("/api/plan", json={"datum": (heute + timedelta(days=1)).isoformat(), "mahlzeit": "Mittagessen", "titel": "Pizza bestellen"})
    assert client.post("/api/plan", json={"datum": heute.isoformat()}).status_code == 422
    assert client.post("/api/plan", json={"datum": heute.isoformat(), "rezept_id": 999}).status_code == 422
    woche = client.get(f"/api/plan?von={heute}&bis={heute + timedelta(days=6)}").json()
    assert [x["anzeige"] for x in woche] == ["İzmir Köfte", "Pizza bestellen"]

    ics = client.get("/api/plan.ics")
    assert ics.headers["content-type"].startswith("text/calendar")
    t = ics.text
    assert t.startswith("BEGIN:VCALENDAR\r\n") and t.count("BEGIN:VEVENT") == 2
    assert f"DTSTART:{heute:%Y%m%d}T183000" in t and "SUMMARY:Abendessen: İzmir Köfte" in t
    assert "DESCRIPTION:Für 6 Personen" in t and "SUMMARY:Mittagessen: Pizza bestellen" in t
    assert all(len(z.encode()) <= 75 for z in t.split("\r\n"))

    # Verschieben und löschen
    e2 = client.put(f"/api/plan/{e['id']}", json={"datum": (heute + timedelta(days=2)).isoformat(), "rezept_id": 1, "portionen": 2}).json()
    assert e2["portionen"] == 2
    assert client.delete(f"/api/plan/{e['id']}").status_code == 204
    assert client.get("/api/plan.ics").text.count("BEGIN:VEVENT") == 1
    # gelöschtes Rezept: Planeintrag bleibt lesbar
    client.post("/api/plan", json={"datum": heute.isoformat(), "rezept_id": 1})
    client.delete("/api/rezepte/1")
    assert "(gelöschtes Rezept)" in [x["anzeige"] for x in client.get(f"/api/plan?von={heute}&bis={heute}").json()]


def test_kalender_adresse(client, monkeypatch):
    assert client.get("/api/plan/kalender-adresse").json()["url"].endswith("/api/plan.ics")
    monkeypatch.setenv("SUPERVISOR_TOKEN", "x")
    monkeypatch.setenv("HOSTNAME", "abc123-ha-kochbuch")
    assert client.get("/api/plan/kalender-adresse").json() == {"url": "http://abc123-ha-kochbuch:8099/api/plan.ics", "addon": True}


def test_zusammenfuehren():
    vorhanden = [
        {"summary": "2 Zwiebeln", "uid": "a", "status": "needs_action"},
        {"summary": "500 g Rinderhack (oder gemischt)", "uid": "b", "status": "needs_action"},
        {"summary": "1 l Milch", "uid": "c", "status": "completed"},
        {"summary": "Brot", "uid": "d", "status": "needs_action"},
    ]
    neu, aendern = zusammenfuehren(
        ["3 Zwiebeln", "250 g Rinderhack", "200 ml Sahne", "1 l Milch", "1 kg Rinderhack"], vorhanden)
    assert neu == ["200 ml Sahne", "1 l Milch", "1 kg Rinderhack"]  # erledigte und andere Einheiten neu
    assert sorted(aendern, key=lambda x: x["uid"]) == [
        {"uid": "a", "rename": "5 Zwiebeln"}, {"uid": "b", "rename": "750 g Rinderhack (oder gemischt)"}]


def test_einkauf_mehrere_rezepte_ergaenzt(ha_client):  # noqa: F811
    ha_client.fake.todo.append({"entity_id": "todo.einkaufsliste", "item": "2 Zwiebel, fein gerieben", "uid": "x1"})
    r = ha_client.post("/api/einkauf", json={
        "liste": "todo.einkaufsliste", "rezepte": [{"id": 1, "portionen": 8}],
        "eintraege": [{"text": "1 Zwiebel, fein gerieben"}, {"text": "800 ml heißes Wasser"}]}).json()
    assert r == {"anzahl": 1, "ergaenzt": 1}
    namen = [t["item"] for t in ha_client.fake.todo]
    assert namen == ["3 Zwiebel, fein gerieben", "800 ml heißes Wasser"]
    assert ha_client.get("/api/rezepte/1").json()["zuletzt_gewaehlte_portionen"] == 8
