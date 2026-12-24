"""Simuliertes Home Assistant für Tests und Probeläufe.

Bildet die REST- und WebSocket-Endpunkte nach, die das Kochbuch nutzt, und
merkt sich alle Dienstaufrufe. Start als eigener Server:
    uvicorn tests.fake_ha:app --port 8123
Token: „test-token“.
"""

from __future__ import annotations

import json
import time

from fastapi.responses import JSONResponse
from fastapi import FastAPI, Header, HTTPException, Request, WebSocket

TOKEN = "test-token"
app = FastAPI()
app.state.aufrufe = []      # [(domain, service, daten)]
app.state.ereignisse = []   # [(typ, daten)]
app.state.zustaende = {
    "todo.einkaufsliste": {"state": "0", "attributes": {"friendly_name": "Einkaufsliste"}},
    "tts.google_translate_de_de": {"state": "unknown", "attributes": {"friendly_name": "Google Translate de"}},
    "media_player.kueche": {"state": "idle", "attributes": {"friendly_name": "Küche Lautsprecher"}},
    "light.kueche": {"state": "on", "attributes": {"friendly_name": "Küchenlicht"}},
}
app.state.todo = []


def _auth(authorization: str | None):
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(401, "Unauthorized")


@app.get("/api/config")
def config(authorization: str = Header(None)):
    _auth(authorization)
    return {"version": "2026.12.1", "location_name": "Zuhause (Test)"}


@app.get("/api/states")
def states(authorization: str = Header(None)):
    _auth(authorization)
    return [{"entity_id": k, **v} for k, v in app.state.zustaende.items()]


@app.get("/api/states/{eid}")
def state(eid: str, authorization: str = Header(None)):
    _auth(authorization)
    if eid not in app.state.zustaende:
        raise HTTPException(404)
    return {"entity_id": eid, **app.state.zustaende[eid]}


@app.post("/api/states/{eid}")
async def state_setzen(eid: str, request: Request, authorization: str = Header(None)):
    _auth(authorization)
    d = await request.json()
    app.state.zustaende[eid] = {"state": d["state"], "attributes": d.get("attributes", {})}
    return {"entity_id": eid, **app.state.zustaende[eid]}


@app.get("/api/services")
def services(authorization: str = Header(None)):
    _auth(authorization)
    return [{"domain": "notify", "services": {"send_message": {}, "persistent_notification": {},
                                               "mobile_app_ralfs_iphone": {}}},
            {"domain": "timer", "services": {"start": {}, "pause": {}, "cancel": {}, "change": {}}}]


@app.post("/api/services/{domain}/{service}")
async def dienst(domain: str, service: str, request: Request, authorization: str = Header(None)):
    _auth(authorization)
    d = await request.json()
    app.state.aufrufe.append((domain, service, d))
    if domain == "light":
        app.state.zustaende[d["entity_id"]]["state"] = service.removeprefix("turn_")
    if domain == "scene" and service == "create":
        app.state.szene = {k: app.state.zustaende[k]["state"] for k in d["snapshot_entities"]}
    if domain == "scene" and service == "turn_on":
        for k, v in app.state.szene.items():
            app.state.zustaende[k]["state"] = v
    if domain == "timer":
        eid = d["entity_id"]
        z = app.state.zustaende.setdefault(eid, {"state": "idle", "attributes": {}})
        z["state"] = {"start": "active", "pause": "paused", "cancel": "idle", "change": z["state"]}[service]
    if domain == "todo" and service == "add_item":
        app.state.todo.append(d)
    if domain == "todo" and service == "update_item":
        for t in app.state.todo:
            if t.get("uid") == d["item"]:
                t["item"] = d["rename"]
    if domain == "todo" and service == "get_items":
        if "return_response" not in request.query_params:
            return JSONResponse({"message": "Service call requires responses"}, status_code=400)
        items = []
        for i, t in enumerate(app.state.todo):
            t.setdefault("uid", f"uid-{i}")
            if t["entity_id"] == d["entity_id"]:
                items.append({"summary": t["item"], "uid": t["uid"], "status": t.get("status", "needs_action")})
        return {"changed_states": [], "service_response": {d["entity_id"]: {"items": items}}}
    return []


@app.post("/api/events/{typ}")
async def ereignis(typ: str, request: Request, authorization: str = Header(None)):
    _auth(authorization)
    app.state.ereignisse.append((typ, await request.json()))
    return {"message": f"Event {typ} fired."}


@app.get("/test/protokoll")
def protokoll():
    return {"aufrufe": app.state.aufrufe, "ereignisse": app.state.ereignisse, "todo": app.state.todo}


@app.websocket("/api/websocket")
async def websocket(ws: WebSocket):
    await ws.accept()
    await ws.send_json({"type": "auth_required", "ha_version": "2026.12.1"})
    auth = await ws.receive_json()
    if auth.get("access_token") != TOKEN:
        await ws.send_json({"type": "auth_invalid", "message": "Invalid access token"})
        await ws.close()
        return
    await ws.send_json({"type": "auth_ok", "ha_version": "2026.12.1"})
    while True:
        try:
            msg = json.loads(await ws.receive_text())
        except Exception:  # noqa: BLE001
            return
        if msg["type"] == "timer/create":
            slug = msg["name"].lower().replace(" ", "_")
            app.state.zustaende[f"timer.{slug}"] = {"state": "idle", "attributes": {"friendly_name": msg["name"]}}
            await ws.send_json({"id": msg["id"], "type": "result", "success": True,
                                "result": {"id": slug, "name": msg["name"], "created": time.time()}})
        else:
            await ws.send_json({"id": msg["id"], "type": "result", "success": False,
                                "error": {"code": "unknown_command", "message": "Unknown command."}})


# ---------- simulierter OpenAI-kompatibler KI-Dienst (für Probeläufe) ----------
OMA = {
    "titel": "Omas Apfelkuchen", "beschreibung": "Saftiger Rührkuchen mit Äpfeln vom Blech",
    "grund_portionen": 1, "portionen_einheit": "Blech", "portionen_hinweis": "„für 1 Blech“ (handschriftlich oben rechts)",
    "zutaten": [
        {"id": "0001", "menge": 250, "einheit": "g", "name": "Butter, weich"},
        {"id": "0002", "menge": 200, "einheit": "g", "name": "Zucker"},
        {"id": "0003", "menge": 4, "einheit": "", "name": "Eier"},
        {"id": "0004", "menge": 350, "einheit": "g", "name": "Mehl"},
        {"id": "0005", "menge": 1, "einheit": "", "name": "Päckchen Backpulver"},
        {"id": "0006", "menge": 1.5, "einheit": "kg", "name": "Äpfel, säuerlich"},
    ],
    "schritte": [
        {"id": "s1", "titel": "Teig rühren", "text": "{0001} mit {0002} schaumig rühren, {0003} einzeln unterrühren. {0004} mit {0005} mischen und unterheben.", "timer_sekunden": None},
        {"id": "s2", "titel": "Äpfel", "text": "{0006} schälen, vierteln und einschneiden. Auf den Teig setzen.", "timer_sekunden": None},
        {"id": "s3", "titel": "Backen", "text": "Bei 180 °C etwa 40 Minuten backen.", "timer_sekunden": 2400},
    ],
    "notizen": "Rezept von Oma Erna. Mit Puderzucker bestäuben.",
    "unsicher": [{"stelle": "Zutat 0004 Menge", "hinweis": "350 oder 250 g? Ziffer schwer lesbar."}],
}


@app.post("/v1/chat/completions")
async def ki(request: Request):
    return {"choices": [{"message": {"content": json.dumps(OMA, ensure_ascii=False)}}]}
