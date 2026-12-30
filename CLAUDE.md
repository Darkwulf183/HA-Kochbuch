# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

**Rezept- & Kochmodus-App für Home Assistant.** Abschnitt 0 ist der
Entwickler-Schnelleinstieg, ab Abschnitt 1 folgt die Spezifikation.

> Name: **Granny's Kitchen Box** (festgelegt 13.12.2026; Repo und Add-on-Slug heißen weiter HA-Kochbuch / ha_kochbuch)
> Stand: 30.12.2026, Version 2.5.0 – Ausbaustufen 1–7 umgesetzt (Stufe 7 = Release 2.0), dazu
> YouTube-Import (Version 2.1.0, 4.17) und Fortschritt/Texterkennung/lokale KI
> (Version 2.2.0, 4.18; Korrekturen 2.2.1), siehe Abschnitt 11. Add-on- und Windows-Versionsnummern
> laufen seit 19.12.2026 auseinander (Ralf: „nicht schlimm“).
> Die Windows-Version (4.8) liegt seit 15.12.2026 im **privaten** Repo
> `darkwulf183/grannys-kitchen-box-windows` mit eigenen Releases.

---

## 0. Entwicklung (Schnelleinstieg)

### Befehle
```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt      # = kochbuch/requirements.txt + pytest
pytest -q                                # aus dem Hauptordner, ca. 20 s, 243 Tests
pytest tests/test_youtube.py -k beschreibung   # einzelne Datei / einzelne Tests
cd kochbuch && uvicorn app.main:app --reload --port 8099   # App lokal, Daten in kochbuch/daten/
uvicorn tests.fake_ha:app --port 8123    # HA-Simulator, Token "test-token"
docker compose up -d --build             # Docker-Variante, Daten in ./daten
```
- Immer in einem venv installieren: mit dem System-Python (Debian, 3.13)
  scheitert der Bau von `jstyleson` an der System-setuptools.
- Kein Linter, kein Build-Schritt fürs Frontend (Vanilla-JS-Module, direkt
  ausgeliefert).

### Architektur im Überblick
- **Backend** `kochbuch/app/` (FastAPI, eine SQLite-Datei `kochbuch.db`):
  `main.py` baut im `lebenszyklus` alle Dienste und legt sie auf `app.state`
  (`db`, `einst`, `org`, `kochen`, `lebensmittel`, `dateien`, `hintergrund`,
  `lokale_ki`) und hängt `routen2.router` (alle 2.0-Endpunkte) an. Alle
  Endpunkte sind `async`, weil die eine SQLite-Verbindung nur aus dem
  Event-Loop benutzt werden darf – keine Sync-Endpunkte/Threads einführen.
- **Datenordner:** Add-on (`SUPERVISOR_TOKEN` gesetzt) immer `/data`, sonst
  `KOCHBUCH_DATEN` (Standard `daten`). Weitere Schalter: `KOCHBUCH_MODUS`
  (`windows` blendet HA aus), `KOCHBUCH_TESTREZEPT`, `KOCHBUCH_TIMER_SCHLEIFE`
  (startet Timer-, Hintergrund-Schleife, lokale KI, yt-dlp-Update),
  `KOCHBUCH_YTDLP_UPDATE`, `KOCHBUCH_TESSERACT`, `KOCHBUCH_LOG`.
- **Rezepte:** Zutaten/Schritte liegen als JSON-Spalten in `rezepte`
  (`db.py`), geprüft über die Pydantic-Modelle in `models.py`
  (Format 3.3/Abschnitt 5). Schemaänderungen nur additiv per
  `PRAGMA table_info` + `ALTER TABLE` in `db.py`; einmalige Umstellungen in
  `migration.py` (mit Sicherung vorher) – Ralfs Add-on ist produktiv.
- **Alle Importwege enden im selben Entwurf** (Rezept-JSON wie 3.3 +
  `import_hinweise`), der im Frontend unter `#/entwurf` als Vorschau mit
  Grundportionen-Bestätigung landet: `importer.py` (Link/schema.org),
  `youtube.py`, `ki.py` (Foto/PDF, `ki.auslesen`; allgemeine Anfragen über
  `ki.json_anfrage` mit Prüfung, 3 Versuchen und Ersatz-Dienst),
  `texterkennung.py`, `fremdimport.py`, `.granny`-Dateien. Danach ordnet
  `lebensmittel.zutaten_zuordnen` die Zutaten der Lebensmittel-Datenbank zu.
- **Berechnetes wird nicht gespeichert:** `analyse` (Nährwerte, Ampel) kommt
  aus `naehrwerte.rezept_analysieren` je API-Antwort; Kochzeit-Statistik aus
  den Kochsitzungen (`kochen.py`).
- **Timer** laufen im Server (`kochen.py`, Tabelle `timer`, Schleife jede
  Sekunde) und werden über `ha.py` auf HA-Timer gespiegelt; `hintergrund.py`
  (alle 30 s) macht Kochstart-Erinnerung und Tagesbilanz.
- **Frontend** `kochbuch/app/static/`: Hash-Router in `app.js` (`route()`,
  `#/rezept/<id>`, `#/kochen…`, `#/entwurf`, `#/import`, `#/datei/<id>`,
  `#/hilfe/<thema>` …), gemeinsame Helfer in `hilfen.js` (`api`, Timer,
  Teilen, Fortschritt) und `mengen.js` (Skalieren/Runden im Browser, Gegenstück
  zu `mengen.py`). Farben nur über CSS-Variablen in `style.css` (Hell-Modus
  überschreibt sie unter `html[data-thema="hell"]`).

### Tests
- `tests/conftest.py` → Fixture `client`: App mit leerem Datenordner in
  `tmp_path`, ohne Timer-Schleife. Tests gehen **nie ins Internet**: Netzwerk
  wird über `app.state.ha_transport`, `ki_transport`, `bild_transport`,
  `web_transport`, `ollama_transport` (je ein `httpx.MockTransport`)
  ersetzt; neue Netzwerkzugriffe ebenso injizierbar bauen.
- `tests/fake_ha.py` simuliert HA (REST + WebSocket). Tesseract-Tests
  laufen nur, wenn Tesseract installiert ist (sonst übersprungen).

### Versionen und Release (Ralfs Ablauf)
- **Jeder .1er-Schritt (2.5, 2.6 …) zählt als großes Release** (Ralf, 25.12.2026).
- **Pflicht vor jedem größeren Release** (neue Funktionen, also x.Y.0 oder
  X.0.0; nicht bei reinen Korrekturen x.y.Z), Wunsch Ralf 24.12.2026:
  1. `/security-review` über alle Änderungen seit dem letzten größeren Release,
     Funde beheben
  2. danach `/code-review high --fix` über dieselben Änderungen (prüft so auch
     die Sicherheits-Korrekturen mit). **Nacheinander, nicht gleichzeitig:**
     `--fix` ändert Dateien, beide Läufe würden sich sonst in die Quere kommen.
  3. `pytest -q` erneut laufen lassen, erst dann Version erhöhen und auf main
     pushen. **Vorher nichts von diesem Release auf main pushen.** Was offen
     bleibt, im CHANGELOG nennen.
- Neue Version = `version` in `kochbuch/config.yaml` **und** `version=` in
  `FastAPI(...)` in `main.py` erhöhen, Abschnitt `## <version> (Datum)` oben
  in `kochbuch/CHANGELOG.md` (wird zum Release-Text). Neue JS-Dateien in
  die `HUELLE`-Liste in `static/sw.js` eintragen. Den Cache-Namen dort setzt der
  Server aus der Version (seit 2.4.8, nicht mehr von Hand hochzählen).
- `.github/workflows/release.yml` legt bei Änderung von `config.yaml` auf
  `main` automatisch Tag `v<version>` + Release an. Die Windows-Version holt
  sich diesen Tag über ihr `app_version` (Abschnitt 4.8).
- Neuen Stand in Abschnitt 11 unten festhalten.

---

## 1. Projektziel

Eigene Rezept-App, die sich nahtlos in Home Assistant einfügt und das Beste aus
**Mealie** und **Tandoor** vereint – plus einem richtigen **Kochmodus**, der
Schritt für Schritt durch ein Rezept führt, mit Timern über Home Assistant.

**Auslöser:** Im Claude-Chat wurde ein Rezept („İzmir Köfte“) als interaktive
Rezeptkarte angezeigt: Portionen umrechenbar, Mengen direkt im Anleitungstext,
Timer an jedem Schritt. Keine bestehende Self-Hosting-Lösung führt so gut durch
ein Rezept. Tandoor hat nur über die Fremd-App *kitshn* einen Kochmodus, Mealie
hat die beste HA-Integration, aber keinen PDF-Import.

**Kernanforderung:** Die Darstellung und Bedienung der Claude-Rezeptkarte
(Abschnitt 3) ist das Vorbild und soll möglichst genau nachgebaut und dann
erweitert werden.

---

## 2. Funktionsumfang

### 2.1 Von Mealie übernommen
- Enge Home-Assistant-Integration: Einkaufsliste als HA-To-do-Liste,
  Wochenplan als HA-Kalender
- Rezept-Import aus Links (schema.org/Recipe als JSON-LD oder Microdata auslesen)
- Schlichte, aufgeräumte Oberfläche

### 2.2 Von Tandoor übernommen
- KI-Import aus **PDF und Foto** (z. B. HelloFresh-Rezeptkarten, Kochbuchseiten)
- **Handschriftliche Rezepte** per Foto (z. B. Omas Rezeptkarten und
  Notizbücher): ein KI-Agent liest die Handschrift aus und erzeugt daraus das
  Datenmodell (Abschnitt 5). Mehrere Fotos pro Rezept (Vorder-/Rückseite,
  mehrere Seiten) möglich. Unsichere Stellen markiert die KI („Mehl: 250 g?“),
  der Nutzer prüft alles in der Vorschau, bevor gespeichert wird. Das
  Originalfoto bleibt am Rezept gespeichert (Erinnerungswert).
  Mealie bietet ebenfalls einen Bild-Import per KI (OpenAI) – Vorbild prüfen.
- **Hohe Priorität (Nutzerwunsch 13.12.2026):** Der KI-Import muss
  **zuverlässig alles auslesen**, was man ihm gibt – Fotos, Handschrift,
  PDFs, Screenshots, abfotografierte Kochbuchseiten. Die Anbindung an einen
  KI-Agenten (per API-Key) ist deshalb ein Kernbaustein, kein Zusatz.
  Zuverlässigkeit heißt: bestes verfügbares Bildmodell verwenden, Ergebnis
  gegen das Datenmodell prüfen (Pflichtfelder, Platzhalter, Einheiten) und bei
  Fehlern automatisch nachfragen/neu versuchen, Unsicheres markieren statt raten.
- Kochbücher / Sammlungen
- Zutaten direkt dem jeweiligen Schritt zugeordnet

### 2.3 Eigene Funktionen
- **Kochmodus** nach Vorbild der Claude-Rezeptkarte (Abschnitt 3 und 4)
- **Timer als echte HA-Timer-Entitäten**: Sprachansage (TTS), Push-Benachrichtigung,
  optional Licht-Signal
- Läuft als Web-App (PWA) auf Tablet/Handy **und** in der HA-Seitenleiste (Ingress)
- **Schöner Ausdruck mit Rezeptbild** (Nutzerwunsch 13.12.2026): siehe 4.1a

---

## 3. Vorbild: die Rezeptkarte aus dem Claude-Chat (Ist-Zustand)

> **Quellen dieser Beschreibung:**
> - Inhalt, Struktur und Verhalten: die Daten, die Claude an die Karte geschickt
>   hat, und die Funktionsbeschreibung des Karten-Werkzeugs (3.1–3.3)
> - Optik: drei Screenshots vom iPhone (iOS, Claude-App, Dunkelmodus) und ein
>   Screenshot der ausgeklappten Desktop-Ansicht in `docs/vorbild/` – beschrieben
>   in 3.4. **In Bild 1 und 4 sind die Essensfotos durch graue Platzhalter ersetzt**
>   (13.12.2026): Es waren fremde Fotos aus dem Internet (Abmahnrisiko); die
>   Originale wurden auch aus dem Git-Verlauf entfernt. Regel: **keine fremden Internet-Fotos ins Repo**,
>   auch nicht in Screenshots – stattdessen eigene Fotos, gezeichnete
>   Platzhalter oder gar kein Bild.
>
> Was auf den Screenshots nicht zu sehen ist (z. B. laufender Timer, Bildschirm
> nach „Fertig“), ist als **„nicht gesehen“** markiert.

### 3.1 Was die Karte nachweislich kann
1. **Titel** des Rezepts (z. B. „İzmir Köfte“)
2. **Beschreibung**: ein kurzer Satz unter dem Titel
   („Türkische Hackfleischröllchen mit Kartoffeln, Paprika und Tomaten in
   Tomatensoße aus dem Ofen“)
3. **Grundportionen** (hier 4) mit **Portionen-Regler**: Ändert man die
   Portionenzahl, werden **alle Zutatenmengen proportional** umgerechnet –
   in der Zutatenliste **und** in den Schritttexten.
4. **Zutatenliste**: je Zutat Menge, optionale Einheit, Name.
5. **Einheiten-Umschaltung metrisch ↔ US**: Das Werkzeug lieferte zu jeder
   Zutat beide Varianten zurück, z. B.
   - 500 g Rinderhack → 1,102 lb
   - 800 g Kartoffeln → 1,764 lb
   - 400 ml heißes Wasser → 1,667 cup
   - TL/EL/Stückzahlen bleiben unverändert
6. **Schritte**, jeder mit
   - **kurzem Titel** (z. B. „Köfte-Masse“, „Backen“) – dient laut
     Werkzeugbeschreibung **als Überschrift im Kochmodus und als Name des Timers**
   - **Anleitungstext** mit **eingebetteten Zutatenmengen**: Im Text stehen
     Platzhalter `{0001}`, die als aktuelle (skalierte) Menge + Zutat angezeigt
     werden. Laut Werkzeugbeschreibung sind diese eingebetteten Mengen
     **direkt editierbar**.
   - optionalem **Timer** in Sekunden, wenn der Schritt Warten/Garen/Ruhen enthält.
     Aktive Arbeitsschritte ohne Wartezeit haben keinen Timer.
7. **Kochmodus**: Die Karte hat einen Kochmodus, in dem die Schritte einzeln
   mit ihrem Titel als Überschrift durchgegangen werden und Timer gestartet
   werden können.
8. **Notizen** am Ende: Beilagen, Ersatzzutaten, Abkürzungen.

### 3.2 Regeln, nach denen die Rezeptdaten erstellt wurden
- Jede Zutat hat eine **4-stellige ID** („0001“, „0002“ …), über die sie im
  Schritttext referenziert wird.
- **Stückzutaten** (Zwiebel, Ei, Knoblauchzehen, Paprika, Tomaten) haben
  **keine Einheit**; das Zählwort steckt im Namen („Knoblauchzehen, gepresst“).
- **Gewürze** bekommen eine konkrete Startmenge in TL statt „nach Geschmack“.
- Zusatzinfos zur Zutat stehen im Namen: „Zwiebel, fein gerieben“,
  „Pul Biber (Chiliflocken), optional“.
- Zulässige Einheiten: g, kg, ml, l, TL (tsp), EL (tbsp), Tasse (cup),
  fl oz, oz, lb, Prise (pinch).

### 3.3 Vollständiges Beispielrezept (Testdaten)
Genau diese Daten hat Claude an die Karte geschickt. Sie dienen als
**Referenz- und Testrezept** für die App.

```json
{
  "titel": "İzmir Köfte",
  "beschreibung": "Türkische Hackfleischröllchen mit Kartoffeln, Paprika und Tomaten in Tomatensoße aus dem Ofen",
  "grund_portionen": 4,
  "zutaten": [
    {"id": "0001", "menge": 500, "einheit": "g",   "name": "Rinderhack (oder gemischt)"},
    {"id": "0002", "menge": 1,                      "name": "Zwiebel, fein gerieben"},
    {"id": "0003", "menge": 2,                      "name": "Knoblauchzehen, gepresst"},
    {"id": "0004", "menge": 3,   "einheit": "EL",  "name": "Paniermehl oder eingeweichtes Toastbrot"},
    {"id": "0005", "menge": 1,                      "name": "Ei"},
    {"id": "0006", "menge": 2,   "einheit": "EL",  "name": "Petersilie, gehackt"},
    {"id": "0007", "menge": 1,   "einheit": "TL",  "name": "Kreuzkümmel"},
    {"id": "0008", "menge": 1,   "einheit": "TL",  "name": "Paprikapulver edelsüß"},
    {"id": "0009", "menge": 1.5, "einheit": "TL",  "name": "Salz"},
    {"id": "0010", "menge": 0.5, "einheit": "TL",  "name": "Pfeffer"},
    {"id": "0011", "menge": 800, "einheit": "g",   "name": "Kartoffeln, festkochend"},
    {"id": "0012", "menge": 4,                      "name": "grüne Spitzpaprika (Sivri Biber)"},
    {"id": "0013", "menge": 2,                      "name": "Tomaten"},
    {"id": "0014", "menge": 4,   "einheit": "EL",  "name": "Öl zum Braten"},
    {"id": "0015", "menge": 1,   "einheit": "EL",  "name": "Tomatenmark"},
    {"id": "0016", "menge": 1,   "einheit": "EL",  "name": "Paprikamark (Biber Salçası)"},
    {"id": "0017", "menge": 400, "einheit": "ml",  "name": "heißes Wasser"},
    {"id": "0018", "menge": 0.5, "einheit": "TL",  "name": "Pul Biber (Chiliflocken), optional"}
  ],
  "schritte": [
    {"id": "s1", "titel": "Köfte-Masse", "timer_sekunden": 900,
     "text": "{0001} mit {0002}, {0003}, {0004}, {0005}, {0006}, {0007}, {0008}, {0009} und {0010} gut durchkneten. 15 Minuten ruhen lassen."},
    {"id": "s2", "titel": "Köfte formen",
     "text": "Aus der Masse etwa 16–20 längliche Röllchen formen, jeweils fingerlang."},
    {"id": "s3", "titel": "Kartoffeln vorbereiten", "timer_sekunden": 480,
     "text": "{0011} schälen und in dicke Scheiben oder Spalten schneiden. In einem Teil von {0014} rundum goldbraun anbraten (sie müssen nicht durch sein)."},
    {"id": "s4", "titel": "Köfte anbraten", "timer_sekunden": 300,
     "text": "Die Köfte im restlichen Öl kurz von allen Seiten anbraten, bis sie Farbe haben."},
    {"id": "s5", "titel": "Auflaufform füllen",
     "text": "Ofen auf 200 °C Ober-/Unterhitze vorheizen. Kartoffeln und Köfte abwechselnd in eine Auflaufform schichten. {0012} in Stücke schneiden, {0013} vierteln und dazwischen stecken."},
    {"id": "s6", "titel": "Soße anrühren",
     "text": "{0015} und {0016} in {0017} glatt rühren, mit etwas Salz und {0018} abschmecken. Gleichmäßig über den Auflauf gießen."},
    {"id": "s7", "titel": "Backen", "timer_sekunden": 2400,
     "text": "Abgedeckt (Alufolie) 20 Minuten backen, dann ohne Folie weitere 15–20 Minuten, bis die Kartoffeln weich sind und die Soße etwas eingedickt ist."}
  ],
  "notizen": "Dazu passen Reis (Pilav), Fladenbrot und ein Klecks Joghurt. Paprikamark bekommst du im türkischen Supermarkt. Ersatzweise nimmst du doppelt so viel Tomatenmark plus etwas Paprikapulver. Wenn's schneller gehen soll, die Kartoffeln vorher 5 Minuten in Salzwasser vorkochen und dann nur kurz anbraten."
}
```

### 3.4 Optik laut Screenshots

**Allgemein**
- Durchgehend **Dunkelmodus**: Hintergrund fast schwarz (ca. `#1a1a1a`),
  Flächen/Kästen etwas heller (ca. `#2a2a2a`), große Eckenradien (Karte ca. 40 px,
  Kästen ca. 24 px, Knöpfe komplett rund/pillenförmig)
- **Zwei Schriften**: Überschriften und Zeitangaben in einer **Serifenschrift**
  (elegant, „Kochbuch-Look“), alles andere in einer **serifenlosen** Schrift
- Sehr reduziert: keine Icons außer ✕, Play-Knopf und Pfeil `>`; viel Leerraum

**Bild 1 – Rezeptkarte im Chat (`docs/vorbild/01_karte.png`, Fotos durch Platzhalter ersetzt)**
Von oben nach unten, alles in einer abgerundeten dunklen Karte:
1. **Bildercollage** über die volle Breite: links ein großes Bild (ca. 60 %
   Breite, volle Höhe), rechts zwei kleinere übereinander. Unten in jedem Bild
   die **Quell-Domain** als weißer Text auf dunklem Verlauf
   (z. B. „theturkishdishes.com“). Bilder sind Web-Fotos des Gerichts.
2. **Titel** „İzmir Köfte“ – groß, weiß, fett, linksbündig
3. **Unterzeile** grau: „Für 4 Personen · 7 Schritte“
4. **Zutaten-Kasten** (hellere Fläche, abgerundet, antippbar):
   - fett „18 Zutaten“
   - darunter grau eine **Vorschau** der Zutatennamen, kommagetrennt, nach
     2 Zeilen mit „…“ abgeschnitten
   - rechts ein Pfeil `>` → öffnet die ausgeklappte Ansicht (siehe Bild 4)
5. **Großer Knopf** „Kochen starten“: volle Breite, pillenförmig,
   **hellgrau/weiß mit schwarzer Schrift**
- **Portionen-Regler**: auf der kompakten Karte **nicht sichtbar** – er sitzt in
  der ausgeklappten Ansicht (Bild 4)

**Bild 2 – Kochmodus, Schritt 1 (`docs/vorbild/02_kochmodus_schritt1.png`)**
Vollbild, Elemente zentriert:
1. **Kopfzeile**: links runder ✕-Knopf (dunkelgrau) zum Schließen,
   Mitte Rezepttitel „İzmir Köfte“ (weiß, fett, klein)
2. **Fortschrittsanzeige**: eine Reihe Punkte (7 Stück), der **aktive Schritt
   ist ein längerer weißer Balken**, die übrigen sind kleine graue Punkte
3. **Schritttitel** „Köfte-Masse“ – sehr groß, **Serifenschrift**, weiß, zentriert
4. **Anleitungstext** – groß, **grau**, zentriert, mehrzeilig.
   Die eingebetteten Mengen sind **nicht hervorgehoben** (gleiche Farbe wie der
   Text) und Einheiten sind **ausgeschrieben**:
   „500 **Gramm** Rinderhack (oder gemischt) mit 1 Zwiebel, fein gerieben,
   2 Knoblauchzehen, gepresst, 3 **Esslöffel** Paniermehl …,
   1,5 **Teelöffel** Salz und 0,5 Teelöffel Pfeffer gut durchkneten.
   15 Minuten ruhen lassen.“
   → Dezimalzahlen mit Komma („1,5“, „0,5“), **keine Brüche**
5. **Timer-Anzeige**: „15 Minuten“ – sehr groß, **Serifenschrift**, weiß,
   als Wort, **nicht** im Format mm:ss
6. **Play-Knopf**: großer runder Knopf (dunkelgrau) mit weißem ▶ darunter
   (Verhalten nach dem Antippen **nicht gesehen**)
7. **Fußleiste**: links „Zurück“ (dunkelgrau, pillenförmig – auf Schritt 1
   **ausgegraut/deaktiviert**), Mitte grau „1 von 7“, rechts „Weiter“
   (**hell/weiß mit schwarzer Schrift**, pillenförmig)

**Bild 3 – Kochmodus, letzter Schritt (`docs/vorbild/03_kochmodus_letzter_schritt.png`)**
- Gleicher Aufbau wie Bild 2
- Fortschrittsbalken jetzt am **letzten** Punkt
- Titel „Backen“, Text, „40 Minuten“, Play-Knopf
- Inhalt ist **vertikal zentriert** (kürzerer Text → mehr Abstand oben)
- „Zurück“ jetzt **aktiv** (hellere Schrift)
- Mitte „7 von 7“, rechts statt „Weiter“ der Knopf **„Fertig“**

**Bild 4 – Rezeptkarte aufgeklappt, Desktop (`docs/vorbild/04_desktop_rezeptansicht.png`, Fotos durch Platzhalter ersetzt)**
Die ausgeklappte Vollansicht der Karte (Claude im Browser, Dunkelmodus). Zeigt,
was auf dem iPhone hinter dem Pfeil `>` liegt. **Gefällt dem Nutzer sehr – direktes
Vorbild für die Rezept-Übersicht (4.1).** Von oben nach unten:
1. **Bildercollage** wie in Bild 1 (drei Bilder nebeneinander, Quell-Domain unten)
2. **Titel** groß, weiß, fett; darunter **Beschreibung** in einer grauen Zeile
3. **Aktionszeile** (eine Zeile):
   - links der **Portionen-Regler**: kleiner quadratischer `−`-Knopf, Zahl `4`,
     kleiner quadratischer `+`-Knopf, daneben grau „Portionen“
     (dunkelgraue Knöpfe mit leicht abgerundeten Ecken, **nicht** pillenförmig)
   - rechts vier kleine Symbol-Knöpfe ohne Beschriftung: **Bearbeiten**
     (Stift), **Teilen/Export** (Pfeil nach oben), **Drucken/Einheiten**
     (vermutlich, Symbol nicht eindeutig) und **Kopieren**
   - ganz rechts der Hauptknopf **„Mit dem Kochen beginnen“** (hell/weiß,
     schwarze Schrift, abgerundet, klein)
4. **„Zutaten“** als Abschnittsüberschrift (fett, weiß), darunter die
   **komplette Zutatenliste** – schlicht, eine Zeile pro Zutat, **ohne**
   Kasten, Aufzählungszeichen oder Checkbox, Format `Menge Einheit Name`
   („500 g Rinderhack (oder gemischt)“, „2 Knoblauchzehen, gepresst“).
   Auffällig: Löffelmaße erscheinen hier **englisch ausgeschrieben**
   („3 tablespoons“, „1 teaspoon“) und als **Brüche** („1½ teaspoons Salz“,
   „½ teaspoon Pfeffer“) – g/ml bleiben metrisch. Das ist eine Eigenheit der
   Claude-Karte und wird **nicht** übernommen (eigene App: deutsche Einheiten
   „EL“/„TL“, Dezimalkomma nach 4.6).
5. **„Schritte“** als Abschnittsüberschrift, darunter nummerierte Liste:
   - links **Nummer in einem kleinen dunkelgrauen Kreis**
   - Text beginnt mit dem **Schritttitel fett + Doppelpunkt** („**Köfte-Masse:**“),
     danach der Anleitungstext mit **eingebetteten, aufgelösten Mengen**
     (ebenfalls nicht hervorgehoben)
   - Schritte mit Timer enden mit „(15 Minuten **▶ 15:00**)“ – der Timer ist ein
     **kleiner Inline-Chip** mit Play-Symbol und Dauer im Format `mm:ss`,
     direkt im Fließtext
   - Schritte ohne Timer haben keinen Chip (**damit gesehen**: Schritt ohne Timer
     in der Liste)
6. **„Notizen“** in einem eigenen, etwas helleren **abgerundeten Kasten**,
   Überschrift fett, Text grau
7. Ganz unten rechts klein grau „Ergebnisse aus dem Web“ (Quellenhinweis zu den
   Bildern)

**Nicht gesehen (selbst gestalten):** laufender/abgelaufener Timer, Schritt ohne
Timer **im Kochmodus**, Bildschirm nach „Fertig“, Wischgesten, heller Modus,
Verhalten der Symbol-Knöpfe, Einheiten-Umschalter metrisch/US (nicht sichtbar).

**Beispiel Platzhalter-Auflösung (Schritt s6, 4 Portionen):**
„**1 EL Tomatenmark** und **1 EL Paprikamark (Biber Salçası)** in **400 ml heißes
Wasser** glatt rühren …“
Bei 8 Portionen: „**2 EL Tomatenmark** … in **800 ml heißes Wasser** …“

---

## 4. Soll-Zustand: Darstellung und Bedienung in der eigenen App

> **Grundsatz Optik:** Look aus 3.4 übernehmen – Dunkelmodus, Serifenschrift
> für Titel und Zeiten, zentrierter Kochmodus, Punkte-Fortschritt, pillenförmige
> Knöpfe (Hauptaktion hell, Nebenaktion dunkel). Abweichungen davon sind unten
> ausdrücklich genannt.
>
> **Bilder:** Die Fotos in der Claude-Karte stammen von fremden Webseiten.
> Die App verwendet nur **eigene Fotos** oder das Bild aus der importierten
> Quelle des jeweiligen Rezepts (mit Quellenangabe) – keine fremden Fotos
> unerlaubt übernehmen.
>
> Ab hier: **Vorgaben für die eigene App.** Sie bauen die Karte aus Abschnitt 3
> nach und ergänzen, was dort fehlt oder nur angedeutet ist. Wo Details nicht
> aus der Claude-Karte stammen, sind sie als *(Vorschlag)* markiert.

### 4.0 Grundportionen beim Anlegen festlegen (Pflicht!)

**Sehr wichtig:** Jedes Rezept braucht eine verlässliche Angabe, **für wie viele
Personen das Grundrezept gedacht ist.** Alle Umrechnungen (Portionen-Regler,
Einkaufsliste, Kochzeiten-Statistik) bauen darauf auf. Ist sie falsch, ist jede
umgerechnete Menge falsch.

**Beim manuellen Anlegen**
- **Erstes Eingabefeld** nach dem Titel – noch **vor** den Zutaten:
  „Für wie viele Personen ist dieses Rezept?“ mit `−  [ 4 ]  +`
- **Pflichtfeld**, ganze Zahl ≥ 1, ohne Angabe kann nicht gespeichert werden
- Optional andere **Mengeneinheit** statt „Personen“: z. B. „Stück“
  (12 Muffins), „Blech“, „Glas“, „Laib“ – Anzeige dann „Für 12 Stück“
- Hinweis direkt am Feld: „Gib die Mengen der Zutaten genau für diese Anzahl ein.“

**Beim Import (Link, PDF, Foto)**
- Portionsangabe aus der Quelle übernehmen (Link-Import: `recipeYield`;
  PDF/Foto: KI sucht nach „für 4 Personen“, „4 Portionen“, „ergibt 12 Stück“ …)
- **Immer bestätigen lassen**, bevor gespeichert wird: Vorschau mit
  „Erkannt: **für 4 Personen** – stimmt das?“ und änderbarem Feld
- Wurde **nichts erkannt** → Feld leer und rot markiert, Nutzer **muss** eintragen
- **HelloFresh-Sonderfall:** Die Karten enthalten Zutatenmengen für mehrere
  Personenzahlen nebeneinander (typisch 2 und 4 Personen). Die KI soll die Spalte
  für **eine** Personenzahl übernehmen und genau diese als Grundportionen setzen;
  im Zweifel nachfragen, welche Spalte gemeint ist.

**Nachträglich ändern** – zwei klar getrennte Aktionen im Editor:
1. **„Grundportionen korrigieren“** – nur die Zahl ändert sich, Zutatenmengen
   bleiben (wenn die Angabe beim Anlegen falsch war)
2. **„Rezept auf neue Grundmenge umrechnen“** – Zahl **und** alle gespeicherten
   Mengen werden umgerechnet (z. B. Familienrezept dauerhaft von 4 auf 6 Personen)
- Vor dem Speichern Sicherheitsabfrage mit Vorher/Nachher-Beispiel
  („500 g Rinderhack → 750 g“)

**Anzeige**
- Übersicht und Karte zeigen immer **„Für 4 Personen“** (wie im Vorbild)
- Wird im Regler eine andere Zahl gewählt, zusätzlich klein:
  „Grundrezept: 4 Personen“, damit die Herkunft der Mengen klar bleibt

### 4.1 Rezept-Übersicht (Ansicht vor dem Kochen)
**Optisches Vorbild ist Bild 4** (ausgeklappte Desktop-Ansicht, 3.4): Portionen-
Regler und Aktionen in einer Zeile unter dem Titel, schlichte Zutatenliste,
nummerierte Schritte mit fettem Titel und Timer-Chip im Text, Notizen im Kasten.
Auf schmalen Bildschirmen bricht die Aktionszeile in zwei Zeilen um.

Reihenfolge von oben nach unten:
1. **Bild** des Gerichts (falls vorhanden) *(Vorschlag)*
2. **Titel** groß, darunter **Beschreibung** in einer Zeile
3. **Infozeile** *(Vorschlag)*: Gesamtzeit = Summe aller Timer
   (Köfte: 15 + 8 + 5 + 40 = 68 min Wartezeit), Anzahl Schritte
4. **Portionen-Regler**: `−  [ 4 Portionen ]  +`
   - Schrittweite 1, Minimum 1
   - Änderung wirkt sofort auf Zutatenliste **und** Schritttexte
   - Knopf „zurücksetzen“ auf Grundportionen *(Vorschlag)*
5. **Einheiten-Schalter** metrisch / US
6. **Zutatenliste**
   - Format: `Menge Einheit Name`, z. B. `500 g Rinderhack (oder gemischt)`
   - Stückzutaten: `2 Knoblauchzehen, gepresst`
   - Menge und Einheit fett, Name normal *(Vorschlag)*
   - Checkbox zum Abhaken beim Bereitstellen *(Vorschlag)*
   - Knopf **„Einkaufen“** → öffnet das Einkaufsfenster (Abschnitt 4.2)
7. **Schrittliste** (kompakt): Nummer, Titel, Text mit aufgelösten Mengen,
   Timer-Knopf mit Dauer (z. B. „⏱ 15:00“)
8. **Notizen**
9. Großer Knopf **„Kochmodus starten“**

### 4.1a Rezeptbild und Ausdruck (Nutzerwunsch 13.12.2026)
- Jedes Rezept kann ein **Bild** haben – entweder
  - **eigenes Foto** (Upload im Editor, z. B. vom fertigen Gericht), oder
  - **Bild aus dem Netz**: beim Link-Import das Bild der Quelle, oder eine
    Bild-Adresse im Editor einfügen (nur Bilder, die man verwenden darf).
    Web-Bilder werden beim Speichern **einmal lokal gespeichert** (bleibt
    erhalten, Druck ohne Internet); die Herkunft steht in `bild_quelle` und
    wird **immer als Quellenangabe** gezeigt und mitgedruckt.
- **Druckansicht** (Drucken-Knopf oder Browser-Druck, auch als PDF):
  heller Hintergrund, Bild oben (max. ca. 85 mm hoch), Titel in Serifenschrift,
  Beschreibung, Infozeile, Zutaten und Schritte in **zwei Spalten**
  (Zutaten schmal links), Notizen im Kasten, unten Quelle und Bildnachweis.
  Gedruckt wird die gerade gewählte Portionenzahl. Bedienelemente, Timer-Leiste
  und Statistik werden ausgeblendet.

### 4.2 Einkaufsfenster – schnell für mehr oder weniger Personen umrechnen

**Zweck:** Vor dem Einkauf in Sekunden festlegen, für wie viele Personen gekocht
wird, und die passende Einkaufsliste erzeugen. Wird **selbst gebaut**,
unabhängig davon, was Mealie oder Tandoor anbieten.

**Öffnen**
- Knopf „Einkaufen“ in der Rezept-Übersicht und auf der Rezeptkarte
- Öffnet sich als **Fenster von unten** (Bottom Sheet) über dem Rezept,
  im gleichen dunklen Look wie der Kochmodus

**Aufbau von oben nach unten**
1. Rezepttitel + klein „Grundrezept: 4 Personen“
2. **Personen-Auswahl, groß und schnell bedienbar:**
   - Schnellwahl-Knöpfe `1` `2` `4` `6` `8` `10` (pillenförmig, aktiver hell)
   - darunter Feinregler `−  [ 5 Personen ]  +` für jede andere Zahl
   - Einheit aus dem Rezept („Personen“, „Stück“, „Blech“ …)
3. **Zutatenliste, live umgerechnet** – ändert sich sofort beim Tippen auf eine
   Personenzahl, ohne Laden
   - je Zeile: Checkbox, Menge + Einheit (fett), Name
   - alle Zutaten sind **vorausgewählt**
   - Abwählen = „habe ich schon da“
   - **Grundvorrat** (Salz, Pfeffer, Öl, Gewürze …) ist standardmäßig
     **abgewählt** und ausgegraut; welche Zutaten zum Grundvorrat zählen,
     ist in den Einstellungen pflegbar
4. **Einkaufsgerechtes Aufrunden** *(Vorschlag, abschaltbar)*:
   - Stückzutaten immer auf ganze Stück aufrunden (2,5 Zwiebeln → 3)
   - kleine Mengen sinnvoll runden (z. B. 375 g → 400 g)
   - die exakte Rezeptmenge bleibt klein daneben sichtbar („375 g für das Rezept“)
5. **Zielliste wählen**: Auswahl der HA-To-do-Liste (z. B. „Einkaufsliste“);
   die zuletzt gewählte Liste wird gemerkt
6. **Großer Knopf** (hell, pillenförmig): „7 Zutaten auf die Einkaufsliste“
   – Zahl passt sich der Auswahl an
7. Nebenaktion (dunkel): „Als Text teilen“ (z. B. per WhatsApp)

**Format auf der Einkaufsliste**
- `500 g Rinderhack (oder gemischt)` – optional mit Rezeptname in der
  Beschreibung („für İzmir Köfte, 6 Personen“)

**Mehrere Rezepte** *(Stufe 4, Wochenplan)*
- Mehrere Rezepte nacheinander oder aus dem Wochenplan ins Fenster legen,
  **jedes mit eigener Personenzahl**
- Gleiche Zutaten mit gleicher Einheit werden **zusammengerechnet**
  (2 × Zwiebeln → „4 Zwiebeln“); bei unterschiedlichen Einheiten getrennte Zeilen
- Steht eine Zutat schon auf der HA-Einkaufsliste, Menge ergänzen statt doppelt
  anlegen

**Erwachsene und Kinder getrennt auswählen**

Kinder essen je nach Alter deutlich weniger als Erwachsene. Statt nur „Personen“
kann man im Einkaufsfenster (und im Portionen-Regler des Kochmodus) auf
**„Erwachsene + Kinder“** umschalten:

```
Erwachsene        −  [ 2 ]  +
Kinder 1–3 J.     −  [ 1 ]  +
Kinder 4–6 J.     −  [ 1 ]  +
Kinder 7–9 J.     −  [ 0 ]  +
Kinder 10–12 J.   −  [ 0 ]  +
Jugendliche 13+   −  [ 0 ]  +
──────────────────────────────
≈ 3 Portionen
```

**Standard-Faktoren** (Faustregel nach dem ungefähren Energiebedarf von
Kindern im Vergleich zu Erwachsenen; in den Einstellungen änderbar):

| Gruppe            | Faktor | Bemerkung                                |
|-------------------|--------|------------------------------------------|
| Kinder 1–3 Jahre  | 0,4    |                                          |
| Kinder 4–6 Jahre  | 0,5    |                                          |
| Kinder 7–9 Jahre  | 0,75   |                                          |
| Kinder 10–12 Jahre| 0,9    | fast volle Portion                       |
| Jugendliche 13+   | 1,0    | **volle Esser**; optional 1,25 für Vielesser |
| Erwachsene        | 1,0    |                                          |

- **Ab ca. 13 Jahren zählen Kinder als volle Esser.** Jugendliche im Wachstum
  essen oft sogar mehr als Erwachsene – dafür optional Faktor 1,25.
- Berechnung: `portionen = Σ (anzahl × faktor)`, das Ergebnis wird auf
  **0,5 gerundet** und als „≈ 3 Portionen“ angezeigt; die Mengen werden mit dem
  ungerundeten Wert umgerechnet, das einkaufsgerechte Aufrunden (oben) greift
  danach.
- Unter der Summe erklärend: „2 Erwachsene + 2 Kinder (1–3 und 4–6 J.)“.
- **Haushalt speichern** *(Vorschlag)*: Zusammensetzung einmal als Profil
  ablegen (z. B. „Familie“, „Familie + Oma & Opa“) und per Antippen auswählen.
  Profile speichern nur **Altersgruppe und Anzahl**, keine Namen oder
  Geburtsdaten. Da Kinder älter werden, einmal im Jahr Hinweis „Passt die
  Altersgruppe noch?“.
- Die Faktoren sind **Richtwerte**, keine Ernährungsempfehlung – jede Familie
  passt sie an, wie sie es braucht.

**Verbindung zum Kochmodus**
- Die im Einkaufsfenster gewählte Personenzahl wird beim Rezept **gemerkt** und
  ist beim späteren „Kochen starten“ schon eingestellt – man kocht also genau
  die Menge, die man eingekauft hat.

### 4.3 Kochmodus (Kernfunktion)
- **Ein Schritt pro Bildschirm**, Vollbild, große Schrift (für Tablet aus
  1–2 m Entfernung lesbar)
- **Kopfzeile** wie im Vorbild: ✕ links, Rezepttitel mittig, darunter
  Punkte-Fortschritt (aktiver Schritt als Balken); Punkte antippbar zum
  direkten Springen *(Vorschlag)*
- **Fußleiste** wie im Vorbild: „Zurück“ (dunkel, auf Schritt 1 deaktiviert) –
  „3 von 7“ – „Weiter“ (hell); auf dem letzten Schritt „Fertig“
- **Text** des Schritts, bereits auf die gewählte Portionenzahl umgerechnet,
  Einheiten **ausgeschrieben** wie im Vorbild („500 Gramm“, „3 Esslöffel“).
  **Abweichung vom Vorbild:** eingebettete Mengen **weiß/fett hervorheben**
  (im Vorbild gleiche graue Farbe wie der Text – beim Kochen schlechter erfassbar)
- **Timer-Anzeige** wie im Vorbild groß als Wort („15 Minuten“) mit rundem
  Play-Knopf; **sobald er läuft**, Countdown im Format `mm:ss` *(Vorschlag)*
- **Zutaten dieses Schritts** als Liste/Chips über oder unter dem Text –
  automatisch aus den Platzhaltern im Text abgeleitet *(Vorschlag)*
- **Timer-Knopf**, wenn der Schritt einen Timer hat: „⏱ 8 min starten“
- **Navigation**: Knöpfe „Zurück“ / „Weiter“, zusätzlich Wischen links/rechts
- **Bildschirm bleibt an** (Wake Lock API)
- **Letzter Schritt** → Abschlussbildschirm „Guten Appetit!“ mit den Notizen
  *(Vorschlag)*
- Portionenzahl aus der Übersicht wird übernommen und ist im Kochmodus über
  ein kleines Menü änderbar *(Vorschlag)*

### 4.4 Timer
- Dauer aus `timer_sekunden`, Anzeige `mm:ss` (ab 1 h: `h:mm:ss`)
- Bedienung: Start, Pause, Fortsetzen, Zurücksetzen, ±1 min *(Vorschlag)*
- **Timer-Name = Schritttitel** (wie in der Claude-Karte)
- **Mehrere Timer gleichzeitig** möglich (z. B. Kartoffeln + Köfte);
  laufende Timer bleiben in einer **Leiste** sichtbar, auch wenn man zu
  anderen Schritten wechselt; Antippen springt zum Schritt *(Vorschlag)*
- Timer laufen **serverseitig als HA-Timer-Entitäten** weiter, auch wenn das
  Tablet gesperrt oder die Seite geschlossen wird
- Bei Ablauf:
  - Ton + Vibration im Browser
  - HA-**TTS-Ansage**: „Timer *Backen* ist abgelaufen.“
  - HA-**Push** aufs Handy
  - optional **Licht** blinken lassen – durch eigenes Aus-/Einschalten
    (5×, danach alter Zustand per `scene.create`), **nicht** mit `flash`: das
    ignorieren WiZ/WLED (Ralfs Lampen) stillschweigend (2.2.1)
  - Was davon passiert, ist in den Einstellungen wählbar

### 4.5 Kochzeiten aufzeichnen („Wie lange brauche ich wirklich?“)

**Hintergrund:** Zeitangaben in Rezepten sind oft zu knapp bemessen. Die App soll
messen, wie lange ein Gericht **in der eigenen Küche** tatsächlich dauert, und
diese echten Zeiten künftig anzeigen.

**Aufzeichnung (läuft automatisch im Kochmodus):**
- Mit „Kochmodus starten“ beginnt eine **Kochsitzung** mit Startzeit.
- Für **jeden Schritt** werden Beginn und Ende gespeichert (Wechsel per „Weiter“).
  Geht man zurück zu einem Schritt, zählt die Zeit dort weiter dazu.
- **Timer** werden mitgeschrieben: geplante Dauer, tatsächliche Laufzeit,
  Verlängerungen (z. B. „+5 min“ beim Backen) und ob der Timer vorzeitig
  gestoppt wurde.
- **Pause-Knopf** für Unterbrechungen (Telefon, Kinder …): Pausenzeit wird
  getrennt erfasst und nicht als Kochzeit gezählt.
- Mit dem Abschlussbildschirm endet die Sitzung. Mitgespeichert werden
  **Datum, Portionenzahl, Gesamtzeit, aktive Arbeitszeit** (Schritte ohne
  laufenden Timer) und **Wartezeit** (Timer laufen).
- Am Ende kurze Abfrage: **Sitzung speichern / verwerfen** (z. B. wenn man
  nebenbei etwas anderes gemacht hat), optional **Notiz** („Ofen braucht 10 min
  länger“) und **Bewertung** 1–5 Sterne.
- Sitzungen lassen sich nachträglich ansehen, korrigieren und löschen.

**Anzeige in der Rezept-Übersicht:**
- Neben der Rezept-Angabe die eigene Zeit, z. B.
  `Rezept: ca. 70 min · Bei dir: ø 1 h 35 min (3× gekocht)`
- Aufschlüsselung: aktive Arbeitszeit vs. Wartezeit
- Letzte Zeit, schnellste, langsamste Zeit
- Bei abweichender Portionenzahl Hinweis „gemessen bei 4 Portionen“

**Anzeige im Kochmodus:**
- Pro Schritt dezent die eigene Durchschnittszeit, z. B.
  „Bei dir meist 12 min (Rezept: 8 min)“
- Laufende Gesamtzeit der Sitzung in der Kopfzeile
- Bei Timern Vorschlag: „Du hast hier zuletzt 45 statt 40 min gebraucht –
  Timer auf 45 min stellen?“

**Planungshilfe *(Vorschlag)*:**
- „Wann muss ich anfangen?“ – Wunsch-Essenszeit eingeben, die App rechnet mit
  der **eigenen** Durchschnittszeit rückwärts (z. B. „Essen um 18:30 →
  um 16:55 anfangen“) und kann eine HA-Erinnerung setzen.
- Beim Wochenplan wird die eigene Zeit statt der Rezeptangabe verwendet.

**Home Assistant *(Vorschlag)*:**
- Sensor „Kochen aktiv“ (an/aus) und aktuelles Rezept/Schritt – z. B. für
  Dunstabzug, Küchenlicht oder eine Anzeige „Essen in ca. 25 min“ auf anderen
  Dashboards.

### 4.6 Mengen umrechnen und anzeigen *(Vorschlag)*
- Skalierung: `angezeigte_menge = menge × gewählte_portionen / grund_portionen`
- Deutsche Zahlenschreibweise: Komma als Dezimaltrennzeichen
- Rundung:
  - **bei der Grundportionenzahl gar nicht runden**, die Menge steht genau wie im
    Rezept da (Ralf, 26.12.2026: 0,5 g Hefe wurden zu 1 g, 325 ml Wasser zu 330)
  - g und ml umgerechnet: unter 1 auf 0,01, unter 10 auf 0,1, sonst auf 1 runden;
    kg und l ebenso genau (1,325 kg)
  - Einkaufsfenster: unter 10 g/ml wird nicht aufgerundet
  - TL, EL, Tasse und Stückzahlen: auf ¼ runden (unter ¼ auf 0,01); Anzeige wie im Vorbild als
    Dezimalzahl mit Komma („1,5“, „0,5“) – Brüche (½, ¼, ¾) als Option in den
    Einstellungen
  - Prise: ganze Zahl, mindestens 1
- Automatischer Einheitenwechsel: ab 1000 g → kg, ab 1000 ml → l
- US-Umrechnung: g → lb/oz, ml → cup/fl oz; TL/EL/Stück bleiben,
  g und ml unter 10 ebenfalls

### 4.7 Sonderfälle
- Platzhalter mit unbekannter ID → als Klartext `{0099}` stehen lassen und im
  Editor warnen
- Zutat, die in keinem Schritt vorkommt → nur in der Zutatenliste zeigen
  (z. B. Beilagen)
- „optional“ im Namen → in der Liste ausgegraut anzeigen *(Vorschlag)*

### 4.8 Windows-Version ohne Home Assistant (Nutzerwunsch 13.12.2026, Stufe 6)

> **Umzug 15.12.2026 (Ralf):** Startprogramm, Build, Installer und
> Release-Workflow der Windows-Version liegen jetzt im privaten Repo
> `darkwulf183/grannys-kitchen-box-windows`, mit eigenen Versionen und
> Releases. Dieses Repo und seine Releases enthalten nur noch das Add-on.
> Der **App-Code bleibt hier** (eine Code-Basis): das Windows-Repo holt sich
> beim Bauen einen Tag dieses Repos (`config.yaml` → `app_version` dort).
> Darum hier nichts entfernen, was die Windows-Version braucht
> (`KOCHBUCH_MODUS=windows`, `modus` in `/api/info`, Ausblenden der
> HA-Bereiche, Ton bei Timer-Ablauf, `/api/import/vormerken`, `#/datei/<id>`).

**Ziel:** Granny's Kitchen Box auch ohne Home Assistant nutzen – als
eigenständiges Programm für Windows, z. B. für Familie und Freunde, die nur
kochen wollen.

**Form**
- Eine **Installationsdatei bzw. .exe** (z. B. mit PyInstaller gebaut), die den
  App-Server im Hintergrund startet und die Oberfläche öffnet – im eigenen
  Fenster (z. B. pywebview mit WebView2) oder ersatzweise im Standard-Browser
  *(Vorschlag: eigenes Fenster, Browser als Rückfall)*
- Gleicher Code wie das Add-on (`kochbuch/app`), keine zweite Code-Basis;
  ein Startmodus „Windows“ statt „Add-on“/„Docker“
- Daten liegen im Benutzerordner (z. B. `%APPDATA%\Granny's Kitchen Box`),
  bleiben bei Updates erhalten
- Startmenü-Eintrag und Desktop-Verknüpfung mit dem App-Logo; nur ein Fenster
  gleichzeitig (zweiter Start holt das vorhandene Fenster nach vorn)
- Server lauscht nur auf `127.0.0.1` auf einem freien Port – nicht im Netz
  erreichbar *(Vorschlag: optional „Im Heimnetz freigeben“, damit Handy/Tablet
  mitbenutzen können)*
- Gebaut per GitHub-Actions-Workflow im Windows-Repo; die .exe hängt an
  dessen Release

**Was bleibt (alles außer HA)**
- Rezepte anlegen, Link-Import, **KI-Import** (eigener API-Key in den Einstellungen)
- Rezept-Übersicht, Portionen, **Rezept drucken mit Bild** (4.1a)
- **Kochmodus** mit Timern – Timer laufen im lokalen Server, Ablauf mit
  **Ton** (und Windows-Benachrichtigung *(Vorschlag)*)
- Einkaufsfenster inkl. Erwachsene + Kinder; **Einkaufsliste drucken** und
  „Als Text teilen“/kopieren
- Kochbücher, Wochenplan, Suche, Tags, Kochzeiten, Sicherung/Export

**Was wegfällt**
- HA-Timer, TTS-Ansage, Push aufs Handy, Licht-Signal
- HA-To-do-Liste und Wochenplan als HA-Kalender (Kalender-Hinweis wird ohne
  HA ausgeblendet; der Feed `api/plan.ics` bleibt erreichbar)
- HA-Bereich in den Einstellungen wird ausgeblendet, statt Fehlermeldungen
  zu zeigen

**Neu dafür (nützt auch dem Add-on)**
- **Einkaufsliste drucken**: Druckansicht des Einkaufsfensters (ein und
  mehrere Rezepte) – heller Hintergrund, Checkboxen zum Abhaken auf Papier,
  nach Zutat sortiert, oben Rezepte + Personenzahl
- Sicherung aus dem Add-on in die Windows-Version einspielen (und umgekehrt)
  funktioniert über die vorhandene Sicherungs-ZIP

**Offen**
- Signieren der .exe (sonst Windows-SmartScreen-Warnung beim ersten Start)
- Automatische Update-Prüfung gegen die GitHub-Releases *(Vorschlag)*

### 4.9 Hell- und Dunkelmodus (Nutzerwunsch 13.12.2026, Version 1.5.0)
- Einstellung **Farbschema**: Automatisch / Hell / Dunkel (`thema`: auto|hell|dunkel),
  unter Einstellungen → Anzeige; wirkt sofort beim Umschalten
- **Add-on:** „Automatisch“ richtet sich nach dem **Design der HA-Oberfläche**
  (Profil → Design). Die App liest im Ingress-iframe (gleiche Adresse wie HA)
  die Farbe `--primary-background-color` der HA-Seite, ersatzweise
  `selectedTheme` aus dem Browserspeicher, und prüft alle 2 s auf Änderungen
- **Windows/Browser:** „Automatisch“ folgt dem System (`prefers-color-scheme`),
  Hell/Dunkel per Schalter in den Einstellungen
- Dunkel bleibt der Look des Vorbilds; Hell: warmes Off-White `#f6f4f0`, weiße
  Karten, Hauptknopf dunkel. Druckansichten sind immer hell

### 4.10 Release 2.0 – Überblick (Nutzerwunsch 15.12.2026)

Ralf hat am 15.12.2026 entschieden: **alles aus der Planungsliste in einem
Release 2.0**, Fehlerkorrekturen danach in 2.0.x. Die Planungsliste lag in
den Projektdateien (nicht im Repo); ihr Inhalt steht verbindlich in 4.10–4.16.
Grundsätze für alle Teile:
- **Abwärtskompatibel:** Das Add-on ist bei Ralf produktiv. Nur additive
  Migrationen (neue Spalten/Tabellen), Slug `ha_kochbuch` bleibt.
- **Vor der Umstellung automatisch sichern:** Beim ersten Start von 2.0 legt
  die App `sicherungen/vor-2.0-<Zeit>.zip` an (gleiches Format wie
  „Sicherung herunterladen“), erst danach werden Rezepte umgestellt.
- **KI-Funktionen** laufen über die vorhandene anbieterneutrale Schnittstelle
  (Abschnitt 6) und zeigen **immer eine Vorschau**, nichts wird ungefragt
  gespeichert. Ohne KI-Dienst funktioniert alles Wichtige mit festen Regeln.
- **Keine fremden Fotos aus dem Internet** – auch nicht in Hilfe und README
  (dort nur eigene Screenshots der App).
- Gesundheitsangaben: **„Automatische Einschätzung, keine ärztliche
  Beratung“**; keine medizinischen Fragen, nur was der Nutzer selbst ankreuzt.

### 4.11 Lebensmittel-Datenbank (Grundlage)
- Jede Zutat bleibt `menge` / `einheit` / `name` (Format 3.3) und bekommt
  zusätzlich `lebensmittel` (Schlüssel) – daraus kommen Nährwerte, Allergene,
  Histamin-Einstufung, Stückgewicht, Dichte und **Abteilung im Laden**.
- Mitgeliefert: `app/seed/lebensmittel.tsv` (~280 Grundlebensmittel,
  **eigene gerundete Durchschnittswerte**, keine Kopie einer fremden
  Datenbank → keine Lizenzfrage). Nutzer können Werte ändern und eigene
  Lebensmittel anlegen (bleiben bei Updates erhalten), optional per KI schätzen.
- Zuordnung automatisch über Name, Synonyme, Mehrzahl und Wortteile.
  Offene Zutaten (`lebensmittel: null`) werden bei jedem Start und nach dem
  Speichern eines Lebensmittels neu zugeordnet (2.0.2), noch gelbe bei sicherem Treffer ersetzt (2.0.5); unbekannter Name im
  Editor-Feld → Fenster „Neues Lebensmittel“ mit KI-Schätzung.
  Unsichere Treffer → `pruefen: true`, im Editor gelb markiert, im
  Rezeptlisten-Filter „Zu prüfen“. `lebensmittel: ""` = bewusst ohne Zuordnung.
- Eine Zutat kann statt eines Lebensmittels auf eine **Gewürzmischung**
  verweisen (`rezept_id`) – deren Nährwerte und Allergene zählen dann mit.
- Einkaufsliste: gleiche Lebensmittel aus mehreren Rezepten zusammenzählen,
  **nach Abteilung sortieren** (abschaltbar), auch im Ausdruck.

### 4.12 Nährwerte, Nutri-Score, Fitness
- Kalorien, Eiweiß, Kohlenhydrate (davon Zucker), Fett (davon gesättigt),
  Ballaststoffe, Salz – **pro Portion und gesamt** für die gewählte
  Portionenzahl (Ralf: **sehr wichtig**). Umrechnung in Gramm über Einheit,
  Dichte (Löffel/ml), Stückgewicht und Packungswörter.
- Nicht berechenbare Zutaten werden genannt; Ergebnis gilt als zuverlässig,
  wenn höchstens ein Fünftel (mind. 1) fehlt.
- **Nutri-Score A–E** (vereinfachte Berechnung nach dem Schema von 2023),
  immer als „Schätzung“ gekennzeichnet; nicht für Gewürzmischungen.
- Diabetes: **BE (12 g KH) bzw. KE (10 g KH)** pro Portion.
- Makros als **Kreisdiagramm** (Energieanteile), automatische Schlagworte
  „High Protein“ (≥ 25 % Energie und ≥ 20 g Eiweiß/Portion), „Low Carb“
  (≤ 20 g KH/Portion), „unter 500 kcal“ – als Filter in der Rezeptliste.
- **Tagesziele** im Profil (kcal, Eiweiß, KH, Fett, Mahlzeiten pro Tag):
  Rezept zeigt „Für dein Ziel: 1,2 Portionen“ mit Knopf zum Einstellen;
  Wochenplan zeigt je Tag kcal pro Person gegen das Ziel.
- **Meal-Prep:** einmal kochen, Portionen auf gewählte Tage/Mahlzeit im
  Wochenplan verteilen.
- HA-Sensor `sensor.kochbuch_tagesbilanz` (kcal heute, Ziel, Rest,
  Mahlzeiten, nächstes Essen).

### 4.13 Profil und Ampel
Drei Stufen, Einstellungen → Mein Profil:
1. **Allergien** – 14 EU-Hauptallergene + eigene Einträge. Strengste Stufe,
   **rot**. Bei aktiven Allergien gelten nicht zugeordnete Zutaten als
   „nicht geprüft“ (gelb).
2. **Unverträglichkeiten** – Gluten, Laktose, Histamin (Lebensmittelliste
   verträglich / kleine Mengen / meiden, eigene Überschreibungen, eigene
   Auslöser), Diabetes (BE/KE). **Gelb**; „kleine Mengen“ nur als Hinweis.
3. **Mag ich nicht** – dezent markiert (♡), keine Warnung.
- Ampel am Rezept und als Punkt in der Liste, mit **betroffenen Zutaten**
  (auch aus verlinkten Mischungen). Filter „Passt zu meinem Profil“.
- **Ersatz vorschlagen** (gespeichertes Rezept per Knopf und beim Import in
  der Vorschau): feste Tabelle (z. B. glutenfreies Paniermehl, Haferdrink,
  Leinsamen statt Ei), optional per KI. Je Zutat Original/Ersatz wählen;
  **im Rezept ersetzen oder als Variante speichern** (`variante_von`,
  Original bleibt). Zutaten-IDs bleiben, Platzhalter im Text passen weiter.

### 4.14 Gewürze und Rubs
- **Gewürzschrank:** Liste aller Gewürze aus der Datenbank, „habe ich“ abhaken.
- **Rubs/Mischungen** sind Rezepte mit `art: "mischung"` (Einheit z. B.
  „Glas“), in anderen Rezepten als Zutat verlinkbar.
- **Würzempfehlungen** je Hauptzutat (Rind, Schwein, Geflügel, Fisch, Gemüse …),
  im Rezept unter „Würzen“ mit Markierung „schon drin“ / „im Schrank“.
- **Gewürzersatz:** Mischung vorschlagen, die mindestens zwei Einzelgewürze
  des Rezepts abdeckt (Menge in TL umgerechnet, fehlende/zusätzliche
  Gewürze genannt) – und umgekehrt „Rub selbst mischen“ aus Einzelgewürzen.
- KI-Import kann **Rubs per Foto** einlesen (Rezeptzettel, Etikett/Zutatenliste);
  geschätzte Mengen werden als unsicher markiert.

### 4.15 „Was koche ich heute?“
- Bis zu 3 Vorschläge aus den eigenen Rezepten. Bewertung: rote Ampel
  ausgeschlossen, gelb/„mag ich nicht“ abgewertet, lange nicht gekocht
  bevorzugt, passende Vorräte, verfügbare Zeit (eigene Kochzeit, sonst
  Timer + 5 min je Schritt), Nähe zum Kalorienziel.
- Vorräte eintippen oder **Kühlschrank fotografieren** (KI). Optional
  Wetter/Saison aus HA (`wetter_entitaet`).
- Mit KI: Begründung je Vorschlag und **neues Rezept vorschlagen** → öffnet
  als Entwurf zum Prüfen (Schlagwort „KI-Vorschlag“).
- Auch per HA/Sprache: `GET /api/ha/vorschlag`.

### 4.16 Home Assistant, Import aus anderen Apps, Hilfe
- **Kochstart-Benachrichtigung** für Gerichte im Wochenplan: Startzeit =
  Essenszeit − eigene Durchschnittszeit (sonst Schätzung). Zwei einzeln
  schaltbare Stufen: 1. Erinnerung mit frei wählbarem Vorlauf („bald
  anfangen“), 2. letzter Aufruf („jetzt anfangen, sonst reicht die Zeit
  nicht“). Per `notify` an die Push-Dienste, optional TTS, Ereignis
  `kochbuch_kochstart`. Jede Stufe nur einmal je Plan-Eintrag.
- **Essenszeiten** je Mahlzeit in den Einstellungen (Standard 8:00 / 12:30 /
  18:30), je Plan-Eintrag überschreibbar (`uhrzeit`); auch im Kalender-Feed.
- **REST für HA:** `GET /api/ha/heute` (Plan + Bilanz heute),
  `GET /api/ha/vorschlag`, `GET /api/ha/rezepte?q=` – Beispiele in `DOCS.md`.
- **Import aus anderen Apps** mit Vorschau und Auswahl: Mealie (Rezept-JSON
  oder Sicherungs-ZIP), Paprika (`.paprikarecipes`), Tandoor (Export-ZIP),
  Nextcloud Cookbook (Ordner-ZIP mit `recipe.json`), Copy Me That (HTML-ZIP),
  Plan to Eat (CSV). Fehlende Grundportionen rot, Pflichtbestätigung wie 4.0.
- **Import-Seite (Ralf, 22.12.2026, 2.2.1):** nur zwei Felder nebeneinander –
  links Foto/Handschrift/PDF, rechts Link + ein Datei-Knopf für `.granny` und
  Exporte anderer Apps (Erkennung automatisch).
- **Hilfe in der App** über „?“ (`#/hilfe/<thema>`) mit eigenen Screenshots
  (`static/hilfe/`), README überarbeitet.

### 4.17 YouTube-Import (Nutzerwunsch 18.12.2026, Version 2.1.0)
- YouTube-Link (watch, youtu.be, Shorts, Live) ins **gleiche Feld wie
  „Import aus Link“**. Titel, Kanal und Beschreibung kommen von der Videoseite
  (`ytInitialPlayerResponse`, einfacher Abruf mit Einwilligungs-Cookie).
- **Zwei Stufen (Ralf):**
  1. **Ohne KI** (kein Dienst eingerichtet oder Haken abgewählt): nur ein
     Rezept, das **in der Beschreibung** steht – Zutatenliste unter
     „Zutaten …“ (oder Block aus ≥ 3 Zeilen mit Mengen, auch „Mehl: 500 g“),
     Anleitung unter „Zubereitung …“, Portionen aus „für 4 Personen“.
     Ohne Anleitung ein Schritt „Zubereitung“ mit Hinweis. Ohne Zutatenliste
     klare Meldung „keine Zutatenliste gefunden“ + Hinweis auf KI.
  2. **Mit KI** (Standard, wenn eingerichtet): Beschreibung + **Transkript**
     (Untertitel/automatische Untertitel per **yt-dlp**) an
     `ki.json_anfrage` mit Schema wie beim Foto-Import; nur gesprochene
     Mengen/Zeiten in „unsicher“. Kein Transkript → nur Beschreibung, steht in
     der Vorschau. KI-Fehler → Rückfall auf Stufe 1, wenn möglich.
- **Immer Vorschau** mit `import_hinweise` (nicht gespeichert), Grundportionen
  bestätigen wie 4.0. Quelle = Video-Link, Notiz „Aus dem YouTube-Video … von
  Kanal“, Schlagwort „YouTube“.
- **Bild (Ralf, 24.12.2026, Version 2.3.0):** Das **Vorschaubild** des Videos
  (größtes aus `videoDetails.thumbnail`, sonst `hqdefault.jpg`) kommt nur als
  `bild_vorschlag` in die Vorschau; übernommen wird es erst mit **Haken**
  („Vorschaubild des Videos als Rezeptfoto übernehmen“, Standard aus). Dann
  `bild_quelle` = Video-Link, beim Speichern lokal abgelegt. Beim **Teilen als
  .granny-Datei bleibt es draußen** (`youtube.ist_youtube_bild` in
  `sicherung.rezept_export`); in der Sicherungs-ZIP bleibt es. Keine
  Standbilder aus dem Video. TikTok/Instagram bewusst nicht (Ralf: nur, wenn
  zuverlässig ohne Anmeldung – derzeit nicht).
- **yt-dlp aktuell halten:** im Image `yt-dlp[default]` + `deno`
  (JS-Laufzeit); zusätzlich aktualisiert die App yt-dlp höchstens alle 3 Tage
  beim Start nach `<daten>/werkzeuge/yt-dlp` (pip `--no-deps --target`,
  Tausch erst nach Erfolg; neuere Fassung hat Vorrang). Abschaltbar mit
  `KOCHBUCH_YTDLP_UPDATE=0`; nicht in der Windows-Version.
- **Unsicher:** ob YouTube vom HA-Host aus Untertitel herausgibt (direkter
  timedtext-Abruf liefert ohne PO-Token 0 Bytes) – erst beim ersten echten Test.

### 4.18 Fortschritt, Texterkennung, lokale KI (Nutzerwunsch 19.12.2026, Version 2.2.0)
- **Fortschrittsanzeige** bei KI-Foto-Import, Texterkennung und YouTube-Import
  (Ralf: auch im Add-on): Schritte mit ✓ und laufender Uhr je Schritt und
  insgesamt, **keine Prozent** (Dauer der KI ist nicht vorhersagbar).
  Frontend schickt `vorgang` (zufällige ID) mit und fragt jede Sekunde
  `GET /api/import/fortschritt/<id>`; das Backend meldet über
  `fortschritt.melden()` (ContextVar, kein Durchreichen), auch Nachbessern
  („Versuch 2 von 3“) und Ersatz-Dienst.
- **Texterkennung ohne KI** (`texterkennung.py`, `POST /api/import/texterkennung`):
  PDFs mit Text direkt (pypdfium2), Fotos/Scan-Seiten per **Tesseract**
  (deu+eng; Add-on/Docker im Image, Windows per Häkchen im Setup, Pfad über
  `KOCHBUCH_TESSERACT` oder PATH). Auswertung mit denselben Regeln wie
  YouTube ohne KI. Nicht Zugeordnetes → kompletter Text in die Notizen.
  Handschrift: nur mit KI. `/api/info` liefert `texterkennung`.
- **Lokale KI** (`lokale_ki.py`): Windows-Setup legt bei Häkchen „Lokale KI“
  `lokale-ki.json` ({"modell": …}, Modell nach Hardware) in den Datenordner;
  die App lädt das Modell beim Start per Ollama-`/api/pull` (Fortschritt in
  GB, `GET /api/lokale-ki`), versucht ohne `-instruct`, falls der Tag fehlt,
  und trägt Ollama ein: als Haupt-Dienst, wenn keiner da ist, sonst als
  Ersatz-Dienst. Auch per Knopf „Modell in Ollama laden“ (Einstellungen,
  `POST /api/lokale-ki/laden`). Ollama-Zeitlimit 20 min.

### 4.19 Papierkorb (Nutzerwunsch 25.12.2026, Version 2.4.7)
- Gelöschte Rezepte liegen **30 Tage** im Papierkorb (Ralf), danach löscht die
  App sie endgültig. Zurückholen und sofortiges endgültiges Löschen von Hand
  (Startseite → Papierkorb, `#/papierkorb`).
- Löschen setzt nur `rezepte.geloescht` (Zeitpunkt, UTC). Fotos, Kochzeiten,
  Kochbücher und Wochenplan-Einträge bleiben, beim Zurückholen ist alles wieder da.
  `db.alle()`/`db.holen()` liefern den Papierkorb **nicht**; eigene SQL-Abfragen
  auf `rezepte` brauchen `geloescht IS NULL`.
- Endgültig löschen (`papierkorb.py`) entfernt auch Kochzeiten und Fotos, außer
  ein anderes Rezept nutzt das Foto noch. Aufräumen läuft in `hintergrund.py`.
- Die Sicherungs-ZIP enthält den Papierkorb nicht. Liegt ein Rezept aus der
  Sicherung im Papierkorb, holt das Einspielen es von dort zurück.

### 4.20 Startseite, Filter, KI-Lampe, Hilfe (Nutzerwunsch 29./30.12.2026, Version 2.5.0)
- **Startseite:** Haken „Kochbücher anzeigen“ (`startseite_kochbuecher`, Standard **an**): zeigt
  die Kochbücher **anstatt** der Rezepte, Kochbuch öffnen = `#/kochbuch/<id>`. Ohne Haken alle
  Rezepte. Suche und Filter auf der Startseite gehen immer über alle Rezepte.
- **Standard-Kochbuch:** immer da, umbenennbar, nicht löschbar (`kochbuecher.standard`, Startname
  „Meine Rezepte“). Rezepte ohne (vorhandenes) Kochbuch gehören automatisch dazu; das wird
  berechnet (`imKochbuch` in `hilfen.js`) und **nicht** in `kochbuch_ids` gespeichert.
- **Filter** alle hinter einem Knopf, je mit Symbol und Beschriftung; mehrere = UND.
- **KI-Lampe** auf der Import-Seite über `GET /api/ki/status` (`ki.status`): fragt nur die
  Modell-Liste ab, kostenlos. Ein leeres Guthaben erkennt sie nicht. Ohne KI unten kleine rote Info.
- **Kosten-Info** groß beim ersten Öffnen (`kosten_hinweis_gesehen`), nicht im Kochmodus.
- **API-Key-Anleitungen** in `static/kianbieter.js`, benutzt in Einstellungen und Hilfe. Links und
  Schritte werden **einmal im Monat geprüft** (geplante Aufgabe im Projekt; gemeldet wird nur, wenn
  etwas nicht mehr passt), danach `GEPRUEFT` anpassen.
- **Hilfe** für Leute ohne PC-Erfahrung: kurze Sätze, Fachwörter erklären. Ton (Ralf bestätigt): „Ein
  API-Key ist wie ein persönlicher Schlüssel. …“. Themen-Kürzel nicht umbenennen (werden verlinkt).

### 4.21 Geplant: Kopplung Add-on ↔ Windows-Version (Version 2.6) – noch nicht umgesetzt
> Planung vom 25.12.2026. **Erst bauen, wenn Ralf es ausdrücklich sagt.**

**Von Ralf festgelegt**
- Ziel: auf beiden Systemen **die gleichen Rezepte**; am PC muss man Home
  Assistant dafür nicht im Browser öffnen.
- Weg: **Abgleich** zwischen Add-on und Windows-Version (nicht nur ein Fenster
  auf das Kochbuch in HA).
- Löschen gilt **auf beiden Seiten**, auf der anderen Seite über den
  Papierkorb (4.19, seit 2.4.7 vorhanden).
- **Nur im Heimnetz**, über die Heimnetz-IP von Home Assistant; kein Zugriff
  aus dem Internet.
- Verbinden über einen **Link mit Schlüssel**, den man in HA bekommt (Ralfs
  Idee, ersetzt den zuerst überlegten Code zum Abtippen).

**Vorschlag von Claude, von Ralf noch nicht ausdrücklich bestätigt**
- Home Assistant ist die Zentrale. Ablauf: im Kochbuch in HA „Windows-App
  koppeln“ → Link kopieren (`http://<Heimnetz-IP>:<Port>/koppeln#<Schlüssel>`)
  → in der Windows-App unter Einstellungen → Kopplung einfügen → „Verbinden“.
- Der Link gilt nur einmal und etwa 10 Minuten; beim Verbinden bekommt der PC
  einen eigenen dauerhaften Schlüssel. HA zeigt die gekoppelten Geräte, jedes
  lässt sich wieder trennen.
- Eigener Port für den Abgleich, der nur mit Schlüssel antwortet (Port 8099 hat
  kein Passwort). HA sollte eine feste IP haben (FRITZ!Box).
- Danach automatisch im Heimnetz, samt Fotos; am PC geht es auch offline weiter.
- Rezept auf beiden Seiten geändert: nichts still überschreiben, beide
  Fassungen zeigen und auswählen lassen.
- Vor dem ersten Abgleich automatisch eine Sicherung anlegen.
- Wochenplan und Einkaufsliste erst später.

---

## 5. Datenmodell

```
Rezept
  id, titel, beschreibung, notizen,
  grund_portionen (Pflicht, ganze Zahl ≥ 1),
  portionen_einheit (Standard "Personen"; z. B. "Stück", "Blech"),
  portionen_bestaetigt (ja/nein – beim Import erst nach Bestätigung "ja"),
  bild (optional), bild_quelle (Herkunft eines Web-Bilds, optional),
  quelle_url (optional), originale[] (Fotos/PDFs aus dem KI-Import),
  tags[], kochbuch_ids[],
  geloescht (Zeitpunkt, wenn im Papierkorb, 2.4.7)
  zuletzt_gewaehlte_portionen (aus dem Einkaufsfenster, für den Kochmodus)
  art ("gericht" | "mischung", 2.0), variante_von (Rezept-ID, 2.0)
  zutaten[] zusätzlich (2.0): lebensmittel (Schlüssel | "" = ohne | fehlt = automatisch),
            pruefen (ja/nein), rezept_id (verlinkte Gewürzmischung)
  analyse (nur in API-Antworten, berechnet, nicht gespeichert)

Lebensmittel (2.0, Tabelle lebensmittel; Seed app/seed/lebensmittel.tsv)
  schluessel, name, synonyme[], abteilung, naehrwerte je 100 g
  (kcal, eiweiss, kh, zucker, fett, ges_fett, ballaststoffe, salz),
  allergene[], histamin (0 verträglich, 1 kleine Mengen, 2 meiden),
  stueck_g, dichte, merkmale (gewuerz, ogh, laktose), gruppe, eigen

Kochbuch: id, name, beschreibung, standard (genau eins, 2.5)
Plan-Eintrag: zusätzlich uhrzeit (HH:MM, 2.0)
Meta (2.0): schema_version, migration_2_0 (Bericht der Umstellung)

Einstellungen
  grundvorrat[]: Zutatennamen, die im Einkaufsfenster abgewählt starten
  einkauf_aufrunden (ja/nein), einkauf_zielliste (HA todo-Entität)
  altersfaktoren: {"1-3": 0.4, "4-6": 0.5, "7-9": 0.75, "10-12": 0.9,
                   "13+": 1.0, "erwachsen": 1.0}
  haushalt_profile[]: name, gruppen {altersgruppe: anzahl}, letzte_pruefung
  profil (2.0): allergien[], allergien_eigene[], gluten, laktose, histamin,
         histamin_liste {schluessel: 0|1|2}, ausloeser[], diabetes, diabetes_einheit,
         mag_nicht[], ziel_kcal/eiweiss/kh/fett, mahlzeiten_pro_tag
  startseite_kochbuecher, kosten_hinweis_gesehen (2.5)
  gewuerzschrank[], essenszeiten {Mahlzeit: HH:MM}, kochstart_erinnerung,
  kochstart_vorlauf_min, kochstart_letzter_aufruf, kochstart_ansage,
  tagesbilanz_sensor, wetter_entitaet, einkauf_nach_abteilung (alle 2.0)
  zutaten[]:  id (4-stellig), menge (Zahl), einheit (optional), name
  schritte[]: id, titel, text (mit {zutat_id}-Platzhaltern), timer_sekunden (optional)

Kochsitzung
  id, rezept_id, start, ende, portionen, gespeichert (ja/nein),
  gesamt_sekunden, aktiv_sekunden, warte_sekunden, pause_sekunden,
  bewertung (1–5, optional), notiz (optional)
  schritt_zeiten[]: schritt_id, sekunden (Summe, auch bei Rücksprüngen)
  timer_laeufe[]:   schritt_id, geplant_sekunden, tatsaechlich_sekunden,
                    verlaengert_sekunden, vorzeitig_gestoppt (ja/nein)
  pausen[]:         start, ende
```
Statistiken (Durchschnitt, schnellste/langsamste Zeit, Zeit pro Schritt)
werden aus den gespeicherten Kochsitzungen berechnet, nicht separat gespeichert.

Das Beispiel in Abschnitt 3.3 ist das Referenzformat. Import aus Links, PDF
und Foto muss **genau dieses Format** erzeugen, inklusive Platzhalter im Text.

---

## 6. Geplante Technik (vorläufig)

- **Bereitstellung**: Home-Assistant-Add-on (Docker). Alternative:
  Docker-Container auf dem Unraid-Server, falls HA nicht als Home Assistant OS läuft
- **Backend**: Python (z. B. FastAPI)
- **Datenbank**: SQLite
- **Frontend**: Web-App / PWA, touch-optimiert, Tablet zuerst
- **Link-Import**: strukturierte Rezeptdaten auslesen (z. B. `recipe-scrapers`),
  danach Zutaten in Menge/Einheit/Name zerlegen und Platzhalter setzen
- **PDF-/Foto-Import**: **eine gemeinsame KI-Schnittstelle für alle Dienste**
  (Entscheidung 13.12.2026). Intern ein Adapter pro Anbieter mit gleicher
  Funktion `rezept_auslesen(dateien) → Rezept-Entwurf`; mitgeliefert werden
  Adapter für **Claude, Gemini, OpenAI** und lokale Modelle (**Ollama** bzw.
  OpenAI-kompatible Endpunkte). In den Einstellungen wählbar: Dienst, Modell,
  eigener API-Key (bzw. Server-Adresse bei lokalen Modellen); optional ein
  Ersatz-Dienst, falls der erste scheitert. Alle Adapter bekommen dieselbe
  Vorgabe (Datenmodell aus Abschnitt 5, Regeln aus 3.2) und müssen
  **strukturiertes JSON** liefern, das gegen das Datenmodell geprüft wird;
  Grundportionen ausdrücklich zurückgeben (oder „unbekannt“)
- **HA-Anbindung**: Home-Assistant-API (Timer, TTS, Benachrichtigungen,
  To-do, Kalender)

---

## 7. Ausbaustufen

1. **Grundgerüst** – Rezepte anlegen, ansehen, bearbeiten; Köfte-Rezept aus
   3.3 als erstes Testrezept; Import aus Links; **Grundportionen als Pflichtfeld
   inkl. Bestätigung beim Import** (Abschnitt 4.0)
2. **Kochmodus** – Übersicht und Kochmodus nach Abschnitt 4, Portionen,
   **Einkaufsfenster für ein Rezept** (Abschnitt 4.2, mehrere Rezepte erst in Stufe 4),
   HA-Timer mit Ansage/Push, **Kochzeiten aufzeichnen** (Abschnitt 4.5)
   – die Aufzeichnung gehört von Anfang an dazu, damit ab dem ersten Kochen
   Daten gesammelt werden; Statistik-Anzeige und Planungshilfe können später folgen
3. **KI-Import** – PDF und Foto → Datenmodell aus Abschnitt 5, **ausdrücklich
   auch Handschrift** (Omas Rezepte, siehe 2.2); eine Schnittstelle für alle
   KI-Dienste, in den Einstellungen wählbar (Abschnitt 6); Grundportionen-Bestätigung
   wie in 4.0, unsichere Stellen in der Vorschau markiert
4. **Organisation** – Kochbücher, Wochenplan, Einkaufsliste nach HA
5. **Feinschliff** – Suche, Tags, Bilder, Backup/Export
6. **Windows-Version** (Abschnitt 4.8, Version 1.3.0) –
   eigenständige .exe ohne Home Assistant, Einkaufsliste drucken, lokale Timer
   mit Ton
7. **Release 2.0** (Abschnitt 4.10–4.16) – Lebensmittel-Datenbank,
   Nährwerte/Nutri-Score, Profil mit Ampel und Ersatz, Training & Fitness,
   Gewürze/Rubs, „Was koche ich heute?“, Kochstart-Benachrichtigung,
   REST für HA, Import aus anderen Apps, Hilfe
8. **Version 2.4.7** (4.19) – Papierkorb für gelöschte Rezepte
9. **Version 2.5** (4.20) – Startseite mit Kochbüchern, Filter, KI-Lampe, API-Key-Anleitungen, neue Hilfe
10. **Version 2.6** (4.21, geplant) – Kopplung Add-on ↔ Windows-Version

Nach Stufe 2 soll die App bereits im Alltag nutzbar sein.
**Abnahme Stufe 2:** Das Köfte-Rezept lässt sich für 2, 4 und 8 Portionen
komplett im Kochmodus durchkochen, alle 4 Timer laufen als HA-Timer und lösen
eine Ansage aus. Danach ist die Kochsitzung mit Gesamtzeit und Zeit pro
Schritt gespeichert und wird in der Rezept-Übersicht angezeigt.

---

## 8. Offene Fragen (vor Start klären)

- [ ] Welches Gerät wird in der Küche genutzt – Wand-Tablet oder Handy?
- [ ] Läuft Home Assistant als **Home Assistant OS** (Add-ons möglich) oder als Container?
- [x] Welcher KI-Dienst für den PDF-Import? → **keiner fest**: gemeinsame
      Schnittstelle, Dienst (Claude, Gemini, OpenAI, Ollama …) in den
      Einstellungen wählbar (Abschnitt 6)
- [x] Projektname → **Granny's Kitchen Box** (13.12.2026)
- [x] Windows-Version: eigenes Fenster (pywebview), Browser als Rückfall;
      .exe vorerst unsigniert (SmartScreen-Hinweis in der README)
- [x] Sollen bestehende Rezepte aus Mealie/Tandoor importierbar sein? → ja,
      Release 2.0 (4.16), dazu Paprika, Nextcloud Cookbook, Copy Me That, Plan to Eat
- [x] Screenshots der Claude-Rezeptkarte in `docs/vorbild/` ablegen
- [x] Screenshot der ausgeklappten Ansicht mit Portionen-Regler und
      Zutatenliste (`04_desktop_rezeptansicht.png`, 13.12.2026, Fotos durch Platzhalter ersetzt)
- [ ] Optional weitere Screenshots: laufender Timer, Schritt ohne Timer im
      Kochmodus, Bildschirm nach „Fertig“

---

## 9. Umgebung des Nutzers

- Home Assistant (bereits im Einsatz, u. a. Heizungs-Dashboard)
- Unraid-Heimserver als möglicher Docker-Host
- Nutzer arbeitet am iPhone

## 10. Arbeitsweise

- Sprache in Doku, Kommentaren und Oberfläche: **Deutsch**
- Schrittweise vorgehen: eine Ausbaustufe fertig und getestet, bevor die nächste beginnt
- Home-Assistant-Best-Practices beachten (entity_id statt device_id, Helfer statt
  hartcodierter Werte, keine direkten `.storage`-Änderungen)

## 11. Umsetzungsstand

**Stufe 1 – Grundgerüst (13.12.2026, umgesetzt):** FastAPI + SQLite + PWA
(Vanilla JS ohne Build-Schritt), siehe README.md. Rezepte anlegen/ansehen/
bearbeiten/löschen, Übersicht nach Bild 4, Köfte als Testrezept, Link-Import mit
Zutaten-Zerlegung, Platzhaltern und Timer-Vorschlag, Grundportionen als
Pflichtfeld inkl. Bestätigung beim Import und den zwei getrennten Aktionen
„korrigieren“/„umrechnen“. 37 automatische Tests.

Bekannte Grenzen des Link-Imports: Schritttitel werden als „Schritt 1, 2 …“
angelegt (Quellen liefern keine), Platzhalter werden an der ersten Erwähnung
der Zutat gesetzt und können sprachlich holpern („Die 1 Zwiebel …“) – im
Editor nachbessern. Der KI-Import (Stufe 3) soll Titel und Platzhalter
sauberer setzen.

**Stufe 2 – Kochmodus (13.12.2026, umgesetzt):** Kochmodus nach 4.3 (Wischen,
Wake Lock, Punkte zum Springen, Portionen-Menü, Pause, Abschlussbildschirm mit
Bewertung/Notiz, Speichern/Verwerfen). Timer laufen **auf dem App-Server**
(Tabelle `timer`, Prüfschleife jede Sekunde) und werden auf die HA-Timer-Helfer
`timer.kochbuch_timer_1…n` gespiegelt (per WebSocket `timer/create` aus der App
anlegbar). Bei Ablauf: Ereignis `kochbuch_timer_abgelaufen`, `tts.speak`,
`notify.*` (Push, time-sensitive), optional Licht-Signal (seit 2.2.1 eigenes Blinken);
Sensor `sensor.kochbuch_status`. Kochsitzungen nach 4.5 inkl. Statistik in der
Übersicht und „Bei dir meist …“ im Kochmodus. Einkaufsfenster nach 4.2 mit
Erwachsene + Kinder, Profilen, Grundvorrat, Aufrunden und `todo.add_item`.
Rezeptbild und Druckansicht nach 4.1a.

**Stufe 3 – KI-Import (13.12.2026, umgesetzt):** `app/ki.py` mit einer
Schnittstelle und Adaptern für Claude (offizielles `anthropic`-SDK, strukturierte
Ausgabe), OpenAI, Gemini, Ollama und OpenAI-kompatible Server. Prüfung gegen das
Datenmodell (IDs, Platzhalter, Einheiten), bis zu 3 Versuche mit
Fehlerrückmeldung, danach Ersatz-Dienst. PDFs gehen bei Ollama als Seitenbilder
raus. Fotos werden gedreht (EXIF), verkleinert und als JPEG gespeichert (HEIC
vom iPhone wird gelesen).

**Bereitstellung:** `kochbuch/` ist zugleich HA-Add-on (`config.yaml`, Ingress,
Seitenleiste, `homeassistant_api`, Daten in `/data`) und Docker-Image
(`docker-compose.yml`, Daten in `/daten`, HA-Adresse + Token in den
Einstellungen). Docker-Build und beide Startarten getestet.

**Geprüft:** 61 automatische Tests (inkl. HA-Simulator `tests/fake_ha.py`) und
ein kompletter Durchlauf im Browser (Tablet und Handy). **Noch nicht mit echtem
Home Assistant und echten KI-Keys getestet.**

**Stufe 4 – Organisation (13.12.2026, Version 1.1.0):** Tabelle `kochbuecher`,
`rezepte.kochbuch_ids`; Tabelle `plan` (datum, mahlzeit, rezept_id oder freier
titel, portionen). Wochenplan als iCalendar-Feed `api/plan.ics` (4 Wochen zurück,
8 voraus; Frühstück 8:00, Mittag 12:30, Abend 18:30), in HA über die Integration
„Remote Calendar“ eingebunden – im Add-on unter `http://<Add-on-Hostname>:8099`.
Einkaufsfenster für mehrere Rezepte: Mengen gleicher Zutat (Name vor Komma/Klammer)
und gleicher Einheit werden addiert (g/kg, ml/l vereinheitlicht); beim Senden
werden offene Einträge der HA-Liste per `todo.get_items` gelesen und gleiche
Zutaten per `todo.update_item` ergänzt. Suche über Titel, Beschreibung, Zutaten
und Tags; Tags im Editor.

**Stufe 5 – Feinschliff (13.12.2026, Version 1.2.0):** Suche, Tags und Bilder
waren schon da. Neu: `app/sicherung.py` – `GET /api/sicherung` liefert eine ZIP
(`sicherung.json` mit Format `grannys-kitchen-box-sicherung` + `dateien/`),
Einstellungen ohne Geheimnisse (ha_token, ki_api_key, ki_ersatz_api_key).
`POST /api/sicherung` ergänzt nur: Kochbücher nach Name zusammengeführt,
Rezepte mit gleichem Fingerabdruck (Titel + Zutaten) übersprungen, IDs neu
vergeben. `GET /api/rezepte/{id}/export` liefert das Format aus 3.3 (+ Einheit,
Tags, Quelle); Import über „Aus einer Rezept-Datei“ mit Vorschau. 71 Tests.

**Stufe 6 – Windows-Version (13.12.2026, Version 1.3.0; seit 15.12.2026 im
privaten Repo `grannys-kitchen-box-windows`, Pfade unten dort ohne `windows/`):** `windows/start.py`
setzt `KOCHBUCH_MODUS=windows` und `KOCHBUCH_DATEN=%APPDATA%\Granny's Kitchen Box`,
startet uvicorn im Thread auf `127.0.0.1` (Port 8099, sonst frei) und öffnet ein
pywebview-Fenster (Rückfall: Standard-Browser, `KOCHBUCH_OHNE_FENSTER=1`).
Zweiter Start: `laeuft.json` + Datei `.nach-vorne` holt das Fenster nach vorn.
Protokoll in `protokoll.txt`. `GET /api/info` liefert `modus`
(addon/windows/server) und `ha`; das Frontend blendet ohne HA die HA-Listen,
den Kalender-Hinweis und die HA-Einstellungen (eingeklappt) aus.
Einkaufsliste drucken (`druckeEinkaufsliste` in `hilfen.js`) in beiden
Einkaufsfenstern, auch im Add-on. Build: `windows/bauen.py` (PyInstaller,
onedir; extruct/mf2py/pyRdfa brauchen `--collect-all` wegen Datendateien),
Installer `windows/installer.iss` (Inno Setup, ohne Adminrechte). Der
Release-Workflow baut beides auf `windows-latest`, macht eine Startprobe und
hängt Setup + portable ZIP ans Release. Unter Linux probegebaut und gestartet;
auf echtem Windows noch nicht getestet.

**Rezept-Dateien `.granny` (13.12.2026, Version 1.4.0, Nutzerwunsch):**
`GET /api/rezepte/{id}/export` liefert `<titel>.granny` (JSON wie 3.3 +
`bild_daten` als verkleinerte data:-URL bzw. `bild` bei Web-Bildern;
`?endung=json` für die alte Endung). Beim Speichern legt `_bild_lokal` ein
data:-Bild als Datei ab. Teilen-Fenster (`rezeptTeilenFenster` in
`hilfen.js`): Datei per Web Share (`navigator.share({files})`, Datei wird beim
Öffnen vorab geladen wegen iOS-Nutzergeste), sonst Download; Text-Teilen mit
Rückfall-Textfenster (HA-Ingress-iframe blockiert Share und Zwischenablage).
Windows: Installer registriert `.granny` unter HKCU; `start.py` gibt die
Datei per `POST /api/import/vormerken` an den Server (auch an eine laufende
Instanz über `.nach-vorne`), das Fenster öffnet `#/datei/<id>` → Entwurf.
iPhone/Add-on können keinen Dateityp registrieren: dort Import über den Knopf.

**Hell-/Dunkelmodus (13.12.2026, Version 1.5.0):** nach 4.9. Alle Bildschirmfarben
in `style.css` sind CSS-Variablen; `html[data-thema="hell"]` überschreibt sie.
`static/thema.js` bestimmt den Modus (`themaSetzen` aus `einstellungen()` in
`hilfen.js`), merkt Wahl und letzten Modus in localStorage gegen Aufblitzen.
Getestet mit Playwright: System hell/dunkel, Schalter, und eine nachgebaute
HA-Seite mit `<home-assistant>` und iframe (Umschalten wird erkannt).

**Release 2.0 (15.12.2026, Version 2.0.0, Stufe 7):** nach 4.10–4.16.
Neue Module: `lebensmittel.py` (Datenbank, Zuordnung, Gramm-Umrechnung),
`naehrwerte.py` (Analyse, Nutri-Score, Profil-Ampel), `migration.py`
(Sicherung + Umstellung beim ersten Start, Bericht in `meta`), `ersatz.py`,
`gewuerze.py`, `vorschlag.py`, `hintergrund.py` (Kochstart-Benachrichtigung
und Tagesbilanz-Sensor, Schleife alle 30 s), `fremdimport.py`, Routen in
`routen2.py`. `ki.json_anfrage` als allgemeine KI-Anfrage mit Prüfung,
Wiederholung und Ersatz-Dienst. Frontend: `naehrwerte.js`, `anpassen.js`
(Ersatz, Meal-Prep), `profil.js`, `gewuerze.js`, `heute.js`,
`lebensmittel.js`, `fremdimport.js`, `hilfe.js` + Screenshots in
`static/hilfe/`. 105 automatische Tests (davon 30 in `tests/test_release2.py`), im
Browser durchgeklickt (Playwright, hell/dunkel). **Noch nicht mit echtem
HA und echten KI-Keys getestet** (Kochstart-Push, Sensoren, KI-Vorschläge).

**YouTube-Import (18.12.2026, Version 2.1.0):** nach 4.17. Modul
`youtube.py`, Route `POST /api/import/link` erkennt YouTube (Feld `ki`:
null = automatisch, false = nur Beschreibung). 21 Tests in
`tests/test_youtube.py` (YouTube und KI simuliert). **Abruf von echtem
YouTube noch nicht getestet** (Cloud-Umgebung kommt nicht an youtube.com).

**Fortschritt, Texterkennung, lokale KI (19.12.2026, Version 2.2.0):** nach
4.18. Module `fortschritt.py`, `texterkennung.py`, `lokale_ki.py`, Tesseract im
Dockerfile. 12 Tests in `tests/test_2_2.py` (Tesseract echt, wenn installiert;
Ollama simuliert). **Mit echtem Ollama noch nicht getestet.**

**Fotos beim Import (22.12.2026, Version 2.2.2):** Web-Bilder lädt
`dateien.webbild_laden` (Browser-Kennung, Rezeptseite als Referer, Bildtyp
am Inhalt erkannt statt am Header) – für Link-Import und Editor ebenso wie
beim Speichern aus anderen Apps. Fremdimporte übernehmen Web-Bilder aus
schema.org `image` (Nextcloud, Mealie-JSON), Paprika `image_url` und Plan to
Eat „Photo Url“. YouTube weiterhin ohne Bild (4.17). Tests in
`tests/test_bilder_import.py`.

**YouTube-Vorschaubild (24.12.2026, Version 2.3.0):** nach 4.17 „Bild“.
Tests in `tests/test_youtube.py`; Vorschau-Haken im Browser geprüft.

**HEIC über pi-heif (24.12.2026, Version 2.3.1):** `pi-heif` statt `pillow-heif`,
weil dessen x265-DLL unter GPL steht und die Windows-Version Freeware ist
(Ralf, 24.12.2026). Deshalb **keine Pakete unter GPL/AGPL** in
`kochbuch/requirements.txt` aufnehmen; Lizenz vorher prüfen. Test mit eigenem
Beispielbild `tests/fixtures/beispiel.heic`.

**Lizenz (Ralf, 24.12.2026):** Dieses Repo steht „für den Anfang“ unter **GPL 3**
(`LICENSE`), die Windows-Version bleibt **Freeware** mit eigenen
Nutzungsbedingungen. Beides zugleich geht, weil aller Code bisher von Ralf bzw.
in seinem Auftrag entstanden ist. **Beiträge anderer** erst übernehmen, wenn sie der
Nutzung in der Windows-Version zustimmen. Veröffentlichte GPL-Stände lassen
sich nicht zurücknehmen, spätere Versionen können anders lizenziert werden.

**Geladene Modelle merken (24.12.2026, Version 2.3.2):** `lokale_ki.py` schreibt
selbst geladene Modelle (nur lokales Ollama) in `<daten>/lokale-ki-geladen.txt`,
eine Zeile je Modell. Der Windows-Deinstaller liest die Datei – Name und Format
nicht ändern.

**Lokale KI bei Netzfehlern (24.12.2026, Version 2.3.5):** Netzfehler von Ollama
(DNS, Zertifikat, Abbruch) erkennt `lokale_ki._fehler` am Text; die App versucht es
nach Pausen (`PAUSEN`, Status `pausiert`) weiter und zeigt eine verständliche
Meldung, das Original steht aufklappbar in `detail` (Adressen ohne Signatur).
Leeres Modell bei `POST /api/lokale-ki/laden` = auf dem eigenen PC das Modell
aus `lokale-ki.json`, sonst `qwen3-vl:8b-instruct` (bis 2.4.3 `qwen3-vl`). Zertifikatsprüfung **nie** abschalten.

**„Ollama testen“ (24.12.2026, Version 2.4.0, Nutzerwunsch):** eigener Knopf im
Block „Lokale KI“, `POST /api/lokale-ki/test` → `LokaleKI.testen` (läuft Ollama,
Modell da, Beispielbild lesen; Dauer und Grafikkarte/Prozessor aus `/api/ps`).
Prüft nur Ollama, ohne Ersatz-Dienst und ohne die Einstellungen zu speichern.

**Platz für Ollama (25.12.2026, Version 2.4.1):** Ollama gibt Modellen unter 24 GB
Grafikspeicher nur 4096 Token für Frage und Antwort zusammen; längere Antworten
brachen ab („kein gültiges JSON“). `ki.ollama_kontext` schätzt den Bedarf und setzt
`num_ctx` (höchstens 32768); reicht der Arbeitsspeicher nicht, zweiter Versuch ohne
`num_ctx`. `done_reason: "length"` = abgeschnitten → eigene Meldung. **Mit echtem
Ollama noch nicht getestet.**

**Ollama als Datenstrom (25.12.2026, Version 2.4.2):** Bei Ralf kam nach 2.4.1 „keine
Verbindung ()“, obwohl Ollama lief; die leere Klammer passt zu Zeitlimit oder hartem
Abbruch. `Ollama._strom` liest `/api/chat` jetzt als Datenstrom: Die 20 Minuten gelten
nur noch für Stille, jeder Fehlerfall hat eine eigene Meldung, endlose Leerzeichen
brechen ab. Ursache bestätigt: Bei Ralf kam die Meldung nach etwa 20 Minuten (= altes Zeitlimit).

**Ollama fährt sich fest (25.12.2026, Version 2.4.3):** Bei Ralf schrieb das Modell beim
Foto-Import, bis der Platz voll war. qwen3-vl neigt zu Endlosschleifen, bei
`temperature 0` am meisten. `ki.wiederholt_sich` erkennt das im Datenstrom; dann (und
bei vollem Platz) genau ein zweiter Versuch mit etwas Zufall (`OLLAMA_VERSUCHE`). Das
Ende der abgebrochenen Antwort steht im Protokoll.

**Echter Ollama-Test (25.12.2026, Version 2.4.4):** Mit Ollama 0.40 ohne Grafikkarte
getestet: `qwen3-vl:4b-instruct` liest das Testbild und das Köfte-Rezept als Bild (18
Zutaten) vollständig, Umlaute mit Fehlern. `qwen3-vl` **ohne `-instruct`** denkt vor der
Antwort lange nach, auch mit `think: false`; darum nur `-instruct` vorschlagen. Ollama
bricht Schleifen auch selbst ab („token repeat limit reached“) → zweiter Versuch.
**Kein kompaktes JSON verlangen:** spart zwar ein Drittel der Token, brachte das Modell
beim Köfte-Rezept aber in eine Schleife. Beispiele in `ANWEISUNG`
schreiben kleine Modelle gern ab.

**Ollama-Anleitung (25.12.2026, Version 2.4.4, Nutzerwunsch):** Aufklappbar unter
Einstellungen → Lokale KI (offen, solange Ollama nicht eingetragen ist) und mit Bildern in
der Hilfe (`#/hilfe/ollama`, `static/hilfe/ollama-1…4.png`, eigene Screenshots). Ändern sich
dort Knöpfe oder Ablauf, beide Texte und die Bilder nachziehen.

**Genaue Mengen (26.12.2026, Version 2.4.5):** Rundung nach 4.6 verfeinert, in
`mengen.py` und `static/mengen.js` gleich; `tests/test_mengen.py` prüft beide (JS über
Node). Bis 2.4.4 hat „Rezept auf neue Grundmenge umrechnen“ die grob gerundeten Mengen
auch gespeichert.

**Ollama mit Obergrenzen, Ausgabe mitlesen (26.12.2026, Version 2.4.6):** Beim YouTube-Import
schrieb `qwen3-vl:2b-instruct` bei Ralf fast eine halbe Stunde. Nachgestellt: Im zweiten Versuch
wandelt es Sätze leicht ab, `wiederholt_sich` greift nicht, und Ollama hört von selbst nie auf
(schiebt bei vollem Platz Text hinaus). Darum `num_predict`, `shift: false` und Höchstlängen im
Schema (`ki.begrenzt`, nur Ollama). Vergleich mit selbst geschriebenem Transkript: 2b nennt viele
falsche Mengen, 4b fast alles richtig → 4b empfehlen. Schalter `ki_mitlesen` (Ralf, 26.12.2026):
`fortschritt.mitschreiben` sammelt den Rohtext, `/api/import/fortschritt/<id>` liefert ihn nur
bei eingeschaltetem Schalter als `ausgabe`.

**Papierkorb (26.12.2026, Version 2.4.7):** nach 4.19. Modul `papierkorb.py`, Routen
`/api/papierkorb…` in `main.py`, `static/papierkorb.js`, Tests in `tests/test_papierkorb.py`.

**Import mit Ollama verbessert (26.12.2026, Version 2.4.7, Ralf):** Untertitel immer in der im Video
gesprochenen Sprache (`youtube.originalsprache`, Tonspur-Kennung `.4`), übersetzt wird nur einmal durch die
KI. `beschreibung_ohne_werbung` nimmt Link- und Rabattzeilen aus dem KI-Text. Portionszahl der KI, die im
Video nicht belegt ist, wird verworfen (4.0: nie raten); darum steht in `ki.ANWEISUNG` auch kein Beispiel
wie „für 4 Personen“, kleine Modelle schreiben es ab. Bei Ollama Modellauswahl klein/mittel/groß/eigenes
für KI-Dienst und Ersatz-Dienst; `groessen_hinweis` warnt vor dem Laden nur, sperrt nicht. Die Stufen in
`speicher_bedarf`, `OLLAMA_MODELLE` (`einstellungen.js`) und im Windows-Setup gleich halten.

**Keine alte Oberfläche nach Updates (26.12.2026, Version 2.4.8):** Bei Ralf zeigte Windows 2.4.7 die alte
Oberfläche, auch nach Neustart: `/static` kam ohne `Cache-Control`, WebView2 behielt die Dateien nach eigener
Schätzung, und der Service Worker bekam sie ebenfalls von dort. Jetzt `no-cache` und Adressen je Version
(`static/v<version>/…`, `__VERSION__` in `index.html` und `sw.js` setzt der Server ein). Darum JS-Module nur
relativ (`./…`) laden und Dateien im JS über `import.meta.url` ansprechen, nie fest über `static/…`. Die
Version steht oben in den Einstellungen.

**YouTube: geschätzte Mengen markieren (26.12.2026, Version 2.4.9):** `_geschaetzte_mengen_markieren` nennt
Mengen, die in Beschreibung und Transkript nicht vorkommen, unter „unsicher“ (nur Hinweis, Menge bleibt).
`_notizen_ohne_werbung` filtert Gutschein- und Werbesätze. `_transkript_holen` fragt mit `lang` = Originalsprache.
Messung auf Ralfs Notebook mit EUpyPU_v1-E: `de-orig` war immer da und deutsch, „de“ ohne `lang` ist dagegen
eine Rückübersetzung (HTTP 429). Die Auswahl aus 2.4.7 nimmt mit diesen Daten Deutsch; holprige Stellen im
Rezept kommen dann aus den automatischen Untertiteln oder vom Modell. Die gewählte Spur steht im Protokoll.

**Startseite, Filter, KI-Lampe, Hilfe (30.12.2026, Version 2.5.0):** nach 4.20. Tests in
`tests/test_2_5.py`, Oberfläche im Browser geprüft (hell/dunkel, Handy/PC). Symbole teils nach Lucide
(ISC-Lizenz, Hinweis in `hilfen.js`). Beim Wechsel des KI-Dienstes leert die Einstellungsseite Schlüssel
und Adresse. **Noch nicht mit echten KI-Keys getestet** (Lampe).
