"""Import aus anderen Rezept-Apps (Release 2.0, CLAUDE.md 4.16).

Unterstützt die Export-Dateien von Mealie, Paprika, Tandoor, Nextcloud
Cookbook, Copy Me That und Plan to Eat sowie allgemeine schema.org-
Rezeptdateien (JSON). Alles wird in Entwürfe im Format von CLAUDE.md 3.3
umgewandelt (Zutaten zerlegt, Platzhalter gesetzt) und erst nach der
Vorschau gespeichert – Grundportionen müssen dort bestätigt werden.
"""

from __future__ import annotations

import base64
import csv
import gzip
import html
import io
import json
import re
import zipfile
from pathlib import PurePosixPath
from typing import Callable, Optional

from .importer import platzhalter_setzen, portionen_lesen, timer_erkennen, zutat_zerlegen

MAX_REZEPTE = 1000
MAX_DATEI = 300 * 1024 * 1024
BILD_ENDUNGEN = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}

# Bild speichern: (Bytes, MIME) → URL („api/dateien/…“) oder None
BildAblage = Callable[[bytes, str], Optional[str]]


class FremdFehler(ValueError):
    pass


# ---------------------------------------------------------------- gemeinsam

def web_bild(x) -> Optional[str]:
    """Bild-Adresse aus schema.org „image“ (Text, Liste oder ImageObject) –
    nur echte Web-Adressen; Mealie-Bild-IDs o. Ä. werden ignoriert."""
    if isinstance(x, list):
        return next((b for b in (web_bild(y) for y in x) if b), None)
    if isinstance(x, dict):
        return web_bild(x.get("url") or x.get("contentUrl"))
    if isinstance(x, str) and x.strip().startswith(("http://", "https://")):
        return x.strip()
    return None


def _text(x) -> str:
    if x is None:
        return ""
    if isinstance(x, (int, float)):
        return str(x)
    if isinstance(x, list):
        return ", ".join(_text(i) for i in x if _text(i))
    if isinstance(x, dict):
        return _text(x.get("name") or x.get("text") or "")
    t = re.sub(r"<br\s*/?>", "\n", str(x), flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return html.unescape(re.sub(r"[ \t]+", " ", t)).strip()


def _zahl(x) -> Optional[float]:
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None


def entwurf(titel: str, zutaten: list[str], schritte: list[tuple[str, str]], *, portionen="", beschreibung="",
            notizen="", tags=None, quelle_url=None, bild=None, app="") -> dict:
    """Zutatenzeilen + Schritte → Entwurf im Format von CLAUDE.md 3.3."""
    z_liste = []
    for zeile in zutaten:
        zeile = _text(zeile)
        if not zeile:
            continue
        menge, einheit, name = zutat_zerlegen(zeile)
        z_liste.append({"id": f"{len(z_liste) + 1:04d}", "menge": menge, "einheit": einheit, "name": name})
    texte = [t for _, t in schritte]
    texte = platzhalter_setzen(z_liste, texte)
    s_liste = []
    for i, ((titel_s, _), text) in enumerate(zip(schritte, texte), start=1):
        s = {"id": f"s{i}", "titel": (titel_s or f"Schritt {i}")[:60], "text": text}
        sek = timer_erkennen(text)
        if sek:
            s["timer_sekunden"] = sek
        s_liste.append(s)
    gp, einheit = portionen_lesen(_text(portionen))
    return {
        "titel": _text(titel)[:200] or "Ohne Titel", "beschreibung": _text(beschreibung)[:500], "notizen": _text(notizen),
        "grund_portionen": gp, "portionen_einheit": einheit, "portionen_bestaetigt": False,
        "portionen_quelle": _text(portionen), "bild": bild, "quelle_url": quelle_url or None,
        "tags": [t for t in (tags or []) if t][:20], "zutaten": z_liste, "schritte": s_liste, "quelle_app": app,
    }


def _schritte_aus_text(text: str) -> list[tuple[str, str]]:
    teile = [t.strip(" -•\t") for t in re.split(r"\n\s*\n|\n", _text(text) if "<" in str(text) else str(text or ""))]
    teile = [re.sub(r"^\d+[.)]\s*", "", t) for t in teile if t.strip(" -•\t")]
    return [("", t) for t in teile]


def _tags(x) -> list[str]:
    if not x:
        return []
    if isinstance(x, str):
        return [t.strip() for t in x.split(",") if t.strip()]
    return [_text(t) for t in x if _text(t)]


# ---------------------------------------------------------------- schema.org / Mealie / Nextcloud

def _schema_schritte(anl) -> list[tuple[str, str]]:
    erg: list[tuple[str, str]] = []
    if isinstance(anl, str):
        return _schritte_aus_text(anl)
    for s in anl or []:
        if isinstance(s, str):
            erg.append(("", _text(s)))
        elif isinstance(s, dict):
            if s.get("@type") == "HowToSection" or "itemListElement" in s:
                erg += _schema_schritte(s.get("itemListElement"))
            else:
                erg.append((_text(s.get("title") or s.get("name") or "")[:60] if s.get("title") else "", _text(s.get("text") or s.get("name"))))
    return [(t, x) for t, x in erg if x]


def _mealie_zutat(z) -> str:
    if isinstance(z, str):
        return z
    if z.get("originalText"):
        return z["originalText"]
    if z.get("display"):
        return z["display"]
    teile = []
    menge = z.get("quantity")
    if menge:
        teile.append(str(menge).rstrip("0").rstrip(".") if isinstance(menge, float) else str(menge))
    for k in ("unit", "food"):
        v = z.get(k)
        if isinstance(v, dict):
            v = v.get("abbreviation") if k == "unit" and v.get("abbreviation") else v.get("name")
        if v:
            teile.append(str(v))
    note = z.get("note")
    text = " ".join(teile)
    return f"{text}, {note}" if text and note else text or note or ""


def aus_schema(d: dict, bild: Optional[str] = None, app: str = "") -> dict:
    zutaten = [_mealie_zutat(z) for z in (d.get("recipeIngredient") or d.get("recipe_ingredient") or d.get("ingredients") or [])]
    if isinstance(d.get("recipeIngredient"), str):
        zutaten = d["recipeIngredient"].splitlines()
    notizen = d.get("notes") or d.get("comment") or ""
    if isinstance(notizen, list):
        notizen = "\n".join(f"{_text(n.get('title'))}: {_text(n.get('text'))}".strip(": ") if isinstance(n, dict) else _text(n) for n in notizen)
    tags = _tags(d.get("keywords")) + _tags(d.get("tags")) + _tags(d.get("recipeCategory"))
    url = d.get("url") or d.get("orgURL") or d.get("org_url") or d.get("source")
    return entwurf(d.get("name") or d.get("title") or "", zutaten, _schema_schritte(d.get("recipeInstructions") or d.get("recipe_instructions")),
                   portionen=d.get("recipeYield") or d.get("recipe_yield") or d.get("recipeServings") or d.get("servings") or "",
                   beschreibung=d.get("description") or "", notizen=notizen, tags=tags,
                   quelle_url=url if isinstance(url, str) and url.startswith("http") else None,
                   bild=bild or web_bild(d.get("image")), app=app)


def ist_schema(d) -> bool:
    return isinstance(d, dict) and (("recipeIngredient" in d or "recipe_ingredient" in d) or d.get("@type") == "Recipe")


# ---------------------------------------------------------------- Tandoor

def ist_tandoor(d) -> bool:
    return isinstance(d, dict) and isinstance(d.get("steps"), list) and "name" in d


def aus_tandoor(d: dict, bild: Optional[str] = None) -> dict:
    zutaten, schritte = [], []
    for s in d.get("steps") or []:
        for z in s.get("ingredients") or []:
            if z.get("is_header"):
                continue
            teile = []
            if z.get("amount") and not z.get("no_amount"):
                teile.append(f"{z['amount']:g}" if isinstance(z["amount"], (int, float)) else str(z["amount"]))
            if isinstance(z.get("unit"), dict) and z["unit"].get("name"):
                teile.append(z["unit"]["name"])
            if isinstance(z.get("food"), dict) and z["food"].get("name"):
                teile.append(z["food"]["name"])
            zeile = " ".join(teile)
            if z.get("note"):
                zeile += f", {z['note']}"
            if zeile:
                zutaten.append(zeile)
        if _text(s.get("instruction")):
            schritte.append((_text(s.get("name")), _text(s.get("instruction"))))
    return entwurf(d.get("name", ""), zutaten, schritte, portionen=d.get("servings") or "",
                   beschreibung=d.get("description") or "", tags=_tags(d.get("keywords")),
                   quelle_url=d.get("source_url"), bild=bild, app="Tandoor")


# ---------------------------------------------------------------- Paprika

def aus_paprika(d: dict, ablage: BildAblage) -> dict:
    bild = None
    if d.get("photo_data"):
        try:
            bild = ablage(base64.b64decode(d["photo_data"]), "image/jpeg")
        except ValueError:
            bild = None
    zutaten = [z for z in str(d.get("ingredients") or "").splitlines() if z.strip()]
    return entwurf(d.get("name", ""), zutaten, _schritte_aus_text(d.get("directions") or ""),
                   portionen=d.get("servings") or "", beschreibung=d.get("description") or "",
                   notizen=d.get("notes") or "", tags=_tags(d.get("categories")), quelle_url=d.get("source_url"),
                   bild=bild or web_bild(d.get("image_url")), app="Paprika")


def _paprika_datei(roh: bytes) -> dict:
    try:
        return json.loads(gzip.decompress(roh))
    except (OSError, EOFError):
        return json.loads(roh)


# ---------------------------------------------------------------- Copy Me That (HTML)

def _klasse(block: str, name: str) -> list[str]:
    muster = rf'<(\w+)[^>]*(?:class|id)="[^"]*\b{name}\b[^"]*"[^>]*>(.*?)</\1>'
    return [_text(m.group(2)) for m in re.finditer(muster, block, re.S | re.I)]


def aus_copymethat(text: str, bilder: dict[str, tuple[bytes, str]], ablage: BildAblage) -> list[dict]:
    bloecke = re.split(r'<div[^>]*class="recipe"[^>]*>', text)[1:] or [text]
    erg = []
    for b in bloecke:
        titel = (_klasse(b, "name") or _klasse(b, "recipeName") or [""])[0]
        if not titel:
            continue
        zutaten = _klasse(b, "recipeIngredient")
        schritte = [("", s) for s in _klasse(b, "instruction") if s]
        notizen = "\n".join(_klasse(b, "recipeNote"))
        portionen = (_klasse(b, "recipeYield") or [""])[0]
        url = re.search(r'id="original_link"[^>]*href="([^"]+)"', b) or re.search(r'href="(https?://[^"]+)"[^>]*id="original_link"', b)
        bild = None
        m = re.search(r'<img[^>]*class="[^"]*recipeImage[^"]*"[^>]*src="([^"]+)"', b) or re.search(r'<img[^>]*src="([^"]+)"', b)
        if m:
            name = PurePosixPath(html.unescape(m.group(1))).name
            if name in bilder:
                bild = ablage(*bilder[name])
        erg.append(entwurf(titel, zutaten, schritte, portionen=portionen, notizen=notizen,
                           beschreibung=(_klasse(b, "description") or [""])[0],
                           quelle_url=html.unescape(url.group(1)) if url else None, bild=bild, app="Copy Me That"))
    return erg


# ---------------------------------------------------------------- Plan to Eat (CSV)

def aus_plantoeat(text: str) -> list[dict]:
    leser = csv.DictReader(io.StringIO(text))
    erg = []
    for zeile in leser:
        z = {k.strip().lower(): (v or "") for k, v in zeile.items() if k}
        titel = z.get("title") or z.get("name")
        if not titel:
            continue
        erg.append(entwurf(titel, z.get("ingredients", "").splitlines(), _schritte_aus_text(z.get("directions", "")),
                           portionen=z.get("servings") or z.get("yield") or "", beschreibung=z.get("description", ""),
                           notizen=z.get("notes", ""), tags=_tags(z.get("tags", "")),
                           quelle_url=z.get("original url") or z.get("source url") or z.get("url") or None,
                           bild=web_bild(z.get("photo url") or z.get("image url") or z.get("photo") or z.get("image")),
                           app="Plan to Eat"))
    return erg


# ---------------------------------------------------------------- Mealie-Sicherung (database.json)

def aus_mealie_db(db: dict) -> list[dict]:
    einheiten = {u["id"]: u.get("abbreviation") or u.get("name") for u in db.get("ingredient_units", [])}
    lebensmittel = {f["id"]: f.get("name") for f in db.get("ingredient_foods", [])}
    zutaten: dict = {}
    for z in sorted(db.get("recipes_ingredients", []), key=lambda x: x.get("position") or 0):
        if z.get("original_text"):
            zeile = z["original_text"]
        else:
            teile = [f"{z['quantity']:g}" if isinstance(z.get("quantity"), (int, float)) and z["quantity"] else "",
                     einheiten.get(z.get("unit_id"), "") or "", lebensmittel.get(z.get("food_id"), "") or ""]
            zeile = " ".join(t for t in teile if t)
            if z.get("note"):
                zeile = f"{zeile}, {z['note']}" if zeile else z["note"]
        zutaten.setdefault(z.get("recipe_id"), []).append(zeile)
    schritte: dict = {}
    for s in sorted(db.get("recipe_instructions", []), key=lambda x: x.get("position") or 0):
        schritte.setdefault(s.get("recipe_id"), []).append((s.get("title") or "", _text(s.get("text"))))
    notizen: dict = {}
    for n in db.get("notes", []):
        notizen.setdefault(n.get("recipe_id"), []).append(f"{n.get('title') or ''}: {n.get('text') or ''}".strip(": "))
    erg = []
    for r in db.get("recipes", []):
        erg.append(entwurf(r.get("name", ""), zutaten.get(r["id"], []), schritte.get(r["id"], []),
                           portionen=r.get("recipe_yield") or r.get("recipe_servings") or "",
                           beschreibung=r.get("description") or "", notizen="\n".join(notizen.get(r["id"], [])),
                           quelle_url=r.get("org_url"), app="Mealie"))
    return erg


# ---------------------------------------------------------------- Einstieg

def _aus_json(d, bild: Optional[str], app_hinweis: str = "") -> list[dict]:
    if isinstance(d, list):
        erg = []
        for x in d:
            erg += _aus_json(x, None, app_hinweis)
        return erg
    if isinstance(d, dict) and "@graph" in d:
        return _aus_json([x for x in d["@graph"] if isinstance(x, dict) and x.get("@type") == "Recipe"], bild, app_hinweis)
    if ist_tandoor(d):
        return [aus_tandoor(d, bild)]
    if ist_schema(d):
        app = app_hinweis or ("Mealie" if "slug" in d or "recipe_ingredient" in d else "schema.org")
        return [aus_schema(d, bild, app)]
    if isinstance(d, dict) and {"ingredients", "directions"} <= set(d):
        return [aus_paprika(d, lambda *_: None)]
    if isinstance(d, dict) and "recipes" in d and "recipes_ingredients" in d:
        return aus_mealie_db(d)
    return []


def lesen(inhalt: bytes, dateiname: str, ablage: BildAblage) -> dict:
    """Erkennt das Format und liefert {quelle, entwuerfe, hinweise}."""
    if len(inhalt) > MAX_DATEI:
        raise FremdFehler("Die Datei ist zu groß (höchstens 300 MB).")
    name = (dateiname or "").lower()
    entwuerfe: list[dict] = []
    if zipfile.is_zipfile(io.BytesIO(inhalt)):
        entwuerfe = _zip(zipfile.ZipFile(io.BytesIO(inhalt)), ablage, name)
    elif name.endswith(".paprikarecipe"):
        entwuerfe = [aus_paprika(_paprika_datei(inhalt), ablage)]
    elif name.endswith(".csv"):
        entwuerfe = aus_plantoeat(inhalt.decode("utf-8-sig", errors="replace"))
    elif name.endswith((".html", ".htm")):
        entwuerfe = aus_copymethat(inhalt.decode("utf-8", errors="replace"), {}, ablage)
    else:
        try:
            entwuerfe = _aus_json(json.loads(inhalt.decode("utf-8-sig")), None)
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise FremdFehler("Dieses Dateiformat wird nicht erkannt.") from e
    entwuerfe = [e for e in entwuerfe if e["titel"] and (e["zutaten"] or e["schritte"])][:MAX_REZEPTE]
    if not entwuerfe:
        raise FremdFehler("In der Datei wurden keine Rezepte gefunden.")
    apps = sorted({e.get("quelle_app") or "?" for e in entwuerfe})
    return {"quelle": ", ".join(apps), "entwuerfe": entwuerfe}


def _zip(z: zipfile.ZipFile, ablage: BildAblage, name: str) -> list[dict]:
    namen = [n for n in z.namelist() if not n.endswith("/") and "__MACOSX" not in n]
    if sum(i.file_size for i in z.infolist()) > MAX_DATEI * 3:
        raise FremdFehler("Das Archiv ist zu groß.")

    def bild_in(ordner: str) -> Optional[str]:
        kandidaten = [n for n in namen if str(PurePosixPath(n).parent).startswith(ordner) and PurePosixPath(n).suffix.lower() in BILD_ENDUNGEN]
        kandidaten.sort(key=lambda n: (("full" not in n and "original" not in n and "image" not in n), len(n)))
        for n in kandidaten:
            try:
                return ablage(z.read(n), BILD_ENDUNGEN[PurePosixPath(n).suffix.lower()])
            except Exception:  # noqa: BLE001 – kaputtes Bild: ohne Bild weiter
                continue
        return None

    erg: list[dict] = []
    # Paprika: .paprikarecipes = ZIP aus gzip-JSON-Dateien
    paprika = [n for n in namen if n.lower().endswith(".paprikarecipe")]
    if paprika:
        return [aus_paprika(_paprika_datei(z.read(n)), ablage) for n in paprika[:MAX_REZEPTE]]
    # Mealie-Sicherung
    if "database.json" in [PurePosixPath(n).name for n in namen]:
        n = next(n for n in namen if PurePosixPath(n).name == "database.json")
        return aus_mealie_db(json.loads(z.read(n)))
    # Copy Me That: HTML + images/
    htmls = [n for n in namen if n.lower().endswith((".html", ".htm"))]
    if htmls and not any(n.lower().endswith(".json") for n in namen):
        bilder = {PurePosixPath(n).name: (z.read(n), BILD_ENDUNGEN[PurePosixPath(n).suffix.lower()])
                  for n in namen if PurePosixPath(n).suffix.lower() in BILD_ENDUNGEN}
        for h in htmls:
            erg += aus_copymethat(z.read(h).decode("utf-8", errors="replace"), bilder, ablage)
        return erg
    # Tandoor: ZIP voller ZIPs (je Rezept recipe.json + Bild)
    innere = [n for n in namen if n.lower().endswith(".zip")]
    for n in innere[:MAX_REZEPTE]:
        try:
            erg += _zip(zipfile.ZipFile(io.BytesIO(z.read(n))), ablage, n)
        except zipfile.BadZipFile:
            continue
    # JSON-Dateien (Nextcloud Cookbook: Ordner/recipe.json + full.jpg; Mealie: recipes/<slug>/<slug>.json)
    for n in namen:
        if not n.lower().endswith(".json"):
            continue
        try:
            d = json.loads(z.read(n).decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        ordner = str(PurePosixPath(n).parent)
        hinweis = "Nextcloud Cookbook" if PurePosixPath(n).name == "recipe.json" and not ist_tandoor(d) else ""
        bild = bild_in(ordner) if ordner not in (".", "") else (bild_in("") if len(namen) <= 3 else None)
        erg += _aus_json(d, bild, hinweis)
        if len(erg) >= MAX_REZEPTE:
            break
    return erg
