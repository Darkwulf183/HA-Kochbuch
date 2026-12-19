"""Texterkennung ohne KI (2.2): Fotos und PDFs → Text → Rezept-Entwurf.

- PDFs mit echtem Text werden direkt gelesen (geht immer, auch ohne Tesseract).
- Fotos und eingescannte PDFs brauchen das freie Programm **Tesseract**
  (Add-on/Docker: im Image; Windows: per Häkchen im Setup). Gefunden wird es
  über KOCHBUCH_TESSERACT, sonst über den Suchpfad.
- Aus dem Text macht dieselbe Regel-Auswertung wie beim YouTube-Import ohne KI
  (youtube.beschreibung_auswerten) Zutaten, Schritte und Portionen.
- Handschrift kann Tesseract praktisch nicht lesen – dafür braucht es die KI.
Ergebnis ist immer ein Entwurf mit Vorschau, nichts wird direkt gespeichert.
"""
from __future__ import annotations

import io
import logging
import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Optional

from . import fortschritt, importer
from .dateien import PDF

log = logging.getLogger("kochbuch.texterkennung")

MIN_PDF_TEXT = 40  # weniger Zeichen auf einer PDF-Seite = vermutlich eingescannt


class TexterkennungFehler(Exception):
    pass


def programm() -> Optional[str]:
    """Pfad zu tesseract(.exe) oder None."""
    pfad = os.environ.get("KOCHBUCH_TESSERACT", "").strip()
    if pfad and Path(pfad).is_file():
        return pfad
    return shutil.which("tesseract")


def _ohne_fenster() -> dict:
    if os.name == "nt":  # unter Windows kein schwarzes Konsolenfenster aufblitzen lassen
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    return {}


@lru_cache(maxsize=4)
def _sprachen(exe: str) -> tuple[str, ...]:
    try:
        aus = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, timeout=20, **_ohne_fenster())
    except (OSError, subprocess.SubprocessError):
        return ()
    zeilen = (aus.stdout or aus.stderr).splitlines()
    return tuple(z.strip() for z in zeilen[1:] if z.strip() and " " not in z.strip())


def sprachen_param(exe: str) -> str:
    vorhanden = _sprachen(exe)
    wahl = [s for s in ("deu", "eng") if s in vorhanden]
    return "+".join(wahl) or "eng"


def verfuegbar() -> bool:
    return programm() is not None


def _vorbereiten(daten: bytes) -> bytes:
    """Graustufen, kleine Bilder vergrößern, Kontrast – hilft Tesseract deutlich."""
    from PIL import Image, ImageOps

    im = Image.open(io.BytesIO(daten))
    im = ImageOps.exif_transpose(im).convert("L")
    if max(im.size) < 1800:
        faktor = 1800 / max(im.size)
        im = im.resize((round(im.width * faktor), round(im.height * faktor)), Image.LANCZOS)
    im = ImageOps.autocontrast(im, cutoff=1)
    aus = io.BytesIO()
    im.save(aus, "PNG")
    return aus.getvalue()


def bild_lesen(daten: bytes) -> str:
    exe = programm()
    if not exe:
        raise TexterkennungFehler("Die Texterkennung (Tesseract) ist nicht installiert.")
    with tempfile.TemporaryDirectory() as tmp:
        datei = Path(tmp) / "seite.png"
        datei.write_bytes(_vorbereiten(daten))
        try:
            aus = subprocess.run([exe, str(datei), "stdout", "-l", sprachen_param(exe), "--psm", "3"],
                                 capture_output=True, timeout=180, **_ohne_fenster())
        except subprocess.TimeoutExpired as e:
            raise TexterkennungFehler("Die Texterkennung hat zu lange gebraucht.") from e
        except OSError as e:
            raise TexterkennungFehler(f"Die Texterkennung ließ sich nicht starten ({e}).") from e
    if aus.returncode != 0:
        log.warning("tesseract: %s", aus.stderr.decode("utf-8", "replace")[:500])
        raise TexterkennungFehler("Die Texterkennung konnte das Bild nicht lesen.")
    return aus.stdout.decode("utf-8", "replace")


def pdf_text(daten: bytes, max_seiten: int = 10) -> list[str]:
    """Text jeder PDF-Seite (leer bei eingescannten Seiten)."""
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(daten)
    texte = []
    for i in range(min(len(pdf), max_seiten)):
        tp = pdf[i].get_textpage()
        texte.append(tp.get_text_range() or "")
    return texte


def lesen(dateien: list) -> tuple[str, list[str]]:
    """Alle Dateien → (Text, Hinweise). Läuft blockierend (im Thread aufrufen)."""
    from .dateien import pdf_seiten_als_bilder

    teile: list[str] = []
    hinweise: list[str] = []
    for nr, d in enumerate(dateien, start=1):
        if d.mime == PDF:
            fortschritt.melden(f"PDF {nr} wird gelesen")
            seiten = pdf_text(d.daten)
            gescannt = [i for i, t in enumerate(seiten) if len(t.strip()) < MIN_PDF_TEXT]
            if gescannt and programm():
                bilder = pdf_seiten_als_bilder(d.daten)
                for i in gescannt:
                    if i < len(bilder):
                        fortschritt.melden(f"Texterkennung: PDF {nr}, Seite {i + 1}")
                        seiten[i] = bild_lesen(bilder[i])
            elif gescannt:
                hinweise.append("Das PDF enthält eingescannte Seiten ohne Text – dafür braucht es die "
                                "Texterkennung (Tesseract) oder einen KI-Dienst.")
            teile += seiten
        else:
            fortschritt.melden(f"Texterkennung: Bild {nr} von {len(dateien)}")
            teile.append(bild_lesen(d.daten))
    return "\n\n".join(t.strip() for t in teile if t.strip()), hinweise


# ---------------------------------------------------------------- Text → Entwurf

def _aufraeumen(text: str) -> str:
    """Typische Erkennungsfehler glätten, ohne Inhalte zu raten."""
    text = text.replace("\f", "\n").replace("\u00ad", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # Silbentrennung am Zeilenende
    # „l/2“, „1/2“ → ½ usw. ist Sache des Zutaten-Zerlegers; hier nur „ 9 “ statt „ g “ lassen wir bewusst stehen
    return text.strip()


def _titel(zeilen: list[str]) -> str:
    from .youtube import _ANLEITUNG_KOPF, _ZUTATEN_KOPF, _bereinigen, _hat_menge

    for z in zeilen[:12]:
        z = _bereinigen(z)
        if (3 <= len(z) <= 70 and re.search(r"[A-Za-zÄÖÜäöüß]{3}", z) and not _hat_menge(z)
                and not _ZUTATEN_KOPF.match(z) and not _ANLEITUNG_KOPF.match(z)):
            return z.strip(" :.-–")
    return "Rezept aus der Texterkennung"


def entwurf_aus_text(text: str, hinweise: Optional[list[str]] = None) -> dict:
    from .youtube import _zutat, beschreibung_auswerten

    text = _aufraeumen(text)
    if len(text) < 10:
        raise TexterkennungFehler("Auf den Bildern wurde kein Text erkannt. Bei Handschrift hilft nur die KI.")
    zeilen = text.split("\n")
    teile = beschreibung_auswerten(text)
    e = {
        "titel": _titel(zeilen), "beschreibung": "", "notizen": "",
        "grund_portionen": None, "portionen_einheit": "Personen", "portionen_bestaetigt": False,
        "portionen_quelle": "", "bild": None, "quelle_url": None, "tags": [],
        "zutaten": [], "schritte": [],
        "import_hinweise": ["Ohne KI per Texterkennung gelesen. Erkennungsfehler sind häufig "
                            "(z. B. „9“ statt „g“, „l“ statt „1“) – bitte Zutaten, Mengen und Schritte prüfen."]
                           + list(hinweise or []),
    }
    for i, zeile in enumerate(teile["zutaten"], start=1):
        menge, einheit, name = _zutat(zeile)
        e["zutaten"].append({"id": f"{i:04d}", "menge": menge, "einheit": einheit, "name": name})
    texte = importer.platzhalter_setzen(e["zutaten"], teile["schritte"])
    for i, t in enumerate(texte, start=1):
        s = {"id": f"s{i}", "titel": f"Schritt {i}", "text": t}
        sek = importer.timer_erkennen(t)
        if sek:
            s["timer_sekunden"] = sek
        e["schritte"].append(s)
    if not e["zutaten"] or not e["schritte"]:
        # Nichts geht verloren: der ganze erkannte Text steht in den Notizen
        e["notizen"] = "Erkannter Text:\n" + text
        e["import_hinweise"].append(
            "Zutatenliste und Anleitung wurden nicht sicher erkannt (Überschriften wie „Zutaten“ und "
            "„Zubereitung“ helfen). Der komplette erkannte Text steht in den Notizen – von dort übernehmen.")
    if not e["schritte"]:
        e["schritte"] = [{"id": "s1", "titel": "Zubereitung", "text": "Bitte aus dem erkannten Text (Notizen) ergänzen."}]
    n, einheit, fund = teile["portionen"]
    e["grund_portionen"], e["portionen_einheit"], e["portionen_quelle"] = n, einheit, fund
    return e
