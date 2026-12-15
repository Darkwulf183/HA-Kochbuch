# Granny's Kitchen Box

Eigene Rezept- und Kochmodus-App für Home Assistant. Die vollständige
Spezifikation steht in [CLAUDE.md](CLAUDE.md), Beispiel-Screenshots des
Vorbilds in [`docs/vorbild/`](docs/vorbild).

**Stand: Ausbaustufen 1–5 umgesetzt** (Grundgerüst, Kochmodus, KI-Import, Organisation, Feinschliff)

## Was die App kann

**Rezepte**
- Anlegen, ansehen, bearbeiten, löschen; Übersicht nach Vorbild der
  Claude-Rezeptkarte: Portionen-Regler, metrisch/US, Mengen live in Zutaten
  und Schritttexten, Timer-Chips, Notizen
- Grundportionen als Pflichtfeld, „korrigieren“ und „umrechnen“ getrennt
- Rezeptbild: eigenes Foto hochladen oder Bild aus dem Netz (Adresse
  einfügen, beim Link-Import automatisch). Web-Bilder werden einmal lokal
  gespeichert und immer mit Quellenangabe gezeigt und gedruckt
- **Druckansicht**: hell, mit Bild, Zutaten und Schritte in zwei Spalten,
  Notizen-Kasten, Quellenangabe – im Browser einfach „Drucken“ oder als PDF
- **Hell oder Dunkel**: im Add-on automatisch wie das Home-Assistant-Design,
  im Browser wie das System oder fest per Schalter (Einstellungen → Anzeige)

**Kochmodus** (Stufe 2)
- Ein Schritt pro Bildschirm, Punkte-Fortschritt, Wischen, Bildschirm bleibt an
- Mengen im Text hervorgehoben, Einheiten ausgeschrieben, Portionen im
  Kochmodus änderbar
- Timer mit Start/Pause/±1 min/Stopp, mehrere gleichzeitig, Leiste mit allen
  laufenden Timern. Die Timer laufen **auf dem Server** weiter, auch wenn das
  Tablet gesperrt ist, und werden als HA-Timer gespiegelt
- Bei Ablauf: Ton + Vibration, HA-Sprachansage, Push aufs Handy, Licht
  blinken (in den Einstellungen wählbar)
- Kochzeiten werden automatisch aufgezeichnet (pro Schritt, aktiv/Warten,
  Pausen). Anzeige „Bei dir: ø 1 h 35 min (3× gekocht)“, Vorschläge für Timer

**Organisation** (Stufe 4)
- Kochbücher/Sammlungen, Tags, Suche nach Titel, Zutat oder Tag
- Wochenplan, auch als Kalender in Home Assistant (Integration „Remote Calendar“,
  Adresse steht im Wochenplan unter „Im Home-Assistant-Kalender anzeigen“)
- Einkauf für die ganze Woche: Mengen gleicher Zutaten werden zusammengerechnet,
  vorhandene Einträge auf der HA-Liste ergänzt

**Rezepte teilen**
- Als `.granny`-Datei mit Foto per WhatsApp, E-Mail usw. oder als Text;
  Empfänger importieren die Datei über „Aus einer Rezept-Datei“

**Sicherung und Export** (Stufe 5)
- Komplette Sicherung als ZIP (ohne API-Keys/Tokens), Einspielen ergänzt nur
- Einzelnes Rezept als Datei speichern und wieder importieren

**Einkaufen**
- Einkaufsfenster mit Schnellwahl 1–10 Personen oder Erwachsene + Kinder
  (Altersfaktoren, Haushalts-Profile), Grundvorrat abgewählt,
  einkaufsgerechtes Aufrunden, direkt auf eine HA-To-do-Liste oder als Text teilen

**KI-Import** (Stufe 3)
- Fotos (auch mehrere Seiten, iPhone-HEIC), Handschrift wie Omas
  Rezeptkarten, PDFs, Screenshots
- Eine Schnittstelle für alle Dienste: **Claude, OpenAI, Gemini, Ollama**
  (lokal) oder jeder OpenAI-kompatible Server; Ersatz-Dienst, falls der erste
  scheitert. Ergebnis wird gegen das Datenmodell geprüft und bei Fehlern
  automatisch neu angefragt; Unsicheres wird markiert statt geraten
- Vorschau mit Grundportionen-Bestätigung, Originalfotos bleiben am Rezept

## Installation

### Als Home-Assistant-Add-on (Home Assistant OS / Supervised)

1. Einstellungen → Add-ons → Add-on-Store → ⋮ → Repositories →
   `https://github.com/Darkwulf183/HA-Kochbuch` hinzufügen.
2. „Granny's Kitchen Box“ installieren und starten. Es erscheint in der Seitenleiste.
3. Die Verbindung zu Home Assistant ist automatisch da (kein Token nötig).
   In den Einstellungen der App „Timer-Helfer anlegen“ antippen.

Daten liegen unter `/data` und sind in HA-Backups enthalten.

### Als Docker-Container (z. B. Unraid)

```bash
docker compose up -d --build
```

`http://<server>:8099` öffnen. In den Einstellungen der App die
HA-Adresse und einen langlebigen Zugangs-Token (HA → Profil → Sicherheit)
eintragen. Daten liegen in `./daten`.

### Lokal zum Entwickeln

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cd kochbuch && uvicorn app.main:app --reload --port 8099
pytest            # aus dem Hauptordner
```

Zum Ausprobieren ohne echtes Home Assistant gibt es einen Simulator:
`uvicorn tests.fake_ha:app --port 8123` (Token `test-token`).

| Variable | Standard | Bedeutung |
|---|---|---|
| `KOCHBUCH_DATEN` | `daten` | Ordner für Datenbank und Fotos (im Add-on immer `/data`) |
| `KOCHBUCH_TESTREZEPT` | `1` | Köfte-Testrezept bei leerer Datenbank anlegen |
| `KOCHBUCH_TIMER_SCHLEIFE` | `1` | Timer-Überwachung (für Tests `0`) |

## KI-Dienst einrichten

In der App unter Einstellungen → KI-Import: Dienst wählen, API-Key
eintragen, „Verbindung testen“. Der Key wird nur auf dem Server gespeichert
und nie wieder angezeigt.

| Dienst | Standard-Modell | Key von |
|---|---|---|
| Claude | `claude-opus-5-5` | console.anthropic.com |
| OpenAI | `gpt-6-sol` | platform.openai.com |
| Gemini | `gemini-3.8-flash` | aistudio.google.com |
| Ollama (lokal) | `qwen3-vl` | kein Key, Server-Adresse z. B. `http://unraid:11434` |

## Aufbau

```
repository.yaml       HA-Add-on-Repository
docker-compose.yml    Docker-Variante
kochbuch/             das Add-on (config.yaml, Dockerfile, App)
  app/
    main.py           FastAPI: REST-API unter /api, liefert das Frontend aus
    models.py         Datenmodell (CLAUDE.md Abschnitt 5) mit Prüfregeln
    db.py             SQLite-Speicher
    importer.py       Link-Import und Zutaten-Zerlegung
    mengen.py         Skalieren und Runden (Abschnitt 4.6)
    kochen.py         Timer und Kochsitzungen
    ha.py             Home-Assistant-Anbindung (REST + WebSocket)
    ki.py             KI-Schnittstelle mit Adaptern je Dienst
    dateien.py        Fotos und PDFs
    einstellungen.py  Einstellungen
    static/           PWA (Vanilla JS, kein Build-Schritt)
tests/                pytest, inkl. HA-Simulator (fake_ha.py)
```

## Mitwirkende

- **Ralf N** – Maintainer, Idee, Anforderungen, Tests
- **Claude** (Anthropic) – Spezifikation und Umsetzung
