"""Baut die Windows-Version mit PyInstaller (Ordner dist/GrannysKitchenBox).

Aufruf im Repo-Hauptordner:  python windows/bauen.py
Läuft auch unter Linux (zum Prüfen des Pakets), die .exe entsteht nur unter Windows.
"""
import os
import sys
from pathlib import Path

import PyInstaller.__main__

WURZEL = Path(__file__).resolve().parent.parent
SEP = ";" if os.name == "nt" else ":"
app = WURZEL / "kochbuch" / "app"

argumente = [
    str(WURZEL / "windows" / "start.py"),
    "--name", "GrannysKitchenBox",
    "--noconfirm", "--clean", "--onedir",
    "--paths", str(WURZEL / "kochbuch"),
    "--add-data", f"{app / 'static'}{SEP}app/static",
    "--add-data", f"{app / 'seed'}{SEP}app/seed",
    "--icon", str(WURZEL / "windows" / "icon.ico"),
    "--hidden-import", "app.main",
    "--collect-submodules", "app",
    "--collect-submodules", "uvicorn",
    "--collect-all", "recipe_scrapers",
    "--collect-all", "extruct",
    "--collect-all", "mf2py",
    "--collect-all", "pyRdfa",
    "--collect-all", "w3lib",
    "--collect-all", "html_text",
    "--collect-all", "jstyleson",
    "--collect-all", "pypdfium2",
    "--collect-all", "pypdfium2_raw",
    "--collect-all", "pillow_heif",
    "--collect-data", "anthropic",
    "--distpath", str(WURZEL / "dist"),
    "--workpath", str(WURZEL / "build"),
    "--specpath", str(WURZEL / "build"),
]
if os.name == "nt":
    argumente.append("--windowed")  # kein Konsolenfenster
PyInstaller.__main__.run(argumente + sys.argv[1:])
