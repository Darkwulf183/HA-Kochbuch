# Granny's Kitchen Box

Rezepte mit Kochmodus, Timern über Home Assistant, Einkaufsliste,
Nährwerten, Allergie-/Unverträglichkeits-Ampel und KI-Import aus Fotos,
Handschrift und PDFs. Eine bebilderte Hilfe steckt in der App hinter dem „?“.

## Update auf 2.0

Beim ersten Start nach dem Update legt die App automatisch eine Sicherung an
(Einstellungen → Sicherung → Automatische Sicherungen) und ordnet danach alle
Zutaten einem Lebensmittel zu. Unklare Zutaten sind markiert („Zu prüfen“ in
der Rezeptliste). An den Rezepten selbst ändert sich nichts.

## Erste Schritte

1. Add-on starten und „Granny's Kitchen Box“ in der Seitenleiste öffnen.
2. In der App auf das Zahnrad (Einstellungen):
   - **Timer-Helfer anlegen** – legt `timer.kochbuch_timer_1` … an.
   - Sprachansage: TTS-Entität und Lautsprecher wählen.
   - Push: Benachrichtigungsdienst wählen (z. B. `notify.mobile_app_iphone`).
   - Optional: Licht zum Blinken, Einkaufsliste (To-do-Entität).
   - KI-Import: Dienst und API-Key eintragen, „Verbindung testen“. Wie du an den
     API-Key kommst, steht direkt darunter. KI-Dienste sind meist kostenpflichtig.
3. Fürs Küchen-Tablet ohne HA-App: Port 8099 freigeben und
   `http://<homeassistant>:8099` als App auf den Home-Bildschirm legen.

## Wochenplan im HA-Kalender

Im Wochenplan unten „Im Home-Assistant-Kalender anzeigen“ öffnen und die
Adresse kopieren. Dann in Home Assistant: Einstellungen → Geräte & Dienste →
Integration hinzufügen → **Remote Calendar**, Name „Wochenplan“, Adresse
einfügen. Die Mahlzeiten erscheinen dann im Kalender und lassen sich in
Automationen nutzen.

## Sicherung

Einstellungen → Sicherung: „Sicherung herunterladen“ erzeugt eine ZIP-Datei mit
allen Rezepten, Bildern, Kochbüchern, Wochenplan und Kochzeiten. API-Keys und
der HA-Token sind bewusst **nicht** enthalten. Beim Einspielen wird nur
ergänzt; vorhandene Rezepte bleiben unverändert. Zusätzlich sichert das
normale Home-Assistant-Backup den Add-on-Ordner `/data` mit.

Gelöschte Rezepte liegen 30 Tage im **Papierkorb** (Startseite → Papierkorb)
und lassen sich dort zurückholen. In der ZIP-Datei sind sie nicht enthalten.

## Für Automationen

- Ereignis `kochbuch_timer_abgelaufen` (Daten: `name`, `rezept`, `schritt_id`)
- Ereignis `kochbuch_kochstart` (Daten: `stufe` = `erinnerung`/`letzter_aufruf`,
  `rezept`, `rezept_id`, `essenszeit`, `text`) – z. B. Küchenlicht an
- Sensor `sensor.kochbuch_status` (`kocht` / `aus`, Attribute Rezept und Schritt)
- Sensor `sensor.kochbuch_tagesbilanz` (kcal heute pro Person laut Wochenplan;
  Attribute `ziel_kcal`, `rest_kcal`, `eiweiss_g`, `kohlenhydrate_g`, `fett_g`, `mahlzeiten`,
  `naechstes_essen`) – abschaltbar in den Einstellungen

### Kochstart-Erinnerung

Einstellungen → Kochstart-Erinnerung: „Erinnerung“ (Vorlauf in Minuten frei
wählbar) und „Letzter Aufruf“ einzeln einschalten. Die Nachricht geht an die
Handys, die bei „Push-Benachrichtigung“ angehakt sind. Grundlage sind die
Essenszeiten (dort einstellbar oder je Gericht im Wochenplan) und deine
gemessene Kochzeit.

### Schnittstelle für Sprachassistent und Dashboard

Innerhalb von Home Assistant ist das Add-on unter seinem internen Namen
erreichbar – dieselbe Adresse wie beim Kalender (Wochenplan → „Im
Home-Assistant-Kalender anzeigen“), nur ohne `/api/plan.ics` am Ende, z. B.
`http://xxxxxxxx-ha-kochbuch:8099`.

| Adresse | Liefert |
|---|---|
| `GET /api/ha/heute` | Gerichte heute mit Essenszeit und Kochstart, kcal, fertiger Satz in `text` |
| `GET /api/ha/vorschlag` | Ein Vorschlag „Was koche ich heute?“ als Satz in `text` |
| `GET /api/ha/rezepte?q=köfte` | Rezepte suchen (id, titel, Portionen, Schritte) |

Beispiel für den Sprachassistenten („Was gibt es heute?“):

```yaml
# configuration.yaml
rest_command:
  kochbuch_heute:
    url: "http://xxxxxxxx-ha-kochbuch:8099/api/ha/heute"
    method: GET

intent_script:
  KochbuchHeute:
    action:
      - action: rest_command.kochbuch_heute
        response_variable: antwort
    speech:
      text: "{{ antwort.content.text }}"
```

Dazu einen Satz für den Intent anlegen (`custom_sentences/de/kochbuch.yaml`):

```yaml
language: "de"
intents:
  KochbuchHeute:
    data:
      - sentences:
          - "was gibt es heute [zu essen]"
          - "was koche ich heute"
```

Die Daten liegen in `/data` und sind in HA-Backups enthalten.
