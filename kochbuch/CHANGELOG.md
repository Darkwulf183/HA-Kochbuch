# Änderungen

## 1.3.2 (13.12.2026)

- Im Teilen-Fenster eines Rezepts gibt es jetzt auch „Rezept-Datei
  speichern“ (zum Weitergeben und Importieren in Granny's Kitchen Box)

## 1.3.1 (13.12.2026)

- **Teilen und Kopieren funktionieren jetzt auch in der HA-Seitenleiste** und
  in der HA-App: Blockiert der Browser das Teilen-Menü oder die
  Zwischenablage (wie im HA-Ingress-Rahmen), öffnet sich ein Fenster mit dem
  Text zum Kopieren oder zum Speichern als Textdatei

## 1.3.0 (13.12.2026)

- **Windows-Version**: Granny's Kitchen Box läuft jetzt auch ohne Home
  Assistant als eigenes Programm unter Windows (Installer oder portable ZIP).
  Eigenes Fenster, Rezepte bleiben im Benutzerordner, Timer klingeln am Rechner.
- **Einkaufsliste drucken**: im Einkaufsfenster (ein Rezept und ganze Woche)
  – mit Kästchen zum Abhaken, zweispaltig
- Einkaufsfenster schließt sich jetzt auch mit Esc bzw. beim Seitenwechsel

## 1.2.0 (13.12.2026)

- **Sicherung**: Einstellungen → „Sicherung herunterladen“ speichert alle
  Rezepte, Bilder, Originalfotos, Kochbücher, Wochenplan, Kochzeiten und
  Einstellungen in einer ZIP-Datei. **API-Keys und Tokens sind nicht enthalten.**
- **Sicherung einspielen**: ergänzt nur, überschreibt nichts – Rezepte, die
  schon da sind, werden übersprungen
- **Rezept als Datei speichern** (JSON) und unter „Importieren → Aus einer
  Rezept-Datei“ wieder einlesen, z. B. zum Weitergeben an Freunde

## 1.1.0 (13.12.2026)

- **Kochbücher**: Rezepte in Sammlungen ordnen (z. B. „Omas Rezepte“), in der
  Liste danach filtern
- **Wochenplan**: Gerichte für jeden Tag planen (auch direkt aus dem Rezept mit
  „Planen“), freie Einträge wie „Pizza bestellen“
- Wochenplan als **Kalender in Home Assistant** (Integration „Remote Calendar“)
- **Für die ganze Woche einkaufen**: alle geplanten Rezepte in einem Fenster,
  gleiche Zutaten werden zusammengerechnet, jedes Rezept mit eigener Personenzahl
- Steht eine Zutat schon auf der HA-Einkaufsliste, wird die Menge ergänzt statt
  doppelt eingetragen
- **Suche** auch nach Zutaten und Tags, **Tags** im Editor, Sortierung „Neueste zuerst“

## 1.0.1 (13.12.2026)

- Neuer Name: **Granny's Kitchen Box**
- Maintainer: Ralf N
- Push aufs Handy bei Timer-Ablauf: Handys werden in den Einstellungen direkt
  angezeigt, eigener Knopf „Push testen“, Rezeptname als Titel der Nachricht

## 1.0.0 (13.12.2026)

Erste Version.

- Rezepte anlegen, bearbeiten, umrechnen; Import aus Links
- Kochmodus mit Timern über Home Assistant (Ansage, Push, Licht)
- Kochzeiten-Aufzeichnung mit Statistik
- Einkaufsfenster mit Erwachsene + Kinder und HA-Einkaufsliste
- KI-Import aus Fotos, Handschrift und PDFs (Claude, OpenAI, Gemini, Ollama)
- Rezeptbild und Druckansicht
- Läuft als HA-Add-on (Seitenleiste) oder als Docker-Container
