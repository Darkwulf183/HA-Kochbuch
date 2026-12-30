# Änderungen

## 2.5.0 (30.12.2026)

- **Kochbücher auf der Startseite:** Statt aller Rezepte siehst du zuerst deine Kochbücher
  und öffnest eins, um die Rezepte darin zu sehen. Mit dem Haken „Kochbücher anzeigen“
  schaltest du zurück auf alle Rezepte. Die Suche findet immer alle Rezepte.
- **Ein Kochbuch, das immer da ist:** Rezepte ohne Kochbuch liegen in „Meine Rezepte“, auch
  die aus einem gelöschten Kochbuch. Umbenennen geht, löschen nicht.
- **Alle Filter hinter einem Knopf,** mit Symbol und Beschriftung. Mehrere lassen sich kombinieren.
- **KI-Lampe beim Import:** Du siehst sofort, ob eine KI verbunden ist. Ohne KI steht unten,
  was nur eingeschränkt geht. Ob noch Guthaben da ist, kann die Lampe nicht sehen.
- **Hinweis zu Kosten** beim ersten Öffnen: KI-Dienste musst du selbst beim Anbieter buchen,
  meist kostet das Geld. Ohne KI und mit Ollama entstehen dafür keine Gebühren.
- **Anleitung zum API-Key** für jeden Anbieter, direkt in den Einstellungen.
- **Neue Hilfe:** ausführlich und in einfachen Worten, mit neuen Bildern, einer Liste der
  Fachbegriffe und Tipps, wenn etwas nicht klappt.
- **Papierkorb** auf der Startseite jetzt mit Symbol und Anzahl.
- **Dienst wechseln:** Wählst du in den Einstellungen einen anderen KI-Dienst, leert die App
  Schlüssel und Adresse des vorigen. So geht kein Schlüssel an den falschen Anbieter.
- **YouTube-Import:** Der Hinweis „Diese Menge kommt im Video so nicht vor“ ist genauer. Er
  kennt jetzt auch „1 Ei“, Achtel, Drittel und „1.000 g“ und übersieht keine Brüche mehr.

## 2.4.9 (26.12.2026)

- **YouTube-Import, geschätzte Mengen:** Nennt das Video zu einer Zutat keine Menge und
  die KI trägt trotzdem eine ein (zum Beispiel „1 EL Öl“), steht das jetzt in der
  Vorschau unter „Bitte prüfen“.
- **Gutscheincodes und Werbung** aus dem gesprochenen Text landen nicht mehr in den Notizen.
- **Untertitel:** Die App fragt YouTube jetzt gleich in der Sprache des Videos und versucht
  es bei einem Fehler über einen zweiten Weg. Gibt YouTube nur eine Übersetzung heraus,
  sagt die Vorschau das. Welche Untertitel genommen wurden, steht im Protokoll.

## 2.4.8 (26.12.2026)

- **Neue Oberfläche sofort nach dem Update:** Nach einem Update konnte die App noch
  einige Zeit alte Seiten aus dem Zwischenspeicher zeigen, auch nach einem Neustart
  des PCs. Dadurch fehlten neue Schalter und Knöpfe. Das ist behoben und wirkt
  schon beim Update auf diese Version.
- **Versionsnummer** steht jetzt oben in den Einstellungen.

## 2.4.7 (26.12.2026)

- **Papierkorb:** Gelöschte Rezepte liegen jetzt 30 Tage im Papierkorb (Startseite →
  Papierkorb). Beim Zurückholen sind auch Fotos, Kochzeiten, Kochbücher und
  Wochenplan-Einträge wieder da. Nach 30 Tagen löscht die App sie endgültig, von Hand
  geht das auch sofort. In der Sicherungsdatei sind sie nicht enthalten.
- **Ollama, Modell auswählen:** Das Modell wählst du jetzt aus einer Liste (klein, mittel,
  groß oder ein eigenes), beim KI-Import und beim Ersatz-Dienst.
- **Hinweis vor dem Laden,** wenn das Modell für deinen PC sehr groß ist. Laden kannst
  du es trotzdem.
- **YouTube:** Die App nimmt die Untertitel in der Sprache, die im Video gesprochen wird.
  Bisher kam bei manchen deutschen Videos der englische Text.
- **YouTube:** Werbelinks und Rabattcodes in der Beschreibung bekommt die KI nicht mehr
  zu sehen. Daraus wurden vorher teils Zutaten.
- **Keine erfundenen Portionen:** Steht im Video keine Personenzahl, fragt die App danach.
- „Etwas Öl“ wird nicht mehr zu „0 l Öl“.

## 2.4.6 (26.12.2026)

- **Lokale KI (Ollama) schreibt nicht mehr endlos:** Kleine Modelle konnten sich in
  immer neuen, leicht abgewandelten Sätzen verlieren, zum Beispiel beim
  YouTube-Import. Jetzt gibt es feste Obergrenzen für Länge und Anzahl, der Import
  wird dadurch immer fertig.
- **Neuer Schalter „KI-Ausgabe mitlesen (Fehlersuche)“** unter Einstellungen → Lokale
  KI: Beim Import siehst du live, was Ollama schreibt, und kannst es kopieren.
- Ist das kleinste Modell (2b) überfordert, empfiehlt die Meldung das genauere 4b.

## 2.4.5 (26.12.2026)

- **Mengen stimmen jetzt genau:** Aus 0,5 g Hefe wurde in der Anzeige 1 g, aus
  325 ml Wasser 330 ml. Bei der Personenzahl des Grundrezepts zeigt die App
  jetzt genau die Menge, die im Rezept steht.
- Beim Umrechnen auf andere Personenzahlen wird viel feiner gerundet: ab 10 g auf
  ganze Gramm, darunter auf Zehntel, unter 1 g auf Hundertstel. Dasselbe gilt für ml.
- Das Einkaufsfenster rundet Mengen unter 10 g oder ml nicht mehr auf.
- **Bitte prüfen:** Rezepte, die du mit „Rezept auf neue Grundmenge umrechnen“
  dauerhaft geändert hast, wurden mit den grob gerundeten Mengen gespeichert.
  Alle anderen Rezepte sind richtig gespeichert, dort war nur die Anzeige falsch.

## 2.4.4 (25.12.2026)

- **Anleitung für Ollama:** Unter Einstellungen → Lokale KI steht jetzt Schritt für
  Schritt, was du nach der Installation anklicken musst. In der Hilfe gibt es
  dieselbe Anleitung mit Bildern.
- **Lokale KI (Ollama), richtiges Modell:** Das bisher vorgeschlagene Modell
  „qwen3-vl“ denkt vor jeder Antwort sehr lange nach und wird dabei oft nicht
  fertig. Vorschlag ist jetzt „qwen3-vl:8b-instruct“, das ohne langes Nachdenken antwortet. Das
  Windows-Setup wählt schon immer ein solches Modell.
- Bleibt ein Modell beim Nachdenken hängen, sagt die Meldung das und nennt ein
  passendes Modell.
- Bricht Ollama selbst ab, weil sich das Modell wiederholt („token repeat limit
  reached“), versucht es die App jetzt noch einmal mit anderen Einstellungen.
- Die KI erfindet keine Herkunft mehr („Rezept von Oma Erna“), wenn im Rezept
  keine steht.

## 2.4.3 (25.12.2026)

- **Lokale KI (Ollama) fährt sich nicht mehr minutenlang fest:** Kleine Modelle
  wiederholen manchmal endlos dasselbe. Die App merkt das jetzt schnell, bricht
  ab und versucht es von selbst noch einmal mit anderen Einstellungen.
- Klappt es auch dann nicht, sagt die Meldung, was hilft. Bei gedrucktem Text ist
  das oft „Ohne KI lesen (Texterkennung)“.

## 2.4.2 (25.12.2026)

- **Lokale KI (Ollama) wird bei langen Rezepten nicht mehr nach 20 Minuten
  abgebrochen:** Solange Ollama etwas schreibt, wartet die App weiter. Bisher
  kam dann „keine Verbindung“, obwohl Ollama lief.
- Die Fortschrittsanzeige zeigt, ob die lokale KI noch nachdenkt oder schon
  schreibt.
- Fehlermeldungen unterscheiden jetzt, ob Ollama nicht läuft, zu langsam ist
  oder mittendrin abgebrochen hat.

## 2.4.1 (25.12.2026)

- **Lokale KI (Ollama) bricht bei langen Rezepten nicht mehr mittendrin ab:**
  Ollama bekommt jetzt so viel Platz, wie Videotext, Fotos und Rezept brauchen.
  Bisher galt Ollamas kleine Voreinstellung, und beim YouTube-Import kam dann
  „Die Antwort war kein gültiges JSON“. Das braucht etwas mehr Arbeitsspeicher.
- Wird eine Antwort von Ollama trotzdem abgeschnitten, sagt die App das
  verständlich.

## 2.4.0 (24.12.2026)

- **Neuer Knopf „Ollama testen“** unter Einstellungen → Lokale KI: prüft nur
  Ollama, auch wenn ein anderer KI-Dienst eingestellt oder Ollama nur
  Ersatz-Dienst ist. Der Test sagt, ob Ollama läuft, ob das Modell da ist und ob
  es ein Beispielbild lesen kann, dazu die Dauer und ob Grafikkarte oder
  Prozessor rechnet.
- Nach „Modell in Ollama laden“ stehen Dienst und Modell gleich in den Feldern
  darüber. Bisher blieben sie leer, und „Speichern“ löschte den Eintrag wieder.
- Das Beispielbild beim Testen hat größere Schrift, damit auch kleine Modelle
  es lesen können.

## 2.3.5 (24.12.2026)

- **Lokale KI (Ollama) gibt bei Netzfehlern nicht mehr sofort auf:** Bricht das
  Herunterladen des Modells ab, versucht es die App mehrmals von selbst weiter.
  Schon Geladenes bleibt erhalten.
- „Modell in Ollama laden“ nimmt in der Windows-Version jetzt das Modell, das
  das Setup für den PC ausgesucht hat, statt immer des großen Standardmodells.
- Fehlermeldungen sagen verständlich, woran es liegt. Die technische Meldung
  lässt sich aufklappen.

## 2.3.4 (24.12.2026)

- **Sicherheit:** Der Schutz vor Änderungen durch fremde Webseiten griff nicht,
  wenn die App im Heimnetz direkt über http geöffnet war (Docker oder
  freigegebener Port 8099). Jetzt gilt er auch dort. Wer einen eigenen
  Reverse-Proxy ohne https nutzt, muss den Namen als `Host` oder
  `X-Forwarded-Host` weitergeben, sonst lehnt die App das Speichern ab.
- Rezept-Dateien mit fehlenden oder doppelten internen Nummern überschreiben
  beim Öffnen keine Zutaten oder Schritte mehr.

## 2.3.3 (24.12.2026)

- **Sicherheit, bitte aktualisieren:** Eine manipulierte Rezept-Datei (.granny
  oder .json) konnte beim Öffnen fremden Programmcode in der App ausführen.
  Rezept-Dateien werden jetzt streng geprüft und nur noch bekannte Felder
  übernommen.
- Die Quelle eines Rezepts wird nur noch bei echten Web-Adressen ein Link,
  sonst steht dort der Text.
- Fremde Webseiten können im Browser keine Änderungen mehr an die App schicken.
  Die Windows-Version antwortet nur noch auf Aufrufe vom eigenen Rechner.

## 2.3.2 (24.12.2026)

- Vorbereitung für die Windows-Version: Die App merkt sich, welche Modelle sie
  selbst in Ollama auf dem eigenen PC geladen hat, damit sie sich beim
  Deinstallieren wieder entfernen lassen. Im Add-on ändert sich nichts.

## 2.3.1 (24.12.2026)

- **iPhone-Fotos (HEIC):** Zum Lesen nutzt die App jetzt einen schlankeren
  Baustein. An der Bedienung ändert sich nichts.

## 2.3.0 (24.12.2026)

- **YouTube-Import mit Foto:** In der Vorschau gibt es jetzt den Haken
  „Vorschaubild des Videos als Rezeptfoto übernehmen“. Du entscheidest bei
  jedem Import selbst. Mit Haken wird das Bild in der App gespeichert und mit
  Quellenangabe (youtube.com) gezeigt und gedruckt.
- Beim **Teilen als Rezept-Datei** (.granny) bleibt so ein Video-Vorschaubild
  draußen, weil es dem Kanal gehört. Eigene Fotos werden wie bisher
  mitgeschickt.

## 2.2.2 (22.12.2026)

- **Rezeptfotos beim Import aus Links kommen zuverlässiger an:** Viele
  Rezeptseiten liefern ihre Fotos über Server, die die App bisher abgewiesen
  haben (fremde Programmkennung, fehlende Herkunftsseite oder unklarer
  Dateityp). Dann blieb nur ein Verweis aufs Web-Bild, der später oft nicht
  mehr lud. Jetzt meldet sich die App wie ein Browser, nennt die Rezeptseite
  als Herkunft und erkennt das Bild am Inhalt – das Foto wird beim Speichern
  fest in der App abgelegt.
- **Fotos aus anderen Apps:** Beim Umzug aus Nextcloud Kochbuch, Mealie
  (Rezept-JSON), Paprika und Plan to Eat werden auch Fotos übernommen, die
  dort nur als Web-Adresse stehen, und beim Speichern lokal abgelegt.

## 2.2.1 (22.12.2026)

- **Blinkendes Licht repariert:** Bisher nutzte die App die Blink-Funktion von
  Home Assistant, die viele Lampen (z. B. WiZ und WLED) gar nicht können – dort
  passierte nichts. Jetzt schaltet die App das Licht selbst etwa 10 Sekunden
  lang aus und an und stellt danach den vorherigen Zustand wieder her. Neuer
  Knopf **„Licht testen“** in den Einstellungen.
- **Importieren aufgeräumt:** Link, Rezept-Datei und „andere App“ sind jetzt
  ein gemeinsames Feld neben „Foto, Handschrift oder PDF“. Für Dateien gibt es
  nur noch einen Knopf, die App erkennt selbst, was es ist.

## 2.2.0 (19.12.2026)

- **Fortschrittsanzeige beim KI-Import:** Statt nur „bitte warten“ zeigt die
  App jetzt, was gerade passiert – „Datei wird hochgeladen“, „Fotos werden
  vorbereitet“, „KI liest das Rezept (Dienst · Modell)“, „Vorschau wird
  gebaut“ – mit einer laufenden Uhr je Schritt und insgesamt. Muss die KI
  nachbessern oder springt der Ersatz-Dienst ein, steht das auch da. Gilt
  auch für den YouTube-Import.
- **Neu: Rezept ohne KI lesen (Texterkennung).** Knopf „Ohne KI lesen“ beim
  Foto-/PDF-Import: liest gedruckten Text (Kochbuchseite, Ausdruck, PDF) und
  erkennt Zutaten, Anleitung und Portionen nach festen Regeln. Handschrift
  geht damit kaum – dafür bleibt die KI. Was nicht zugeordnet werden konnte,
  steht komplett in den Notizen. PDFs mit echtem Text werden direkt gelesen.
  Das Add-on bringt dafür das freie Programm Tesseract mit (das Update dauert
  einmalig etwas länger).
- **Lokale KI (Ollama):** Neuer Bereich in den Einstellungen – „Modell in
  Ollama laden“ lädt ein Bildmodell auf deinen Ollama-Server (mit Anzeige des
  Downloads) und trägt Ollama als KI-Dienst ein, bzw. als Ersatz-Dienst, wenn
  schon ein anderer eingerichtet ist. Lokale Modelle dürfen jetzt bis zu
  20 Minuten rechnen, bevor abgebrochen wird.

## 2.1.0 (18.12.2026)

- **Neu: Rezepte aus YouTube-Videos.** Einfach den Link zum Kochvideo bei
  „Importieren → Aus einem Link“ einfügen (auch youtu.be und Shorts).
  - **Ohne KI:** Steht das Rezept in der Videobeschreibung, werden Zutaten,
    Portionen und – falls vorhanden – die Anleitung übernommen. Steht dort
    keins, sagt die App das klar.
  - **Mit KI** (wenn in den Einstellungen ein KI-Dienst eingerichtet ist):
    Die App liest zusätzlich das Gesprochene (Untertitel) und erstellt das
    komplette Rezept mit Anleitung. Mengen und Zeiten, die nur gesagt wurden,
    sind zum Prüfen markiert. Gibt YouTube keine Untertitel heraus, steht in
    der Vorschau, dass nur die Beschreibung genutzt wurde.
  - Wie immer erst Vorschau, dann speichern. Bilder aus dem Video werden
    nicht übernommen – gern ein eigenes Foto hinzufügen.
- Für die Untertitel bringt das Add-on das Werkzeug **yt-dlp** mit und hält es
  selbst aktuell (Prüfung höchstens alle 3 Tage beim Start). Das Update des
  Add-ons dauert deshalb einmalig etwas länger.

## 2.0.5 (15.12.2026)

- **Eingelegtes als eigene Lebensmittel:** Peperoni (eingelegt, auch
  Jalapeños aus dem Glas), Gewürzgurken/Cornichons/Mixed Pickles,
  Silberzwiebeln, Antipasti (Artischocken, eingelegte Paprika …) und
  eingelegter Ingwer. „Peperoni“ wird nicht mehr als grüne Paprika erkannt.
- **Gebinde- und Mengenwörter werden beim Suchen ignoriert:** Glas, Dose,
  Packung (war fehlerhaft), Flasche, Becher, Netz, Schale, Kugel, Prise,
  Msp., Spritzer, Schuss, auch mit Zahl davor („1 Glas Kirschen“), ebenso
  „eingelegt“, „geröstet“, „entsteint“, „ohne Stein“.
- **Gelbe Zutaten werden nachgebessert:** Gibt es nach einem Update einen
  sicheren Treffer, ersetzt er eine noch nicht bestätigte (gelbe) Zuordnung.
  Bestätigte Zuordnungen bleiben unangetastet.

## 2.0.4 (15.12.2026)

- **Gewürze und Kräuter werden zuverlässiger erkannt:** Schreibvarianten wie
  „Chilliflocken“ oder „Chili-Flocken“, Zusätze wie „gemahlen“, „getrocknet“,
  „gerebelt“, „ganz“, „aus der Mühle“ sowie weitere Namen (Kumin, Pimentón,
  Chipotle, Szechuanpfeffer, Zitronenpfeffer, Himalayasalz, Gulaschgewürz,
  Tandoori, Baharat, Dukkah, Bockshornkleesamen …). Neu: Röstzwiebeln und
  getrocknete Tomaten.

## 2.0.3 (15.12.2026)

- **Viel mehr Zutaten werden erkannt** (rund 70 neue Einträge, über 300 neue
  Namen): Marmeladen, Konfitüren und Gelees (auch „Aprikosenmarmelade“,
  „Kirschkonfitüre“ …), Nuss-Nougat-Creme, Marzipan, Pudding, Eis, Kekse,
  Müsli, Chips und Salzgebäck; Soßen (Hollandaise, Bratensoße, Pizzasoße,
  Asia-Soßen, Grill- und Cocktailsoße), Dips (Tzatziki, Hummus, Guacamole),
  Fertigprodukte (Kartoffelpüree, Knödel, Tortellini, Pizza, Fischstäbchen,
  Döner/Gyros, Frikadellen), Wurst (Fleischwurst, Leberwurst, Leberkäse),
  Kaffee, Tee, Sekt, Spirituosen und Liköre sowie Kohlrabi, Pastinake,
  Mangold, Sprossen, frische Kräuter, Gewürzmischungen und Süßstoff.
- Schon gespeicherte Rezepte mit gelb markierten Zutaten werden beim Start
  automatisch neu zugeordnet.

## 2.0.2 (15.12.2026)

- **Getränke ergänzt:** Cola (Coca-Cola, Pepsi, Spezi), Cola Zero/light,
  Limonade (Fanta, Sprite, Tonic, Ginger Ale …), Eistee und Energydrink.
  Currywurst, Curryketchup und Currysauce werden jetzt erkannt.
- **Unbekanntes Lebensmittel direkt anlegen:** Tippst du im Rezept-Editor einen
  Namen ins Lebensmittel-Feld, den es noch nicht gibt, öffnet sich gleich ein
  Fenster zum Anlegen. Mit KI-Dienst füllt die KI die Nährwerte und Allergene
  sofort aus; du prüfst sie und speicherst. Andere Namen (z. B. „Coca-Cola“
  für Cola) funktionieren jetzt auch im Feld.
- **Gelbe Zutaten werden nachträglich zugeordnet:** Zutaten ohne Lebensmittel
  werden bei jedem Start und nach dem Anlegen eines Lebensmittels in allen
  Rezepten neu geprüft. Bewusst „ohne Zuordnung“ bleibt so.

## 2.0.1 (15.12.2026)

- **Mehr Obst** in der Lebensmittel-Datenbank: Himbeeren, Heidelbeeren,
  Johannisbeeren, Brombeeren, Stachelbeeren, Süßkirschen, Kiwi, Pfirsich/Nektarine,
  Aprikose, Pflaume/Zwetschge, Mandarine/Clementine, Grapefruit, Wassermelone,
  Honigmelone, Granatapfel, Papaya, Feige, Rhabarber, Physalis, Maracuja, Quitte,
  Kokosnuss, Apfelmus sowie getrocknete Aprikosen, Feigen, Pflaumen und Cranberries.
  Neue Rezepte bekommen damit genauere Nährwerte. Bei schon gespeicherten Rezepten
  bleibt die bisherige Zuordnung; im Editor lässt sie sich unter der Zutat ändern.

## 2.0.0 (15.12.2026)

Großes Update. **Beim ersten Start legt die App automatisch eine Sicherung an**
(Einstellungen → Sicherung → Automatische Sicherungen) und ordnet danach alle
Zutaten einem Lebensmittel zu. Deine Rezepte bleiben, wie sie sind.

- **Kalorien und Nährwerte** pro Portion und gesamt, **Nutri-Score** (Schätzung),
  BE/KE bei Diabetes, Makros als Kreisdiagramm.
- **Mein Profil**: Allergien (14 EU-Hauptallergene + eigene), Unverträglichkeiten
  (Gluten, Laktose, Histamin, Diabetes) und „Mag ich nicht“. Jedes Rezept zeigt
  eine **Ampel** mit den betroffenen Zutaten. Automatische Einschätzung, keine
  ärztliche Beratung.
- **Ersatz vorschlagen** passend zum Profil – im Rezept ersetzen oder als
  Variante speichern, auch schon in der Import-Vorschau.
- **Lebensmittel-Datenbank** mit Nährwerten, Allergenen und Abteilung im Laden;
  Werte änderbar, eigene Lebensmittel, KI-Schätzung.
- **Einkaufsliste nach Abteilungen** sortiert; im Wochenplan werden gleiche
  Lebensmittel zusammengezählt.
- **Training & Fitness**: Tagesziele, Filter High Protein / Low Carb / unter
  500 kcal, Portion passend zum Ziel, **Meal-Prep**, Tagesbilanz im Wochenplan
  und als Sensor `sensor.kochbuch_tagesbilanz`.
- **Gewürzschrank & Rubs**: Mischungen als eigene Rezepte, in Gerichten
  verlinkbar, Würzempfehlungen, Rub statt Einzelgewürze, Rubs per Foto.
- **„Was koche ich heute?“** – Vorschläge nach Profil, Vorräten (auch per
  Kühlschrank-Foto), Zeit und Wetter; mit KI auch ein ganz neues Rezept.
- **Kochstart-Erinnerung** aufs Handy in zwei Stufen („bald anfangen“ mit
  frei wählbarem Vorlauf, „letzter Aufruf“), Essenszeiten je Mahlzeit und je
  Gericht im Wochenplan.
- **Schnittstelle für Home Assistant** (Sprachassistent, Dashboard):
  `/api/ha/heute`, `/api/ha/vorschlag`, `/api/ha/rezepte`, Ereignis
  `kochbuch_kochstart` – Beispiele in der Dokumentation.
- **Import aus anderen Apps**: Mealie, Paprika, Tandoor, Nextcloud Cookbook,
  Copy Me That, Plan to Eat – mit Vorschau und Auswahl.
- **Hilfe in der App** über das „?“, mit Bildern; README überarbeitet.

## 1.5.0 (13.12.2026)

- **Heller Modus**: Unter Einstellungen → Anzeige → Farbschema „Automatisch“,
  „Hell“ oder „Dunkel“ wählen.
- Im Home-Assistant-Add-on richtet sich „Automatisch“ nach dem Design, das in
  Home Assistant eingestellt ist (Profil → Design), und wechselt mit.
- In der Windows-Version folgt „Automatisch“ der Windows-Einstellung; mit dem
  Schalter lässt es sich fest auf Hell oder Dunkel stellen.

## 1.4.1 (13.12.2026)

- In zwei Vorbild-Screenshots der Dokumentation die fremden Essensfotos aus
  dem Internet unkenntlich gemacht (Originale auch aus dem Verlauf entfernt). An der App selbst ändert
  sich nichts; sie enthält keine fremden Bilder.

## 1.4.0 (13.12.2026)

- **Rezepte als .granny-Datei teilen**: Im Teilen-Fenster „Rezept-Datei
  senden“ (WhatsApp, E-Mail, AirDrop … über das Teilen-Menü des Geräts),
  „Rezept-Datei speichern“ oder „Als Text teilen“. Die Datei enthält das
  komplette Rezept **mit Foto**.
- Empfänger importieren sie unter „Importieren → Aus einer Rezept-Datei“
  (ältere .json-Dateien gehen weiter)
- **Windows: Doppelklick auf eine .granny-Datei** öffnet das Rezept direkt
  in der App zum Übernehmen
- Wo das Teilen von Dateien blockiert ist (z. B. HA-Seitenleiste), wird die
  Datei gespeichert und kann z. B. an eine E-Mail angehängt werden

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
