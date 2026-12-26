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
import ctypes
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from typing import Callable, Optional

import httpx

from . import fortschritt, ki
from .einstellungen import Einstellungen

log = logging.getLogger("kochbuch.lokale_ki")

DATEI = "lokale-ki.json"
# Modelle, die diese App selbst auf den eigenen PC geladen hat (eine Zeile je
# Modell). Der Windows-Deinstaller bietet genau diese zum Entfernen an.
GELADEN = "lokale-ki-geladen.txt"
STANDARD_URL = "http://localhost:11434"
EIGENER_PC = (STANDARD_URL, "http://127.0.0.1:11434")
WARTEN_AUF_OLLAMA = 180  # Sekunden – Ollama startet nach der Installation erst noch
STANDARD_MODELL = ki.ANBIETER["ollama"]["modell"]
# Pausen vor dem nächsten Versuch bei Netzfehlern; geht es zwischendurch voran,
# zählt es wieder von vorn. Ollama setzt angefangene Downloads fort.
PAUSEN = (15, 30, 60, 120, 300, 300)

_ZERTIFIKAT = ("x509", "certificate")
_DNS = ("no such host", "server misbehaving", "lookup ")
_NETZ = ("max retries exceeded", "timeout", "timed out", "deadline exceeded", "connection re", "forcibly closed",
         "eof", "dial tcp", "unreachable", "tls:")


class Netzfehler(RuntimeError):
    """Vorübergehender Fehler beim Herunterladen – ein neuer Versuch lohnt sich."""

    def __init__(self, text: str, detail: str = ""):
        super().__init__(text)
        self.detail = detail


def _fehler(meldung: str) -> RuntimeError:
    """Meldung von Ollama einordnen: Netzfehler verständlich machen, Rest unverändert."""
    m = meldung.lower()
    if any(x in m for x in _ZERTIFIKAT):
        text = ("Die sichere Verbindung zum Ollama-Server wurde abgelehnt, weil Windows bzw. der Server das Zertifikat "
                "nicht kennt. Meist steckt ein Virenscanner mit HTTPS-Prüfung, eine Sperre im Router oder eine "
                "gestörte Internetverbindung dahinter.")
    elif any(x in m for x in _DNS):
        text = ("Die Adresse des Ollama-Servers wurde nicht gefunden. Meist ist die Internetverbindung kurz weg "
                "oder ein DNS-Filter (z. B. Pi-hole) sperrt sie.")
    elif any(x in m for x in _NETZ):
        text = "Die Internetverbindung wurde beim Herunterladen unterbrochen."
    else:
        return RuntimeError(f"Ollama: {meldung}")
    # Download-Adressen enthalten eine lange Signatur, die niemandem hilft
    return Netzfehler(text, re.sub(r"\?[^\s\"]+", "", meldung)[:400])


def arbeitsspeicher_gb() -> int:
    """Eingebauter Arbeitsspeicher in GB (gerundet), 0 = nicht ermittelbar."""
    try:
        if sys.platform == "win32":
            # Eingebaut, in KB. „gesamt“ unten ist ohne den Anteil der eingebauten Grafik: 8 GB zählten als 6 oder 7.
            kb = ctypes.c_ulonglong()
            if ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kb)) and kb.value:
                return round(kb.value / 1024 ** 2)

            class Stand(ctypes.Structure):  # MEMORYSTATUSEX
                _fields_ = [("laenge", ctypes.c_ulong), ("auslastung", ctypes.c_ulong),
                            ("gesamt", ctypes.c_ulonglong), ("rest", ctypes.c_ulonglong * 6)]

            stand = Stand()
            stand.laenge = ctypes.sizeof(Stand)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stand)):
                return 0
            return round(stand.gesamt / 1024 ** 3)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3)
    except (AttributeError, OSError, ValueError):
        return 0


def speicher_bedarf(modell: str, vram_gb: int = 0) -> int:
    """Empfohlener Arbeitsspeicher in GB, 0 = unbekannt. Gleiche Stufen wie die Hardware-Prüfung im
    Windows-Setup; mit passender Grafikkarte reicht weniger."""
    m = re.search(r":(\d{1,3})b\b", modell.lower())
    if not m and modell.lower() not in ("qwen3-vl", "qwen3-vl:latest"):
        return 0
    groesse = int(m.group(1)) if m else 8
    if groesse <= 2:
        return 8
    if groesse <= 4:
        return 8 if vram_gb >= 4 else 12
    return max(16, groesse + 8) if vram_gb < groesse else 16


def _dauer(sekunden: float) -> str:
    s = max(1, round(sekunden))
    return f"{s} s" if s < 60 else f"{s // 60} min {s % 60} s"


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

    def standard_modell(self, url: str) -> str:
        """Modell, wenn keins genannt ist: auf dem eigenen PC das vom Setup zur Hardware gewählte."""
        w = self.wunsch()
        return w["modell"] if w and url.rstrip("/") in EIGENER_PC else STANDARD_MODELL

    def groessen_hinweis(self, modell: str, url: str) -> str:
        """Hinweis vor dem Laden, wenn das Modell für diesen PC sehr groß ist (2.4.7), sonst "".
        Nur ein Hinweis, keine Sperre. Läuft Ollama woanders, sagt dieser PC nichts darüber aus."""
        if url.rstrip("/") not in EIGENER_PC:
            return ""
        try:
            vram = int((self.wunsch() or {}).get("vram_gb") or 0)  # hat das Windows-Setup ermittelt
        except (TypeError, ValueError):
            vram = 0
        ram, bedarf = arbeitsspeicher_gb(), speicher_bedarf(modell, vram)
        if not ram or ram >= bedarf:
            return ""
        text = (f"Das Modell {modell} ist für diesen PC sehr groß: Empfohlen sind etwa {bedarf} GB Arbeitsspeicher, "
                f"eingebaut sind {ram} GB. Es kann trotzdem laufen, braucht dann aber deutlich länger und bremst den "
                "PC. Schließe beim Auslesen am besten andere Programme.")
        if modell.startswith("qwen3-vl") and not modell.startswith("qwen3-vl:2b"):
            kleiner = "4b" if ram >= speicher_bedarf("qwen3-vl:4b", vram) else "2b"
            if not modell.startswith(f"qwen3-vl:{kleiner}"):
                text += f" Kleiner und schneller ist qwen3-vl:{kleiner}-instruct"
                text += ", es macht aber mehr Fehler." if kleiner == "2b" else "."
        return text

    def _wunsch_merken(self, **neu) -> None:
        d = self.wunsch() or {}
        d.update(neu)
        try:
            self.datei.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError as e:
            log.warning("lokale-ki.json nicht schreibbar: %s", e)

    def _geladen_merken(self, modell: str, url: str) -> None:
        if url not in EIGENER_PC:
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
            if self.zustand.get("status") != "pausiert":
                if not self._wird_geladen(modell, url.rstrip("/")):  # z. B. Haupt- und Ersatz-Modell kurz nacheinander
                    raise ki.KIFehler(f"Es wird gerade das Modell {self.zustand['modell']} geladen. "
                                      "Bitte warten, bis es fertig ist, und dann noch einmal anklicken.")
                return self.status()
            self.task.cancel()  # wartet nur auf den nächsten Versuch → sofort neu starten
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
        z["naechster_start"] = bool(w and not w.get("fertig"))  # beim_start versucht es erneut
        z["setup_modell"] = w["modell"] if w else ""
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

    # ------------------------------------------------------------ Test (2.4)
    async def testen(self, modell: str, url: str) -> str:
        """Prüft nur Ollama, egal ob es Haupt-, Ersatz- oder noch gar kein Dienst ist:
        Läuft es? Ist das Modell da? Liest es ein Testbild? Fehler als ki.KIFehler."""
        url = url.rstrip("/")
        fortschritt.melden("Verbindung zu Ollama wird geprüft")
        try:
            async with self._client(10) as c:
                r = await c.get(f"{url}/api/tags")
            r.raise_for_status()
            namen = sorted(str(m["name"]) for m in r.json()["models"] or [])
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError) as e:
            tipp = " Unter Windows: Startmenü → Ollama." if url in EIGENER_PC else ""
            raise ki.KIFehler(f"Ollama antwortet nicht unter {url}. Läuft Ollama?{tipp}") from e
        if modell == STANDARD_MODELL and modell not in namen and "qwen3-vl:latest" in namen:
            modell = "qwen3-vl"  # Vorgabe bis 2.4.3, wie in ki.Ollama
        if modell not in namen and f"{modell}:latest" not in namen:
            if self._wird_geladen(modell, url):
                raise ki.KIFehler("Ollama läuft, aber das Modell wird gerade noch heruntergeladen. "
                                  "Bitte danach noch einmal testen.")
            da = f"Vorhanden: {', '.join(namen)}." if namen else "Es ist noch kein Modell geladen."
            raise ki.KIFehler(f"Ollama läuft, aber das Modell {modell} fehlt. {da} "
                              "Mit „Modell in Ollama laden“ lässt es sich holen.")
        start = time.monotonic()
        nur_ollama = Einstellungen(ki_anbieter="ollama", ki_modell=modell, ki_basis_url=url)
        try:
            ergebnis = await ki.verbindung_testen(nur_ollama, transport=self.transport)
        except ki.KIFehler as e:
            raise ki.KIFehler(f"Ollama läuft und das Modell {modell} ist da, aber der Test mit einem Beispielbild "
                              f"hat nicht geklappt. {e}") from e
        text = f"{ergebnis} Dauer: {_dauer(time.monotonic() - start)}{await self._rechnet_auf(url, modell)}."
        e = self.einst_laden()
        if "ollama" not in (e.ki_anbieter, e.ki_ersatz_anbieter):
            text += " Ollama ist noch nicht als KI-Dienst gespeichert."
        return text

    def _wird_geladen(self, modell: str, url: str) -> bool:
        """Lädt die App gerade genau dieses Modell auf diesen Server? „-instruct“ zählt nicht,
        weil _ablauf notfalls auf das Modell ohne diesen Zusatz ausweicht."""
        if not self.task or self.task.done():
            return False
        z = self.zustand
        return (z.get("url", "").rstrip("/") == url
                and z.get("modell", "").removesuffix("-instruct") == modell.removesuffix("-instruct"))

    async def _rechnet_auf(self, url: str, modell: str) -> str:
        """Grafikkarte oder Prozessor? Nur ein Zusatz – fehlt die Angabe, bleibt er weg."""
        try:
            async with self._client(10) as c:
                r = await c.get(f"{url}/api/ps")
            for m in r.json()["models"]:
                if m["name"] in (modell, f"{modell}:latest"):
                    vram, gesamt = m.get("size_vram") or 0, m["size"]
                    return (", gerechnet auf dem Prozessor" if not vram else
                            ", gerechnet auf der Grafikkarte" if vram >= gesamt else
                            ", gerechnet teils auf der Grafikkarte, teils auf dem Prozessor")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            pass
        return ""

    async def _ziehen(self, url: str, modell: str) -> None:
        """POST /api/pull als Datenstrom; Fortschritt über alle Teile summiert."""
        teile: dict[str, tuple[int, int]] = {}
        async with self._client(httpx.Timeout(None, connect=10)) as c:
            async with c.stream("POST", f"{url}/api/pull", json={"model": modell, "stream": True}) as r:
                if r.status_code >= 400:
                    raise _fehler(f"Fehler {r.status_code}: {(await r.aread())[:200].decode('utf-8', 'replace')}")
                async for zeile in r.aiter_lines():
                    if not zeile.strip():
                        continue
                    try:
                        d = json.loads(zeile)
                    except ValueError:
                        continue
                    if d.get("error"):
                        raise _fehler(str(d["error"]))
                    if d.get("digest") and d.get("total"):
                        teile[d["digest"]] = (int(d.get("completed") or 0), int(d["total"]))
                    self.zustand.update(
                        text="Modell wird heruntergeladen" if teile else str(d.get("status", "")),
                        geladen=sum(a for a, _ in teile.values()), gesamt=sum(b for _, b in teile.values()))
                    if d.get("status") == "success":
                        return
        raise Netzfehler("Der Download wurde unterbrochen.")

    async def _ziehen_mit_geduld(self, url: str, modell: str) -> None:
        """Wie _ziehen, probiert es bei Netzfehlern nach einer Pause weiter."""
        versuch, bester = 0, 0
        while True:
            self.zustand.update(status="laedt", text="Modell wird heruntergeladen", detail="")
            try:
                return await self._ziehen(url, modell)
            except (Netzfehler, httpx.TransportError) as e:
                fehler = e if isinstance(e, Netzfehler) else Netzfehler("Ollama hat die Verbindung beendet.", str(e))
            if self.zustand["geladen"] > bester:
                versuch, bester = 0, self.zustand["geladen"]
            if versuch >= len(PAUSEN):
                raise fehler
            pause = PAUSEN[versuch]
            versuch += 1
            log.warning("Modell laden: %s (%s) – neuer Versuch in %s s", fehler, fehler.detail, pause)
            dauer = f"{pause} Sekunden" if pause < 60 else "1 Minute" if pause == 60 else f"{pause // 60} Minuten"
            self.zustand.update(status="pausiert", detail=fehler.detail,
                                text=f"{fehler} Nächster Versuch in {dauer}, Geladenes bleibt erhalten.")
            await asyncio.sleep(pause)

    async def _ablauf(self, modell: str, url: str, automatisch: bool) -> None:
        try:
            self.zustand.update(status="wartet", text="Warte auf Ollama …")
            await self._warten(url)
            kandidaten = [modell] + ([modell.removesuffix("-instruct")] if modell.endswith("-instruct") else [])
            for i, m in enumerate(kandidaten):
                if await self._vorhanden(url, m):
                    modell = m
                    break
                self.zustand.update(modell=m)
                try:
                    await self._ziehen_mit_geduld(url, m)
                    self._geladen_merken(m, url)
                    modell = m
                    break
                except RuntimeError as e:
                    if i + 1 < len(kandidaten) and "not found" in str(e).lower():
                        continue  # z. B. kein „-instruct“-Tag → Standard-Tag versuchen
                    raise
            eingetragen = self._eintragen(modell, url, kandidaten[0])
            # Auch nach „Modell in Ollama laden“: sonst käme beim nächsten Start noch das Setup-Modell dazu
            if automatisch or (self.wunsch() and url in EIGENER_PC):
                self._wunsch_merken(fertig=True, modell=modell)
            self.zustand.update(status="fertig", modell=modell, text=eingetragen)
            log.info("Lokale KI bereit: %s (%s)", modell, eingetragen)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 – Fehler landen in der Anzeige
            log.warning("Lokale KI einrichten fehlgeschlagen: %s", e)
            self.zustand.update(status="fehler", text=str(e), detail=getattr(e, "detail", ""))

    def _eintragen(self, modell: str, url: str, gewaehlt: str = "") -> str:
        """gewaehlt: Name, wie er in den Einstellungen steht (geladen wurde evtl. einer ohne „-instruct“)."""
        e = self.einst_laden()
        url_feld = "" if url == STANDARD_URL else url
        # Schon ausgewählt? Dann genau dort lassen – sonst überschriebe das Ersatz-Modell den Haupt-Dienst.
        for p, art in (("ki_", "KI-Dienst"), ("ki_ersatz_", "Ersatz-Dienst")):
            if (getattr(e, f"{p}anbieter") == "ollama"
                    and (getattr(e, f"{p}modell") or STANDARD_MODELL) in (modell, gewaehlt or modell)
                    and (getattr(e, f"{p}basis_url").rstrip("/") or STANDARD_URL) == url):
                self.einst_speichern({f"{p}modell": modell})
                return f"Als {art} eingetragen."
        if not e.ki_anbieter or (e.ki_anbieter == "ollama"):
            self.einst_speichern({"ki_anbieter": "ollama", "ki_modell": modell, "ki_basis_url": url_feld})
            return "Als KI-Dienst eingetragen."
        if not e.ki_ersatz_anbieter or e.ki_ersatz_anbieter == "ollama":
            self.einst_speichern({"ki_ersatz_anbieter": "ollama", "ki_ersatz_modell": modell, "ki_ersatz_basis_url": url_feld})
            return "Als Ersatz-Dienst eingetragen (dein bisheriger KI-Dienst bleibt der erste)."
        return "Bereit. In den Einstellungen als KI-Dienst „Ollama (lokal)“ auswählbar."
