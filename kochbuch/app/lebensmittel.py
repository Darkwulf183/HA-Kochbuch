"""Lebensmittel-Datenbank (Release 2.0, CLAUDE.md 4.10).

Jede Zutat eines Rezepts ist in Menge, Einheit und Lebensmittel zerlegt. Das
Lebensmittel trägt Nährwerte (je 100 g), Allergene (14 EU-Hauptallergene),
Histamin-Einstufung, Stückgewicht, Dichte und die Abteilung für die
Einkaufsliste. Grundlage ist eine eigene Zusammenstellung gerundeter
Durchschnittswerte (seed/lebensmittel.tsv); eigene Lebensmittel und
Änderungen speichert der Nutzer in derselben Tabelle (eigen = 1).

Zutaten verweisen über den stabilen Schlüssel (z. B. „zwiebel“) auf das
Lebensmittel – so bleiben .granny-Dateien und Sicherungen zwischen
Installationen austauschbar.
"""

from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

SEED = Path(__file__).parent / "seed" / "lebensmittel.tsv"

NAEHRSTOFFE = ("kcal", "eiweiss", "kh", "zucker", "fett", "ges_fett", "ballaststoffe", "salz")

ALLERGENE = {
    "gluten": "Glutenhaltiges Getreide",
    "krebs": "Krebstiere",
    "ei": "Eier",
    "fisch": "Fisch",
    "erdnuss": "Erdnüsse",
    "soja": "Soja",
    "milch": "Milch (inkl. Laktose)",
    "nuss": "Schalenfrüchte (Nüsse)",
    "sellerie": "Sellerie",
    "senf": "Senf",
    "sesam": "Sesam",
    "sulfit": "Schwefeldioxid und Sulfite",
    "lupine": "Lupinen",
    "weichtiere": "Weichtiere",
}

ABTEILUNGEN = {
    "obst_gemuese": "Obst & Gemüse",
    "brot": "Brot & Backwaren",
    "fleisch_fisch": "Fleisch & Fisch",
    "kuehlregal": "Kühlregal (Milch, Käse, Eier)",
    "trocken": "Nudeln, Reis, Mehl & Backzutaten",
    "konserven": "Konserven, Soßen & Würzpasten",
    "gewuerze": "Gewürze",
    "oele": "Öl & Essig",
    "suesses": "Süßes",
    "getraenke": "Getränke",
    "tiefkuehl": "Tiefkühl",
    "sonstiges": "Sonstiges",
}

GRUPPEN = {
    "rind": "Rind", "schwein": "Schwein", "gefluegel": "Geflügel", "lamm": "Lamm",
    "fisch": "Fisch", "meeresfruechte": "Meeresfrüchte", "gemuese": "Gemüse",
    "kartoffel": "Kartoffeln", "huelsen": "Hülsenfrüchte", "ei": "Eier", "tofu": "Tofu",
    "pilze": "Pilze", "reis": "Reis & Getreide", "nudeln": "Nudeln",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS lebensmittel (
    schluessel TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    synonyme TEXT NOT NULL DEFAULT '[]',
    abteilung TEXT NOT NULL DEFAULT 'sonstiges',
    naehrwerte TEXT NOT NULL DEFAULT '{}',
    allergene TEXT NOT NULL DEFAULT '[]',
    histamin INTEGER NOT NULL DEFAULT 0,
    stueck_g REAL,
    dichte REAL NOT NULL DEFAULT 1,
    merkmale TEXT NOT NULL DEFAULT '',
    gruppe TEXT NOT NULL DEFAULT '',
    eigen INTEGER NOT NULL DEFAULT 0,
    geaendert TEXT NOT NULL
);
"""


class Lebensmittel(BaseModel):
    schluessel: str = Field(default="", pattern=r"^[a-z0-9_\-]*$", max_length=60)
    name: str = Field(min_length=1, max_length=80)
    synonyme: list[str] = []
    abteilung: str = "sonstiges"
    naehrwerte: dict[str, float] = {}
    allergene: list[str] = []
    histamin: int = Field(default=0, ge=0, le=2)
    stueck_g: Optional[float] = Field(default=None, gt=0)
    dichte: float = Field(default=1.0, gt=0, le=3)
    merkmale: str = ""   # G = Gewürz/Kraut, O = Obst/Gemüse/Hülsenfrucht, L = Laktose
    gruppe: str = ""
    eigen: bool = False

    @property
    def gewuerz(self) -> bool:
        return "G" in self.merkmale

    @property
    def laktose(self) -> bool:
        return "L" in self.merkmale

    @property
    def obst_gemuese(self) -> bool:
        return "O" in self.merkmale


def _jetzt() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slug(text: str) -> str:
    t = text.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:50] or "lebensmittel"


def seed_lesen(pfad: Path = SEED) -> list[Lebensmittel]:
    liste = []
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        if not zeile.strip() or zeile.startswith("#"):
            continue
        s = zeile.split("\t")
        werte = dict(zip(NAEHRSTOFFE, (float(x) for x in s[4:12])))
        liste.append(Lebensmittel(
            schluessel=s[0], name=s[1], synonyme=[x for x in s[2].split("|") if x],
            abteilung=s[3], naehrwerte=werte, allergene=[x for x in s[12].split(",") if x],
            histamin=int(s[13] or 0), stueck_g=float(s[14]) if s[14] else None,
            dichte=float(s[15] or 1), merkmale=s[16], gruppe=s[17].strip(),
        ))
    return liste


# ---------------------------------------------------------------- Zuordnung

ZUSATZ = re.compile(r"\b(optional|nach (?:geschmack|belieben)|zum (?:bestreuen|garnieren|braten|anbraten|servieren)|etwas|"
                    r"frisch(?:e|er|es)?|gehackt(?:e|er|es)?|gerieben(?:e|er|es)?|gewürfelt(?:e|er|es)?|fein(?:e|er|es)?|grob(?:e|er|es)?|"
                    r"gemahlen(?:e|er|es)?|getrocknet(?:e|er|es)?|gerebelt(?:e|er|es)?|zerstoßen(?:e|er|es)?|ganz(?:e|er|es)?|"
                    r"geschält(?:e|er|es)?|geschnitten(?:e|er|es)?|abgetropft(?:e|er|es)?|zimmerwarm(?:e|er|es)?|"
                    r"eingelegt(?:e|er|es)?|geröstet(?:e|er|es)?|entsteint(?:e|er|es)?|ohne stein|aus der (?:mühle|dose|tube|packung)|aus dem glas|"
                    r"in (?:scheiben|würfeln|streifen|ringen))\b")


def norm(text: str) -> str:
    t = text.lower().replace("–", "-")
    # Schreibvarianten vereinheitlichen: „Chilli“ → „chili“, „Chili-Flocken“ → „chiliflocken“
    t = t.replace("chilli", "chili")
    t = re.sub(r"(?<=[a-zäöüß])-(?=[a-zäöüß])", "", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip(" ,.;:-")


def _varianten(wort: str) -> list[str]:
    """Einfache Einzahl/Mehrzahl-Formen: Zwiebeln → Zwiebel, Tomaten → Tomate."""
    v = [wort]
    for endung in ("en", "n", "e", "s", "er"):
        if wort.endswith(endung) and len(wort) - len(endung) >= 3:
            v.append(wort[: -len(endung)])
    v += [wort + "n", wort + "en", wort + "e"]
    return v


def kandidaten(name: str) -> list[str]:
    """Aus „Pul Biber (Chiliflocken), optional“ die Suchbegriffe ableiten."""
    roh = norm(name)
    k = [roh]
    ohne_klammer = norm(re.sub(r"\([^)]*\)", " ", roh))
    k.append(ohne_klammer)
    vor_komma = norm(ohne_klammer.split(",")[0])
    k.append(vor_komma)
    k += [norm(x) for x in re.findall(r"\(([^)]*)\)", roh)]
    for t in list(k):
        if " oder " in t:
            k.append(norm(t.split(" oder ")[0]))
    for t in list(k):
        k.append(norm(ZUSATZ.sub(" ", t)))
    # Mengenwörter am Anfang („Dose Tomaten“, „Bund Petersilie“)
    for t in list(k):
        t = re.sub(r"^\d+(?:[.,/]\d+)?\s+", "", t)  # „1 Glas Kirschen“
        m = re.match(r"^(dosen?|becher|gläser|glas|packung(?:en)?|päckchen|pck\.?|pk\.?|bund|beutel|tüten?|stücke?|scheiben?|zweige?|"
                     r"handvoll|würfel|tassen?|stangen?|knollen?|köpfe?|kopf|flaschen?|konserven?|netz|schalen?|kugeln?|"
                     r"prisen?|msp\.?|messerspitzen?|spritzer|schuss|tropfen|blätter|blatt|zehen?|el|tl|ess?löffel|teelöffel)\s+(.*)$", t)
        if m:
            k.append(norm(m.group(2)))
    sauber = []
    for t in k:
        if t and t not in sauber:
            sauber.append(t)
    return sauber


@dataclass
class Index:
    exakt: dict[str, str] = field(default_factory=dict)        # Name/Synonym → Schlüssel
    woerter: list[tuple[str, str]] = field(default_factory=list)  # (Name, Schlüssel), längste zuerst

    @classmethod
    def bauen(cls, liste: list[Lebensmittel]) -> "Index":
        ix = cls()
        # eigene Lebensmittel zuletzt eintragen, damit sie Vorrang haben
        for lm in sorted(liste, key=lambda x: x.eigen):
            for n in [lm.name, *lm.synonyme]:
                n = norm(n)
                if not n:
                    continue
                ix.exakt[n] = lm.schluessel
                for v in _varianten(n) if " " not in n else []:
                    ix.exakt.setdefault(v, lm.schluessel)
        ix.woerter = sorted({(n, s) for n, s in ix.exakt.items() if len(n) >= 3}, key=lambda x: -len(x[0]))
        return ix

    def finden(self, name: str) -> tuple[Optional[str], bool]:
        """→ (Schlüssel, sicher). Sicher = genauer Treffer auf Name oder Synonym."""
        kand = kandidaten(name)
        for k in kand:
            if k in self.exakt:
                return self.exakt[k], True
            for v in _varianten(k) if " " not in k else []:
                if v in self.exakt:
                    return self.exakt[v], True
        # Wortweise: „Rinderhack vom Metzger“ → Rinderhack; zusammengesetzte
        # Wörter: „Bio-Zitrone“, „Weizenvollkornmehl“ → Endung passt.
        for k in kand:
            woerter = re.findall(r"[\wäöüß'-]+", k)
            for n, s in self.woerter:
                if " " in n:
                    if re.search(rf"(?<![\wäöüß]){re.escape(n)}(?![\wäöüß])", k):
                        return s, False
                    continue
                for w in woerter:
                    if w == n or (len(n) >= 4 and w.endswith(n) and len(w) - len(n) >= 2):
                        return s, False
        return None, False


# ---------------------------------------------------------------- Speicher

class LebensmittelSpeicher:
    def __init__(self, con: sqlite3.Connection):
        self.con = con
        con.executescript(SCHEMA)
        self._seed_einspielen()
        self._cache: Optional[dict[str, Lebensmittel]] = None
        self._index: Optional[Index] = None

    def _seed_einspielen(self) -> None:
        vorhanden = {r[0]: r[1] for r in self.con.execute("SELECT schluessel, eigen FROM lebensmittel")}
        for lm in seed_lesen():
            if lm.schluessel in vorhanden and vorhanden[lm.schluessel]:
                continue  # vom Nutzer geändert → bleibt
            self._schreiben(lm, eigen=False)
        self.con.commit()

    def _schreiben(self, lm: Lebensmittel, eigen: bool) -> None:
        self.con.execute(
            """INSERT INTO lebensmittel (schluessel, name, synonyme, abteilung, naehrwerte, allergene, histamin,
                   stueck_g, dichte, merkmale, gruppe, eigen, geaendert)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(schluessel) DO UPDATE SET name=excluded.name, synonyme=excluded.synonyme,
                   abteilung=excluded.abteilung, naehrwerte=excluded.naehrwerte, allergene=excluded.allergene,
                   histamin=excluded.histamin, stueck_g=excluded.stueck_g, dichte=excluded.dichte,
                   merkmale=excluded.merkmale, gruppe=excluded.gruppe, eigen=excluded.eigen, geaendert=excluded.geaendert""",
            (lm.schluessel, lm.name, json.dumps(lm.synonyme, ensure_ascii=False), lm.abteilung,
             json.dumps(lm.naehrwerte), json.dumps(lm.allergene), lm.histamin, lm.stueck_g, lm.dichte,
             lm.merkmale, lm.gruppe, int(eigen), _jetzt()))

    def _ungueltig(self) -> None:
        self._cache = None
        self._index = None

    def alle(self) -> dict[str, Lebensmittel]:
        if self._cache is None:
            self._cache = {}
            for r in self.con.execute("SELECT * FROM lebensmittel ORDER BY name COLLATE NOCASE"):
                d = dict(r)
                for f in ("synonyme", "naehrwerte", "allergene"):
                    d[f] = json.loads(d[f])
                d["eigen"] = bool(d["eigen"])
                d.pop("geaendert", None)
                self._cache[d["schluessel"]] = Lebensmittel(**d)
        return self._cache

    def holen(self, schluessel: Optional[str]) -> Optional[Lebensmittel]:
        return self.alle().get(schluessel) if schluessel else None

    def index(self) -> Index:
        if self._index is None:
            self._index = Index.bauen(list(self.alle().values()))
        return self._index

    def zuordnen(self, name: str) -> tuple[Optional[str], bool]:
        return self.index().finden(name)

    def speichern(self, lm: Lebensmittel) -> Lebensmittel:
        if not lm.schluessel:
            basis = "eigen_" + slug(lm.name)
            lm.schluessel, i = basis, 2
            while lm.schluessel in self.alle():
                lm.schluessel = f"{basis}_{i}"
                i += 1
        lm.allergene = [a for a in lm.allergene if a in ALLERGENE]
        if lm.abteilung not in ABTEILUNGEN:
            lm.abteilung = "sonstiges"
        lm.naehrwerte = {k: max(0.0, float(v)) for k, v in lm.naehrwerte.items() if k in NAEHRSTOFFE}
        self._schreiben(lm, eigen=True)
        self.con.commit()
        self._ungueltig()
        return self.alle()[lm.schluessel]

    def loeschen(self, schluessel: str) -> bool:
        """Nur eigene Lebensmittel löschen; ein geändertes Grundlebensmittel
        wird auf den Auslieferungszustand zurückgesetzt."""
        row = self.con.execute("SELECT eigen FROM lebensmittel WHERE schluessel=?", (schluessel,)).fetchone()
        if not row:
            return False
        seed = {x.schluessel: x for x in seed_lesen()}
        if schluessel in seed:
            self._schreiben(seed[schluessel], eigen=False)
        else:
            self.con.execute("DELETE FROM lebensmittel WHERE schluessel=?", (schluessel,))
        self.con.commit()
        self._ungueltig()
        return True

    def eigene(self) -> list[dict]:
        return [lm.model_dump() for lm in self.alle().values() if lm.eigen]


# ---------------------------------------------------------------- Mengen → Gramm

EINHEIT_ML = {"ml": 1, "l": 1000, "TL": 5, "EL": 15, "Tasse": 240, "fl oz": 29.57}
EINHEIT_G = {"g": 1, "kg": 1000, "oz": 28.35, "lb": 453.6, "Prise": 0.4}
BEHAELTER = [  # Menge ohne Einheit, Mengenwort im Namen
    (r"^(dosen?)\b", 400), (r"^(kleine dosen?)\b", 200), (r"^(becher)\b", 200), (r"^(gläser|glas)\b", 350),
    (r"^(bund)\b", 40), (r"^(handvoll)\b", 30), (r"^(scheiben?)\b", 25), (r"^(zweige?)\b", 1),
    (r"^(stangen?)\b", None), (r"^(beutel|tüten?)\b", 125), (r"^(packung(?:en)?|päckchen|pck\.?|pk\.?)\b", None),
]


def gramm(menge: Optional[float], einheit: Optional[str], name: str, lm: Optional[Lebensmittel]) -> Optional[float]:
    """Menge einer Zutat in Gramm (Näherung) oder None, wenn nicht berechenbar."""
    if menge is None:
        return None
    if einheit in EINHEIT_G:
        return menge * EINHEIT_G[einheit]
    dichte = lm.dichte if lm else 1.0
    if einheit in EINHEIT_ML:
        return menge * EINHEIT_ML[einheit] * dichte
    n = norm(name)
    for muster, g in BEHAELTER:
        if re.match(muster, n):
            if g is None:
                g = lm.stueck_g if lm and lm.stueck_g else 250
            return menge * g
    if lm and lm.stueck_g:
        return menge * lm.stueck_g
    return None


def zutaten_zuordnen(zutaten: list, speicher: LebensmittelSpeicher) -> int:
    """Zutaten ohne Zuordnung (lebensmittel = None) automatisch zuordnen.
    Unsichere Treffer und fehlende Zuordnungen werden zum Prüfen markiert.
    Funktioniert mit Zutat-Objekten und mit dicts. → Anzahl „zu prüfen“."""
    zu_pruefen = 0
    for z in zutaten:
        ist_dict = isinstance(z, dict)
        get = (lambda k, z=z: z.get(k)) if ist_dict else (lambda k, z=z: getattr(z, k, None))

        def setzen(k, v, z=z, ist_dict=ist_dict):
            if ist_dict:
                z[k] = v
            else:
                setattr(z, k, v)

        if get("rezept_id"):
            setzen("pruefen", False)
            continue
        lm = get("lebensmittel")
        if lm is not None and (lm == "" or speicher.holen(lm)):
            if get("pruefen"):
                zu_pruefen += 1
            continue
        schluessel, sicher = speicher.zuordnen(get("name") or "")
        setzen("lebensmittel", schluessel)
        setzen("pruefen", not (schluessel and sicher))
        if not (schluessel and sicher):
            zu_pruefen += 1
    return zu_pruefen
