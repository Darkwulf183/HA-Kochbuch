# HA-Kochbuch

Eigene Rezept- und Kochmodus-App für Home Assistant. Die vollständige
Spezifikation steht in [CLAUDE.md](CLAUDE.md), das optische Vorbild in
[`docs/vorbild/`](docs/vorbild).

**Stand: Ausbaustufe 1 (Grundgerüst)**

- Rezepte anlegen, ansehen, bearbeiten, löschen
- Rezept-Übersicht nach Vorbild der Claude-Rezeptkarte (Desktop-Ansicht):
  Portionen-Regler, Umschalter metrisch/US, Zutaten und Schritte mit
  eingebetteten, live umgerechneten Mengen, Timer-Anzeige, Notizen,
  Teilen/Drucken/Kopieren
- Grundportionen als Pflichtfeld (erstes Feld nach dem Titel), getrennte
  Aktionen „Grundportionen korrigieren“ und „Rezept auf neue Grundmenge
  umrechnen“ mit Vorher/Nachher-Vorschau
- Import aus Links (schema.org/Recipe): Zutaten werden in Menge/Einheit/Name
  zerlegt, Platzhalter `{0001}` in die Schritte gesetzt, Timer aus
  Zeitangaben vorgeschlagen; die erkannte Portionenzahl muss vor dem
  Speichern bestätigt werden
- İzmir Köfte (CLAUDE.md 3.3) wird beim ersten Start als Testrezept angelegt
- PWA: auf dem iPhone/Tablet über „Zum Home-Bildschirm“ installierbar;
  relative Pfade, damit die App später auch hinter HA-Ingress läuft

Noch nicht enthalten (folgende Stufen): Kochmodus, HA-Timer, Einkaufsfenster,
Kochzeiten-Aufzeichnung (Stufe 2), KI-Import aus Foto/PDF/Handschrift (Stufe 3).

## Starten

### Mit Docker (z. B. Unraid)

```bash
docker compose up -d --build
```

Dann im Browser `http://<server>:8099` öffnen. Die Datenbank liegt in `./daten`.

### Lokal zum Entwickeln

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8099
pytest
```

Umgebungsvariablen:

| Variable | Standard | Bedeutung |
|---|---|---|
| `KOCHBUCH_DATEN` | `daten` | Ordner für die SQLite-Datenbank |
| `KOCHBUCH_TESTREZEPT` | `1` | Köfte-Testrezept bei leerer Datenbank anlegen |

## Aufbau

```
app/
  main.py       FastAPI: REST-API unter /api, liefert das Frontend aus
  models.py     Datenmodell (CLAUDE.md Abschnitt 5) mit Prüfregeln
  db.py         SQLite-Speicher
  importer.py   Link-Import (recipe-scrapers) und Zutaten-Zerlegung
  mengen.py     Skalieren und Runden (Abschnitt 4.6)
  seed/         Testrezept
  static/       PWA (Vanilla JS, kein Build-Schritt)
tests/          pytest
```
