"""iPhone-Fotos (HEIC) lesen – mit pi-heif (nur Dekoder, ohne GPL-Teile)."""
import io
from pathlib import Path

from PIL import Image

from app.dateien import Dateiablage

HEIC = Path(__file__).parent / "fixtures" / "beispiel.heic"


def test_heic_wird_als_jpeg_gespeichert(tmp_path):
    name, daten, mime = Dateiablage(tmp_path).speichern(HEIC.read_bytes(), "image/heic")
    assert name.endswith(".jpg") and mime == "image/jpeg"
    bild = Image.open(io.BytesIO(daten))
    assert bild.format == "JPEG" and bild.size == (320, 200)
    rot, gruen = bild.getpixel((40, 100)), bild.getpixel((280, 100))
    assert rot[0] > rot[1] + 80 and gruen[1] > gruen[0] + 40
