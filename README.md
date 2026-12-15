# Granny's Kitchen Box

Eigene Rezept- und Kochmodus-App für Home Assistant – und als eigenes
Programm für Windows auch ganz ohne Home Assistant. Die vollständige
Spezifikation steht in [CLAUDE.md](CLAUDE.md), Beispiel-Screenshots des
Vorbilds in [`docs/vorbild/`](docs/vorbild).

**Stand: Version 2.0** – Ausbaustufen 1–7 umgesetzt (Grundgerüst, Kochmodus,
KI-Import, Organisation, Feinschliff, Windows-Version, Release 2.0 mit
Nährwerten, Profil-Ampel, Gewürzen, Vorschlägen und Import aus anderen Apps)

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
- ~180 Grundlebensmittel mit eigenen gerundeten Durchschnittswerten;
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
  unter Windows wie das System oder fest per Schalter (Einstellungen → Anzeige)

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
  Empfänger importieren die Datei, unter Windows per Doppelklick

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

### Als Windows-Programm (ohne Home Assistant)

1. Unter [Releases](https://github.com/Darkwulf183/HA-Kochbuch/releases/latest)
   `GrannysKitchenBox-Setup-<Version>.exe` herunterladen und starten.
   Keine Administratorrechte nötig; Startmenü-Eintrag und auf Wunsch eine
   Desktop-Verknüpfung werden angelegt.
2. Beim ersten Start warnt Windows evtl. mit „Der Computer wurde durch Windows
   geschützt“ (das Programm ist nicht kostenpflichtig signiert). Dann auf
   **„Weitere Informationen“ → „Trotzdem ausführen“** klicken.
3. Ohne Installation: `GrannysKitchenBox-portable-<Version>.zip` entpacken und
   `GrannysKitchenBox.exe` starten.

Alles außer den HA-Funktionen ist dabei: Rezepte, KI-Import (eigener API-Key),
Kochmodus mit Timern (klingeln am Rechner), Rezept und Einkaufsliste drucken,
Wochenplan, Kochbücher, Sicherung. Die Rezepte liegen in
`%APPDATA%\Granny's Kitchen Box` und bleiben bei Updates und beim
Deinstallieren erhalten. Umzug vom Add-on: dort „Sicherung herunterladen“,
in der Windows-Version „Sicherung einspielen“ (geht auch umgekehrt).
Braucht die WebView2-Laufzeit (bei Windows 10/11 meist vorhanden); fehlt
sie, öffnet sich die App im Standard-Browser.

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
windows/              Windows-Version: start.py (Startprogramm), bauen.py
                      (PyInstaller), installer.iss (Inno Setup)
tests/                pytest, inkl. HA-Simulator (fake_ha.py)
```

## Mitwirkende

- **Ralf N** – Maintainer, Idee, Anforderungen, Tests
- **Claude** (Anthropic) – Spezifikation und Umsetzung
