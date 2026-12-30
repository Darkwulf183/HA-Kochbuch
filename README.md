# Granny's Kitchen Box

Eigene Rezept- und Kochmodus-App für Home Assistant. Die vollständige
Spezifikation steht in [CLAUDE.md](CLAUDE.md), Beispiel-Screenshots des
Vorbilds in [`docs/vorbild/`](docs/vorbild).

**Stand: Version 2.5** – Ausbaustufen 1–5 und Release 2.0 umgesetzt (Grundgerüst,
Kochmodus, KI-Import, Organisation, Feinschliff, dazu Nährwerte, Profil-Ampel,
Gewürze, Vorschläge und Import aus anderen Apps). Die Windows-Version wird
seit 15.12.2026 getrennt gepflegt.

<p>
  <img src="kochbuch/app/static/hilfe/rezept.png" alt="Rezeptansicht mit Ampel und Portionen-Regler" width="420">
  <img src="kochbuch/app/static/hilfe/naehrwerte.png" alt="Nährwerte mit Nutri-Score und Makro-Kreis" width="420">
</p>

*Alle Bilder sind Screenshots der App selbst (Testrezept ohne Foto).*

## Neu in 2.0

**Nährwerte und Gesundheit**
- **Kalorien und Nährwerte** pro Portion und gesamt, passend zur gewählten
  Portionenzahl – Eiweiß, Kohlenhydrate, Zucker, Fett, Ballaststoffe, Salz
- **Nutri-Score A–E** (als Schätzung gekennzeichnet), bei Diabetes **BE/KE**
- **Mein Profil** mit drei Stufen: Allergien (14 EU-Hauptallergene + eigene,
  Ampel rot), Unverträglichkeiten (Gluten, Laktose, Histamin mit eigener
  Liste, Diabetes; gelb) und „Mag ich nicht“ (dezent)
- **Ampel** an jedem Rezept mit den betroffenen Zutaten, Filter „Passt zu
  meinem Profil“ – *automatische Einschätzung, keine ärztliche Beratung*
- **Ersatz vorschlagen** (z. B. glutenfreies Paniermehl, Haferdrink):
  im Rezept ersetzen oder als Variante speichern, auch schon beim Import

**Lebensmittel-Datenbank**
- Jede Zutat ist einem Lebensmittel zugeordnet: Nährwerte, Allergene,
  Histamin, Stückgewicht, Abteilung im Laden
- ~280 Grundlebensmittel mit eigenen gerundeten Durchschnittswerten;
  Werte änderbar, eigene Lebensmittel anlegen, auf Wunsch per KI schätzen
- Bestehende Rezepte werden beim Update automatisch umgestellt (vorher
  automatische Sicherung); Unklares ist zum Prüfen markiert
- Einkaufsliste **nach Abteilungen sortiert**, gleiche Lebensmittel aus
  mehreren Rezepten zusammengezählt

**Training & Fitness**
- Makros als Kreisdiagramm, Filter „High Protein“, „Low Carb“, „unter 500 kcal“
- Tagesziele im Profil, „Portion passend zu meinem Ziel“, Wochenplan zeigt
  jeden Tag gegen das Ziel
- **Meal-Prep**: einmal kochen, auf mehrere Tage im Wochenplan verteilen
- Sensor `sensor.kochbuch_tagesbilanz` für das HA-Dashboard

**Gewürze**
- Gewürzschrank („habe ich“), Rubs und Gewürzmischungen als eigene Rezepte,
  in Gerichten als Zutat verlinkbar
- Würzempfehlungen passend zu Fleisch, Fisch, Gemüse …
- Rub statt mehrerer Einzelgewürze vorschlagen – und umgekehrt einen Rub aus
  Einzelgewürzen selbst mischen; Rubs auch per Foto (Etikett) einlesen

**„Was koche ich heute?“**
- Vorschläge aus den eigenen Rezepten nach Profil, Vorräten (eintippen oder
  Kühlschrank-Foto), verfügbarer Zeit und Wetter; lange nicht Gekochtes zuerst
- Mit KI: Begründung und auf Wunsch ein ganz neues Rezept als Entwurf

**Home Assistant**
- **Kochstart-Erinnerung** aufs Handy: „bald anfangen“ (Vorlauf frei
  wählbar) und „letzter Aufruf“, einzeln schaltbar, mit eigener Kochzeit
- Essenszeiten je Mahlzeit, je Gericht im Wochenplan änderbar
- REST-Schnittstelle für Sprachassistent und Dashboard (siehe
  [DOCS.md](kochbuch/DOCS.md))

**YouTube-Import (2.1)**
- YouTube-Link einfügen: ohne KI wird das Rezept aus der Videobeschreibung
  übernommen, mit KI auch die Anleitung aus dem Gesprochenen (Untertitel).
  Immer mit Vorschau; das Vorschaubild des Videos auf Wunsch per Haken.

**Umzug aus anderen Apps**
- Import aus **Mealie, Paprika, Tandoor, Nextcloud Cookbook, Copy Me That
  und Plan to Eat** mit Vorschau und Auswahl

**Hilfe**
- Bebilderte Hilfe in der App über das **„?“** oben rechts

## Was die App sonst kann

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
- Kochbücher auf der Startseite (abschaltbar), Tags, Suche nach Titel, Zutat oder Tag, alle Filter hinter einem Knopf
- Wochenplan, auch als Kalender in Home Assistant (Integration „Remote Calendar“,
  Adresse steht im Wochenplan unter „Im Home-Assistant-Kalender anzeigen“)
- Einkauf für die ganze Woche: Mengen gleicher Zutaten werden zusammengerechnet,
  vorhandene Einträge auf der HA-Liste ergänzt

**Rezepte teilen**
- Als `.granny`-Datei mit Foto per WhatsApp, E-Mail usw. oder als Text;
  Empfänger importieren die Datei über „Importieren → Datei wählen“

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
| Ollama (lokal) | `qwen3-vl:8b-instruct` | kein Key, Server-Adresse z. B. `http://unraid:11434` |

Für Ollama gibt es in den Einstellungen drei Größen zur Auswahl:

| Größe | Modell | Empfohlener Arbeitsspeicher |
|---|---|---|
| klein | `qwen3-vl:2b-instruct` | ab 8 GB, macht mehr Fehler |
| mittel | `qwen3-vl:4b-instruct` | ab 12 GB (8 GB reichen mit Grafikkarte ab 4 GB) |
| groß | `qwen3-vl:8b-instruct` | ab 16 GB, am besten mit Grafikkarte ab 8 GB |

## Bilder

| Einkaufen nach Abteilungen | Wochenplan mit Kalorien und Kochstart | Mein Profil |
|---|---|---|
| ![Einkaufsfenster](kochbuch/app/static/hilfe/einkauf.png) | ![Wochenplan](kochbuch/app/static/hilfe/wochenplan.png) | ![Profil](kochbuch/app/static/hilfe/profil.png) |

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
    youtube.py        YouTube-Import (Beschreibung, Transkript per yt-dlp, 2.1)
    mengen.py         Skalieren und Runden (Abschnitt 4.6)
    kochen.py         Timer und Kochsitzungen
    ha.py             Home-Assistant-Anbindung (REST + WebSocket)
    ki.py             KI-Schnittstelle mit Adaptern je Dienst
    dateien.py        Fotos und PDFs
    einstellungen.py  Einstellungen (inkl. Profil)
    lebensmittel.py   Lebensmittel-Datenbank und Zuordnung (2.0)
    naehrwerte.py     Nährwerte, Nutri-Score, Profil-Ampel (2.0)
    ersatz.py         Ersatz passend zum Profil (2.0)
    gewuerze.py       Gewürzschrank, Rubs, Empfehlungen (2.0)
    vorschlag.py      „Was koche ich heute?“ (2.0)
    hintergrund.py    Kochstart-Erinnerung, Tagesbilanz-Sensor (2.0)
    fremdimport.py    Import aus anderen Apps (2.0)
    migration.py      Sicherung + Umstellung beim Update (2.0)
    routen2.py        API der neuen Funktionen (2.0)
    seed/             mitgelieferte Lebensmittel (eigene Durchschnittswerte)
    static/           PWA (Vanilla JS, kein Build-Schritt), hilfe/ = Screenshots
tests/                pytest, inkl. HA-Simulator (fake_ha.py)
```

## Lizenz

Copyright © 2026 Ralf N. Dieses Projekt (das Home-Assistant-Add-on) steht unter
der **GNU General Public License, Version 3** – siehe [`LICENSE`](LICENSE). Die
Nutzung erfolgt ohne Gewährleistung. Die Windows-Version ist ein eigenes
Produkt desselben Rechteinhabers und wird als Freeware unter eigenen
Bedingungen herausgegeben.

## Mitwirkende

- **Ralf N** – Maintainer, Idee, Anforderungen, Tests
- **Claude** (Anthropic) – Spezifikation und Umsetzung
