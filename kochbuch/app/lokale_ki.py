"""Lokale KI einrichten (2.2): Modell in Ollama laden und eintragen.

Windows: Das Setup installiert Ollama auf Wunsch (Häkchen) und legt im
Datenordner `lokale-ki.json` an ({"modell": "qwen3-vl:4b-instruct", ...},
Modell passend zur Hardware). Beim Start lädt die App dieses Modell im
Hintergrund (mit Fortschritt) und trägt Ollama in die KI-Einstellungen ein –
als Haupt-Dienst, wenn noch keiner eingerichtet ist, sonst als Ersatz-Dienst.

Add-on/Docker: Wer schon einen Ollama-Server hat, kann in den Einstellungen
ein Modell per Knopf laden lassen (gleiche Funktion, ohne Datei).
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Callable, Optional

import httpx

from .einstellungen import Einstellungen

log = logging.getLogger("kochbuch.lokale_ki")

DATEI = "lokale-ki.json"
# Modelle, die diese App selbst auf den eigenen PC geladen hat (eine Zeile je
# Modell). Der Windows-Deinstaller bietet genau diese zum Entfernen an.
GELADEN = "lokale-ki-geladen.txt"
STANDARD_URL = "http://localhost:11434"
WARTEN_AUF_OLLAMA = 180  # Sekunden – Ollama startet nach der Installation erst noch


class LokaleKI:
    def __init__(self, ordner: Path, einst_laden: Callable[[], Einstellungen],
                 einst_speichern: Callable[[dict], Einstellungen], transport=None):
        self.datei = ordner / DATEI
        self.geladen = ordner / GELADEN
        self.einst_laden = einst_laden
        self.einst_speichern = einst_speichern
        self.transport = transport
        self.task: Optional[asyncio.Task] = None
        self.zustand: dict = {"status": "aus"}

    # ------------------------------------------------------------ Datei vom Setup
    def wunsch(self) -> Optional[dict]:
        try:
            d = json.loads(self.datei.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return None
        return d if isinstance(d, dict) and d.get("modell") else None

    def _wunsch_merken(self, **neu) -> None:
        d = self.wunsch() or {}
        d.update(neu)
        try:
            self.datei.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError as e:
            log.warning("lokale-ki.json nicht schreibbar: %s", e)

    def _geladen_merken(self, modell: str, url: str) -> None:
        if url not in (STANDARD_URL, "http://127.0.0.1:11434"):
            return  # fremder Server – dort räumt die App nichts auf
        try:
            bisher = self.geladen.read_text(encoding="utf-8").split() if self.geladen.exists() else []
            if modell not in bisher:
                self.geladen.write_text("\n".join([*bisher, modell]) + "\n", encoding="utf-8")
        except OSError as e:
            log.warning("%s nicht schreibbar: %s", GELADEN, e)

    def beim_start(self) -> None:
        w = self.wunsch()
        if w and not w.get("fertig"):
            self.starten(w["modell"], w.get("url") or STANDARD_URL, automatisch=True)
        elif w:
            self.zustand = {"status": "fertig", "modell": w["modell"]}

    # ------------------------------------------------------------ Laden
    def starten(self, modell: str, url: str = STANDARD_URL, automatisch: bool = False) -> dict:
        if self.task and not self.task.done():
            return self.status()
        self.zustand = {"status": "startet", "modell": modell, "url": url, "automatisch": automatisch,
                        "text": "Warte auf Ollama …", "geladen": 0, "gesamt": 0, "start": time.time()}
        self.task = asyncio.create_task(self._ablauf(modell, url.rstrip("/"), automatisch))
        return self.status()

    async def stoppen(self) -> None:
        if self.task and not self.task.done():
            self.task.cancel()
            try:
                await self.task
            except (asyncio.CancelledError, Exception):
                pass

    def status(self) -> dict:
        z = {k: v for k, v in self.zustand.items() if k != "start"}
        if "start" in self.zustand:
            z["sekunden"] = round(time.time() - self.zustand["start"])
        w = self.wunsch()
        z["vom_setup"] = bool(w)
        return z

    def _client(self, timeout) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout, transport=self.transport)

    async def _warten(self, url: str) -> None:
        ende = time.time() + WARTEN_AUF_OLLAMA
        while True:
            try:
                async with self._client(5) as c:
                    r = await c.get(f"{url}/api/version")
                if r.status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            if time.time() > ende:
                raise RuntimeError("Ollama antwortet nicht. Läuft Ollama? (Unter Windows: Startmenü → Ollama)")
            await asyncio.sleep(3)

    async def _vorhanden(self, url: str, modell: str) -> bool:
        async with self._client(15) as c:
            r = await c.get(f"{url}/api/tags")
        namen = {m.get("name") for m in r.json().get("models", [])}
        return modell in namen or (":" not in modell and f"{modell}:latest" in namen)

    async def _ziehen(self, url: str, modell: str) -> None:
        """POST /api/pull als Datenstrom; Fortschritt über alle Teile summiert."""
        teile: dict[str, tuple[int, int]] = {}
        async with self._client(httpx.Timeout(None, connect=10)) as c:
            async with c.stream("POST", f"{url}/api/pull", json={"model": modell, "stream": True}) as r:
                if r.status_code >= 400:
                    raise RuntimeError(f"Ollama: Fehler {r.status_code}: {(await r.aread())[:200].decode('utf-8', 'replace')}")
                async for zeile in r.aiter_lines():
                    if not zeile.strip():
                        continue
                    try:
                        d = json.loads(zeile)
                    except ValueError:
                        continue
                    if d.get("error"):
                        raise RuntimeError(f"Ollama: {d['error']}")
                    if d.get("digest") and d.get("total"):
                        teile[d["digest"]] = (int(d.get("completed") or 0), int(d["total"]))
                    self.zustand.update(
                        text="Modell wird heruntergeladen" if teile else str(d.get("status", "")),
                        geladen=sum(a for a, _ in teile.values()), gesamt=sum(b for _, b in teile.values()))
                    if d.get("status") == "success":
                        return
        raise RuntimeError("Der Download wurde unterbrochen – er wird beim nächsten Start fortgesetzt.")

    async def _ablauf(self, modell: str, url: str, automatisch: bool) -> None:
        try:
            self.zustand.update(status="wartet", text="Warte auf Ollama …")
            await self._warten(url)
            kandidaten = [modell] + ([modell.removesuffix("-instruct")] if modell.endswith("-instruct") else [])
            for i, m in enumerate(kandidaten):
                if await self._vorhanden(url, m):
                    modell = m
                    break
                self.zustand.update(status="laedt", modell=m, text="Modell wird heruntergeladen")
                try:
                    await self._ziehen(url, m)
                    self._geladen_merken(m, url)
                    modell = m
                    break
                except RuntimeError as e:
                    if i + 1 < len(kandidaten) and "not found" in str(e).lower():
                        continue  # z. B. kein „-instruct“-Tag → Standard-Tag versuchen
                    raise
            eingetragen = self._eintragen(modell, url)
            if automatisch:
                self._wunsch_merken(fertig=True, modell=modell)
            self.zustand.update(status="fertig", modell=modell, text=eingetragen)
            log.info("Lokale KI bereit: %s (%s)", modell, eingetragen)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 – Fehler landen in der Anzeige
            log.warning("Lokale KI einrichten fehlgeschlagen: %s", e)
            self.zustand.update(status="fehler", text=str(e))

    def _eintragen(self, modell: str, url: str) -> str:
        e = self.einst_laden()
        url_feld = "" if url == STANDARD_URL else url
        if not e.ki_anbieter or (e.ki_anbieter == "ollama"):
            self.einst_speichern({"ki_anbieter": "ollama", "ki_modell": modell, "ki_basis_url": url_feld})
            return "Als KI-Dienst eingetragen."
        if not e.ki_ersatz_anbieter or e.ki_ersatz_anbieter == "ollama":
            self.einst_speichern({"ki_ersatz_anbieter": "ollama", "ki_ersatz_modell": modell, "ki_ersatz_basis_url": url_feld})
            return "Als Ersatz-Dienst eingetragen (dein bisheriger KI-Dienst bleibt der erste)."
        return "Bereit. In den Einstellungen als KI-Dienst „Ollama (lokal)“ auswählbar."
