"""Hochgeladene Dateien: Rezeptfotos, Originale für den KI-Import (Fotos, PDFs)."""

from __future__ import annotations

import io
import re
import uuid
from pathlib import Path

from PIL import Image, ImageOps

BILD_TYPEN = {"image/jpeg", "image/png", "image/webp", "image/gif", "image/heic", "image/heif"}
PDF = "application/pdf"
MAX_KANTE = 2000          # reicht für Handschrift, spart Übertragung
MAX_GROESSE = 30 * 1024 * 1024
NAME_RE = re.compile(r"^[0-9a-f]{32}\.(jpg|pdf)$")


class DateiFehler(Exception):
    pass


def _heic_aktivieren() -> None:
    try:  # iPhone-Fotos; optional. pi-heif liest nur (ohne x265, das unter GPL steht)
        from pi_heif import register_heif_opener
        register_heif_opener()
    except ImportError:
        pass


def bild_normalisieren(daten: bytes, max_kante: int = MAX_KANTE) -> bytes:
    """Dreht nach EXIF, verkleinert und speichert als JPEG."""
    _heic_aktivieren()
    try:
        im = Image.open(io.BytesIO(daten))
        im = ImageOps.exif_transpose(im)
    except Exception as e:  # noqa: BLE001
        raise DateiFehler("Bild konnte nicht gelesen werden.") from e
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    im.thumbnail((max_kante, max_kante))
    aus = io.BytesIO()
    im.save(aus, "JPEG", quality=88)
    return aus.getvalue()


def pdf_seiten_als_bilder(daten: bytes, max_seiten: int = 10) -> list[bytes]:
    """Für KI-Dienste ohne PDF-Unterstützung (z. B. Ollama)."""
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(daten)
    bilder = []
    for i in range(min(len(pdf), max_seiten)):
        seite = pdf[i].render(scale=2).to_pil()
        aus = io.BytesIO()
        seite.convert("RGB").save(aus, "JPEG", quality=85)
        bilder.append(bild_normalisieren(aus.getvalue()))
    return bilder


class Dateiablage:
    def __init__(self, ordner: Path):
        self.ordner = ordner
        ordner.mkdir(parents=True, exist_ok=True)

    def speichern(self, daten: bytes, typ: str) -> tuple[str, bytes, str]:
        """Gibt (Dateiname, gespeicherte Bytes, MIME-Typ) zurück."""
        if len(daten) > MAX_GROESSE:
            raise DateiFehler("Datei ist größer als 30 MB.")
        if typ == PDF or daten[:5] == b"%PDF-":
            name, inhalt, mime = f"{uuid.uuid4().hex}.pdf", daten, PDF
        elif typ in BILD_TYPEN or typ.startswith("image/"):
            name, inhalt, mime = f"{uuid.uuid4().hex}.jpg", bild_normalisieren(daten), "image/jpeg"
        else:
            raise DateiFehler(f"Dateityp {typ or 'unbekannt'} wird nicht unterstützt (Fotos oder PDF).")
        (self.ordner / name).write_bytes(inhalt)
        return name, inhalt, mime

    def pfad(self, name: str) -> Path:
        if not NAME_RE.match(name):
            raise DateiFehler("Ungültiger Dateiname")
        p = self.ordner / name
        if not p.exists():
            raise DateiFehler("Datei nicht gefunden")
        return p

    def loeschen(self, namen: set[str]) -> None:
        for name in namen:
            try:
                self.pfad(name).unlink()
            except (DateiFehler, OSError):
                pass  # schon weg oder (Windows) gerade geöffnet


# ---------------------------------------------------------------- Web-Bilder (4.1a)

MAX_WEBBILD = 10 * 1024 * 1024
_BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
               "Chrome/131.0 Safari/537.36")


async def webbild_laden(url: str, ablage: "Dateiablage", transport=None, referer: str | None = None) -> str | None:
    """Web-Bild einmal herunterladen und lokal ablegen → „api/dateien/<name>“ oder None.

    Viele Rezeptseiten liefern Bilder über ein CDN, das unbekannte Programme
    oder fehlenden Referer ablehnt bzw. „application/octet-stream“ als Typ
    meldet. Darum Browser-Kennung, Rezeptseite als Referer, und der Typ wird
    am Inhalt erkannt statt am Header."""
    import httpx

    if not url.startswith(("http://", "https://")):
        return None
    kopf = {"User-Agent": _BROWSER_UA, "Accept": "image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8,*/*;q=0.5"}
    if referer and referer.startswith(("http://", "https://")):
        kopf["Referer"] = referer
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True, transport=transport, headers=kopf) as c:
            antwort = await c.get(url)
        if antwort.status_code != 200 or len(antwort.content) > MAX_WEBBILD:
            return None
        typ = antwort.headers.get("content-type", "").split(";")[0].strip().lower()
        if not typ.startswith("image/"):
            typ = "image/unbekannt"  # z. B. application/octet-stream: Inhalt entscheidet
        name, _, _ = ablage.speichern(antwort.content, typ)
    except (httpx.HTTPError, DateiFehler, OSError, ValueError):
        return None  # kein Bild (HTML-Fehlerseite, kaputte Datei, nicht erreichbar)
    return f"api/dateien/{name}"
