"""Rundung (CLAUDE.md 4.6): Python und Frontend müssen gleich rechnen."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.importer import zutat_zerlegen
from app.mengen import runden, skalieren, zahl_de

JS = Path(__file__).parent.parent / "kochbuch/app/static/mengen.js"
FAELLE = [
    (0.5, "g", 0.5), (0.75, "g", 0.75), (0.004, "g", 0.01), (1.25, "g", 1.3), (12, "g", 12),
    (325, "ml", 325), (487.5, "ml", 488), (0.05, "kg", 0.05), (1.325, "kg", 1.325), (0.0005, "kg", 0.0005),
    (0.125, "TL", 0.13), (1.1, "TL", 1), (2.5, None, 2.5), (0.2, "Prise", 1), (0, "g", 0),
]


def _node(ausdruck: str):
    if not shutil.which("node"):
        pytest.skip("node fehlt")
    code = "import(process.argv[1]).then((M) => console.log(JSON.stringify(" + ausdruck + ")))"
    aus = subprocess.run(["node", "--experimental-default-type=module", "-e", code, JS.as_uri()],
                         capture_output=True, text=True, check=True)
    return json.loads(aus.stdout)


def test_runden_python():
    for menge, einheit, soll in FAELLE:
        assert runden(menge, einheit) == pytest.approx(soll), (menge, einheit)


def test_runden_frontend_gleich():
    ist = _node(f"{json.dumps([f[:2] for f in FAELLE])}.map(([m, e]) => M.runden(m, e))")
    assert ist == pytest.approx([f[2] for f in FAELLE])


def test_unveraendert_bei_grundportionen():
    assert skalieren(0.5, "g", 1) == 0.5
    assert skalieren(1.1, "TL", 1) == 1.1
    assert skalieren(0.5, "g", 2) == 1


def test_zahl_de():
    werte = [0.5, 1.325, 1 / 3, 0.055, 0.0005, 500, 2 / 3]
    soll = ["0,5", "1,325", "0,33", "0,055", "0,0005", "500", "0,67"]
    assert [zahl_de(w) for w in werte] == soll
    assert _node(f"{json.dumps(werte)}.map((w) => M.zahlDe(w))") == soll
    assert zutat_zerlegen("1,325 kg Mehl") == (1.325, "kg", "Mehl")


def test_anzeige_pizzateig():
    ist = _node("""[[0.5,"g",1],[0.5,"g",1.5],[325,"ml",1],[325,"ml",1.5],[0.0005,"kg",1],[650,"ml",2.5],
      [0.5,"g",1,"us"],[1250,"g",1]].map(([menge, einheit, f, s]) => M.zutatText({ menge, einheit, name: "" }, f, s).menge)""")
    assert ist == ["0,5 g", "0,75 g", "325 ml", "488 ml", "0,5 g", "1,625 l", "0,5 g", "1,25 kg"]


def test_einkauf_aufrunden():
    ist = _node("""[[0.5,"g"],[7,"g"],[12,"g"],[325,"ml"],[1250,"g"]].map(([menge, einheit]) => {
      const g = M.einkaufRunden({ menge, einheit }, 1); return [g.menge, g.einheit, g.exakt]; })""")
    assert ist == [[0.5, "g", 0.5], [7, "g", 7], [20, "g", 12], [350, "ml", 325], [1.25, "kg", 1.25]]
