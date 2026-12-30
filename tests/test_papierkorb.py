"""Papierkorb für gelöschte Rezepte (2.4.7, CLAUDE.md 4.19)."""

import io
import sqlite3
from datetime import date, datetime, timedelta, timezone

from PIL import Image

REZEPT = {"titel": "Linsensuppe", "grund_portionen": 2, "portionen_bestaetigt": True,
          "zutaten": [{"id": "0001", "menge": 200, "einheit": "g", "name": "Linsen"}],
          "schritte": [{"id": "s1", "titel": "Kochen", "text": "{0001} kochen."}]}


def _anlegen(client, **mehr):
    return client.post("/api/rezepte", json={**REZEPT, **mehr}).json()


def _foto(client):
    puffer = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(puffer, "PNG")
    return client.post("/api/dateien", files={"datei": ("a.png", puffer.getvalue(), "image/png")}).json()


def _altern(client, rid, tage):
    """Löschzeitpunkt in die Vergangenheit legen."""
    zeit = (datetime.now(timezone.utc) - timedelta(days=tage)).isoformat(timespec="seconds")
    con = client.app.state.db.con
    con.execute("UPDATE rezepte SET geloescht=? WHERE id=?", (zeit, rid))
    con.commit()


def _suppen(client):
    return next(k for k in client.get("/api/kochbuecher").json() if k["name"] == "Suppen")


def _kochen(client, rid):
    s = client.post("/api/sitzungen", json={"rezept_id": rid, "portionen": 2, "schritt_id": "s1"}).json()
    client.post(f"/api/sitzungen/{s['id']}/abschluss", json={"speichern": True})


def test_loeschen_und_zurueckholen(client):
    kb = client.post("/api/kochbuecher", json={"name": "Suppen"}).json()["id"]
    r = _anlegen(client, kochbuch_ids=[kb])
    rid = r["id"]
    _kochen(client, rid)
    tag = date.today().isoformat()
    client.post("/api/plan", json={"datum": tag, "rezept_id": rid})
    plan = lambda: client.get(f"/api/plan?von={tag}&bis={tag}").json()[0]  # noqa: E731

    assert client.delete(f"/api/rezepte/{rid}").status_code == 204
    # überall weg
    assert client.get(f"/api/rezepte/{rid}").status_code == 404
    assert client.get(f"/api/rezepte/{rid}/export").status_code == 404
    assert client.put(f"/api/rezepte/{rid}", json=REZEPT).status_code == 404
    assert client.delete(f"/api/rezepte/{rid}").status_code == 404
    assert rid not in [x["id"] for x in client.get("/api/rezepte").json()]
    assert client.get("/api/ha/rezepte?q=linsensuppe").json() == []
    assert _suppen(client)["anzahl"] == 0
    assert plan()["anzeige"] == "(gelöschtes Rezept)" and plan()["rezept_titel"] is None
    korb = client.get("/api/papierkorb").json()
    assert [(x["id"], x["titel"], x["resttage"]) for x in korb] == [(rid, "Linsensuppe", 30)]

    zurueck = client.post(f"/api/papierkorb/{rid}/wiederherstellen").json()
    assert {k: v for k, v in zurueck.items() if k != "analyse"} == {k: v for k, v in r.items() if k != "analyse"}
    assert client.get("/api/papierkorb").json() == []
    assert client.get(f"/api/rezepte/{rid}/statistik").json()["anzahl"] == 1
    assert _suppen(client)["anzahl"] == 1
    assert plan()["anzeige"] == "Linsensuppe"


def test_nur_aus_dem_papierkorb_endgueltig_loeschen(client):
    rid = _anlegen(client)["id"]
    assert client.delete(f"/api/papierkorb/{rid}").status_code == 404
    assert client.post(f"/api/papierkorb/{rid}/wiederherstellen").status_code == 404
    assert client.delete("/api/papierkorb").json() == {"geloescht": 0}
    assert client.get(f"/api/rezepte/{rid}").status_code == 200


def test_endgueltig_loeschen_mit_fotos_und_kochzeiten(client):
    eigenes, geteilt = _foto(client), _foto(client)
    rid = _anlegen(client, bild=eigenes["url"], originale=[geteilt["name"]])["id"]
    _anlegen(client, titel="Variante", bild=geteilt["url"])
    _kochen(client, rid)
    client.delete(f"/api/rezepte/{rid}")
    assert client.get("/" + eigenes["url"]).status_code == 200
    assert client.delete(f"/api/papierkorb/{rid}").status_code == 204
    assert client.get("/" + eigenes["url"]).status_code == 404
    assert client.get("/" + geteilt["url"]).status_code == 200  # nutzt die Variante noch
    assert client.get("/api/papierkorb").json() == []
    assert client.app.state.db.con.execute("SELECT COUNT(*) FROM sitzungen WHERE rezept_id=?", (rid,)).fetchone()[0] == 0


def test_nach_30_tagen_automatisch_weg(client):
    alt, neu, da = (_anlegen(client, titel=t)["id"] for t in ("Alt", "Neu", "Da"))
    client.delete(f"/api/rezepte/{alt}")
    client.delete(f"/api/rezepte/{neu}")
    _altern(client, alt, 30)
    _altern(client, neu, 29)
    assert client.app.state.papierkorb.aufraeumen() == 1
    assert [(x["id"], x["resttage"]) for x in client.get("/api/papierkorb").json()] == [(neu, 1)]
    assert client.get(f"/api/rezepte/{da}").status_code == 200
    assert client.delete("/api/papierkorb").json() == {"geloescht": 1}


def test_sicherung_ohne_papierkorb_holt_von_dort_zurueck(client):
    kb = client.post("/api/kochbuecher", json={"name": "Suppen"}).json()["id"]
    rid = _anlegen(client, kochbuch_ids=[kb])["id"]
    _kochen(client, rid)
    vorher = client.get("/api/sicherung").content
    client.delete(f"/api/rezepte/{rid}")
    ohne = client.get("/api/sicherung").content
    erg = client.post("/api/sicherung", files={"datei": ("s.zip", ohne, "application/zip")}).json()
    assert erg["rezepte"] == 0 and len(client.get("/api/papierkorb").json()) == 1
    client.delete(f"/api/kochbuecher/{kb}")
    erg = client.post("/api/sicherung", files={"datei": ("s.zip", vorher, "application/zip")}).json()
    assert erg["rezepte"] == 1 and erg["sitzungen"] == 0
    assert client.get("/api/papierkorb").json() == []
    assert [x["id"] for x in client.get("/api/rezepte").json() if x["titel"] == "Linsensuppe"] == [rid]
    assert _suppen(client)["anzahl"] == 1


def test_sicherung_laesst_hiesige_verknuepfung(client):
    """Aus dem Papierkorb geholt: Der Verweis auf eine Mischung von hier bleibt, ein toter wird ersetzt."""
    def verweis(rid):
        return client.get(f"/api/rezepte/{rid}").json()["zutaten"][0]["rezept_id"]

    def einspielen():
        client.post("/api/sicherung", files={"datei": ("s.zip", zip_datei, "application/zip")})

    alt = _anlegen(client, titel="Rub", art="mischung")["id"]
    zutat = {"id": "0001", "menge": 1, "einheit": "TL", "name": "Rub", "rezept_id": alt}
    r = _anlegen(client, titel="Steak", zutaten=[zutat])
    zip_datei = client.get("/api/sicherung").content

    neu = _anlegen(client, titel="Neuer Rub", art="mischung")["id"]
    client.put(f"/api/rezepte/{r['id']}", json={**r, "zutaten": [{**zutat, "rezept_id": neu}]})
    client.delete(f"/api/rezepte/{r['id']}")
    einspielen()
    assert verweis(r["id"]) == neu

    client.delete(f"/api/rezepte/{neu}")
    client.delete(f"/api/papierkorb/{neu}")
    einspielen()
    assert verweis(r["id"]) == alt


def test_alte_datenbank_bekommt_die_spalte(tmp_path):
    from app.db import SCHEMA, Datenbank
    pfad = tmp_path / "alt.db"
    con = sqlite3.connect(pfad)
    con.executescript(SCHEMA)
    con.execute("INSERT INTO rezepte (titel, grund_portionen, erstellt, geaendert) VALUES ('Omas Kuchen', 4, 'x', 'x')")
    con.commit()
    con.close()
    db = Datenbank(pfad)
    assert [r.titel for r in db.alle()] == ["Omas Kuchen"] and db.geloeschte() == []
    assert Datenbank(pfad).alle()[0].geloescht is None  # zweiter Start
