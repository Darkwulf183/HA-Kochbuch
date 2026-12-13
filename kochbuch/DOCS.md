# Granny's Kitchen Box

Rezepte mit Kochmodus, Timern über Home Assistant, Einkaufsliste und
KI-Import aus Fotos, Handschrift und PDFs.

## Erste Schritte

1. Add-on starten und „Granny's Kitchen Box“ in der Seitenleiste öffnen.
2. In der App auf das Zahnrad (Einstellungen):
   - **Timer-Helfer anlegen** – legt `timer.kochbuch_timer_1` … an.
   - Sprachansage: TTS-Entität und Lautsprecher wählen.
   - Push: Benachrichtigungsdienst wählen (z. B. `notify.mobile_app_iphone`).
   - Optional: Licht zum Blinken, Einkaufsliste (To-do-Entität).
   - KI-Import: Dienst und API-Key eintragen, „Verbindung testen“.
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

## Für Automationen

- Ereignis `kochbuch_timer_abgelaufen` (Daten: `name`, `rezept`, `schritt_id`)
- Sensor `sensor.kochbuch_status` (`kocht` / `aus`, Attribute Rezept und Schritt)

Die Daten liegen in `/data` und sind in HA-Backups enthalten.
