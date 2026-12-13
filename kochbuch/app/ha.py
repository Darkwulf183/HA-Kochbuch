"""Home-Assistant-Anbindung über REST- und WebSocket-API.

Im Add-on laufen alle Aufrufe über den Supervisor (Umgebungsvariable
SUPERVISOR_TOKEN, keine Einrichtung nötig). Als eigenständiger Container
braucht die App die HA-Adresse und einen langlebigen Zugriffstoken aus den
Einstellungen.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Optional

import httpx

log = logging.getLogger("kochbuch.ha")


class HAFehler(Exception):
    pass


class HomeAssistant:
    def __init__(self, url: str = "", token: str = "", transport: Optional[httpx.AsyncBaseTransport] = None):
        sup = os.environ.get("SUPERVISOR_TOKEN")
        if sup and not url:
            self.basis = "http://supervisor/core"
            self.token = sup
            self.addon = True
        else:
            self.basis = url.rstrip("/")
            self.token = token
            self.addon = False
        self.transport = transport

    @property
    def eingerichtet(self) -> bool:
        return bool(self.basis and self.token)

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.basis,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=10,
            transport=self.transport,
        )

    async def _anfrage(self, methode: str, pfad: str, daten: Any = None) -> Any:
        if not self.eingerichtet:
            raise HAFehler("Home Assistant ist nicht verbunden.")
        try:
            async with self._client() as c:
                r = await c.request(methode, pfad, json=daten)
        except httpx.HTTPError as e:
            raise HAFehler(f"Home Assistant nicht erreichbar: {e}") from e
        if r.status_code == 401:
            raise HAFehler("Home Assistant lehnt den Zugriffstoken ab.")
        if r.status_code >= 400:
            raise HAFehler(f"Home Assistant meldet Fehler {r.status_code}: {r.text[:200]}")
        return r.json() if r.content else None

    async def pruefen(self) -> dict:
        d = await self._anfrage("GET", "/api/config")
        return {"version": d.get("version"), "ort": d.get("location_name")}

    async def zustaende(self, praefix: str = "") -> list[dict]:
        alle = await self._anfrage("GET", "/api/states")
        return [z for z in alle if z["entity_id"].startswith(praefix)]

    async def zustand(self, entity_id: str) -> Optional[dict]:
        try:
            return await self._anfrage("GET", f"/api/states/{entity_id}")
        except HAFehler:
            return None

    async def dienst(self, domain: str, service: str, daten: dict) -> Any:
        return await self._anfrage("POST", f"/api/services/{domain}/{service}", daten)

    async def dienst_antwort(self, domain: str, service: str, daten: dict) -> Any:
        """Dienst mit Rückgabewert (z. B. todo.get_items) → service_response."""
        r = await self._anfrage("POST", f"/api/services/{domain}/{service}?return_response", daten)
        return (r or {}).get("service_response") if isinstance(r, dict) else None

    async def zustand_setzen(self, entity_id: str, state: str, attribute: dict) -> None:
        await self._anfrage("POST", f"/api/states/{entity_id}", {"state": state, "attributes": attribute})

    async def ereignis(self, typ: str, daten: dict) -> None:
        await self._anfrage("POST", f"/api/events/{typ}", daten)

    # ---------- WebSocket: Timer-Helfer anlegen ----------
    async def ws(self, befehle: list[dict]) -> list[dict]:
        """Führt WebSocket-Befehle nacheinander aus (z. B. timer/create)."""
        import websockets

        if not self.eingerichtet:
            raise HAFehler("Home Assistant ist nicht verbunden.")
        url = self.basis.replace("http://", "ws://").replace("https://", "wss://") + (
            "/websocket" if self.addon else "/api/websocket"
        )
        ergebnisse = []
        try:
            async with websockets.connect(url, open_timeout=10) as ws:
                await ws.recv()  # auth_required
                await ws.send(json.dumps({"type": "auth", "access_token": self.token}))
                antwort = json.loads(await ws.recv())
                if antwort.get("type") != "auth_ok":
                    raise HAFehler("Home Assistant lehnt den Zugriffstoken ab.")
                for i, b in enumerate(befehle, start=1):
                    await ws.send(json.dumps({"id": i, **b}))
                    while True:
                        r = json.loads(await ws.recv())
                        if r.get("id") == i:
                            break
                    if not r.get("success"):
                        raise HAFehler(f"Befehl {b['type']} fehlgeschlagen: {r.get('error', {}).get('message')}")
                    ergebnisse.append(r.get("result"))
        except (OSError, websockets.exceptions.WebSocketException) as e:
            raise HAFehler(f"WebSocket-Verbindung fehlgeschlagen: {e}") from e
        return ergebnisse

    async def timer_helfer_anlegen(self, anzahl: int = 4) -> list[str]:
        """Legt fehlende Timer-Helfer „Kochbuch Timer 1…n“ an (wie in der
        HA-Oberfläche unter Einstellungen → Helfer) und gibt ihre entity_ids zurück."""
        vorhanden = {z["entity_id"] for z in await self.zustaende("timer.kochbuch_timer_")}
        befehle = []
        for i in range(1, anzahl + 1):
            if f"timer.kochbuch_timer_{i}" not in vorhanden:
                befehle.append({"type": "timer/create", "name": f"Kochbuch Timer {i}",
                                "icon": "mdi:chef-hat", "duration": "00:00:00", "restore": True})
        if befehle:
            await self.ws(befehle)
        return [f"timer.kochbuch_timer_{i}" for i in range(1, anzahl + 1)]


def dauer_hms(sek: int) -> str:
    sek = max(0, int(sek))
    return f"{sek // 3600:02d}:{sek % 3600 // 60:02d}:{sek % 60:02d}"
