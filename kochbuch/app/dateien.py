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
    try:  # iPhone-Fotos; optional
        from pillow_heif import register_heif_opener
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
