"""Granny's Kitchen Box – Startprogramm der Windows-Version (CLAUDE.md 4.8).

Startet den App-Server nur auf diesem Rechner (127.0.0.1) und öffnet die
Oberfläche in einem eigenen Fenster (pywebview/WebView2). Klappt das nicht,
öffnet sich die App im Standard-Browser. Daten liegen im Benutzerordner
(%APPDATA%\\Granny's Kitchen Box) und bleiben bei Updates erhalten.
"""
from __future__ import annotations

import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

NAME = "Granny's Kitchen Box"
WUNSCH_PORT = 8099  # fester Port, damit z. B. ein Kalender-Abo gültig bleibt


def daten_ordner() -> Path:
    basis = os.environ.get("APPDATA") or str(Path.home() / ".config")
    ordner = Path(os.environ.get("KOCHBUCH_DATEN") or Path(basis) / NAME)
    ordner.mkdir(parents=True, exist_ok=True)
    return ordner


ORDNER = daten_ordner()
LAEUFT = ORDNER / "laeuft.json"   # Port der laufenden Instanz
VORNE = ORDNER / ".nach-vorne"    # zweiter Start bittet die erste nach vorn
                                  # (Inhalt: optional die Seite, die sie zeigen soll)

# Ohne Konsolenfenster gibt es kein stdout – alles ins Protokoll schreiben
logging.basicConfig(filename=ORDNER / "protokoll.txt", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)
if sys.stdout is None or sys.stderr is None:
    sys.stdout = sys.stderr = open(ORDNER / "protokoll.txt", "a", encoding="utf-8")
log = logging.getLogger("start")

os.environ["KOCHBUCH_MODUS"] = "windows"
os.environ["KOCHBUCH_DATEN"] = str(ORDNER)
os.environ.setdefault("KOCHBUCH_LOG", "INFO")


def antwortet(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/info", timeout=1.5) as r:
            return json.load(r).get("modus") == "windows"
    except Exception:
        return False


def freier_port() -> int:
    for port in (WUNSCH_PORT, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("Kein freier Port gefunden")


def rezept_datei() -> Path | None:
    """Doppelklick auf eine .granny-Datei: Windows übergibt ihren Pfad."""
    for arg in sys.argv[1:]:
        p = Path(arg)
        if p.suffix.lower() in (".granny", ".json") and p.is_file():
            return p
    return None


def vormerken(port: int, datei: Path) -> str:
    """Rezept-Datei an den App-Server geben; liefert die Seite zum Öffnen."""
    try:
        daten = json.loads(datei.read_text(encoding="utf-8"))
        anfrage = urllib.request.Request(f"http://127.0.0.1:{port}/api/import/vormerken",
                                         data=json.dumps(daten).encode(), method="POST",
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(anfrage, timeout=10) as r:
            return f"#/datei/{json.load(r)['id']}"
    except Exception as e:
        log.warning("Rezept-Datei %s nicht lesbar: %s", datei, e)
        return "#/import"


def schon_offen(datei: Path | None) -> bool:
    """Läuft die App schon? Dann die vorhandene nach vorn holen und beenden."""
    try:
        port = json.loads(LAEUFT.read_text())["port"]
    except Exception:
        return False
    if not antwortet(port):
        return False
    seite = vormerken(port, datei) if datei else ""
    VORNE.write_text(seite, encoding="utf-8")
    time.sleep(1.5)
    if VORNE.exists():  # erste Instanz hat kein Fenster (Browser-Modus)
        VORNE.unlink(missing_ok=True)
        webbrowser.open(f"http://127.0.0.1:{port}/{seite}")
    return True


def vorne_lesen() -> str | None:
    """None = keine Bitte; sonst die gewünschte Seite ("" = nur nach vorn)."""
    if not VORNE.exists():
        return None
    try:
        seite = VORNE.read_text(encoding="utf-8").strip()
    except OSError:
        seite = ""
    VORNE.unlink(missing_ok=True)
    return seite


def server_starten(port: int):
    import uvicorn
    from app.main import app

    config = uvicorn.Config(app, host="127.0.0.1", port=port, loop="asyncio", http="h11",
                            ws="none", lifespan="on", log_config=None, access_log=False)
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, name="server", daemon=True)
    t.start()
    for _ in range(300):
        if server.started:
            return server, t
        if not t.is_alive():
            break
        time.sleep(0.05)
    raise RuntimeError("Der App-Server ist nicht gestartet – Details in protokoll.txt")


def fenster(url: str, basis: str) -> bool:
    """Eigenes Fenster; False, wenn pywebview/WebView2 nicht verfügbar ist."""
    if os.environ.get("KOCHBUCH_OHNE_FENSTER") == "1":
        return False
    try:
        import webview
    except Exception as e:
        log.warning("Kein eigenes Fenster möglich (%s) – Browser wird genutzt", e)
        return False
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    except Exception:
        pass
    w = webview.create_window(NAME, url, width=1280, height=880, min_size=(380, 600),
                              text_select=True)

    def wache():
        while True:
            time.sleep(0.5)
            seite = vorne_lesen()
            if seite is not None:
                try:
                    if seite:
                        log.info("Öffne %s", basis + seite)
                        w.load_url(basis + seite)
                    w.restore()
                    w.on_top = True
                    w.on_top = False
                except Exception:
                    pass

    threading.Thread(target=wache, daemon=True).start()
    try:
        webview.start(private_mode=False, storage_path=str(ORDNER / "webview"))
    except Exception as e:
        log.warning("Fenster konnte nicht geöffnet werden (%s) – Browser wird genutzt", e)
        return False
    return True


def main():
    datei = rezept_datei()
    if schon_offen(datei):
        return
    port = freier_port()
    server, thread = server_starten(port)
    LAEUFT.write_text(json.dumps({"port": port, "pid": os.getpid()}))
    basis = f"http://127.0.0.1:{port}/"
    url = basis + (vormerken(port, datei) if datei else "")
    log.info("%s läuft auf %s, Daten in %s", NAME, basis, ORDNER)
    try:
        if not fenster(url, basis):
            webbrowser.open(url)
            # Browser-Modus: läuft, bis Windows den Prozess beendet
            while thread.is_alive():
                seite = vorne_lesen()
                if seite is not None:
                    log.info("Öffne %s", basis + seite)
                    webbrowser.open(basis + seite)
                time.sleep(0.5)
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        LAEUFT.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log.exception("Start fehlgeschlagen")
        raise
