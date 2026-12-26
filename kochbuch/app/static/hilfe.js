// Release 2.0: Hilfe in der App („?“-Knopf oben rechts). Bilder sind eigene
// Screenshots der App (static/hilfe/), keine Fotos aus dem Internet.
import { esc } from "./mengen.js";

const app = document.getElementById("app");

const bild = (datei, text) => `<figure class="hilfe-bild"><img src="${new URL(`hilfe/${datei}`, import.meta.url)}" alt="${esc(text)}" loading="lazy" onerror="this.parentElement.remove()"><figcaption>${esc(text)}</figcaption></figure>`;

// Reihenfolge = Inhaltsverzeichnis
const THEMEN = [
  ["start", "Erste Schritte", `
    ${bild("start.png", "Startseite mit Rezepten, Ampel und Kalorien")}
    <p>Granny's Kitchen Box ist dein Kochbuch mit Kochmodus. Ein Rezept wird Schritt für Schritt angezeigt, die Mengen stehen direkt im Text, und Timer laufen nebenbei.</p>
    <ol>
      <li><b>Übersicht:</b> Oben findest du „Was koche ich heute?“, den Wochenplan und den Import, darunter Profil, Gewürze und Lebensmittel.</li>
      <li><b>Rezept anlegen:</b> oben „+ Neu“ – selbst eintippen, einen Link einfügen oder ein Foto/PDF auslesen lassen (siehe <a href="#/hilfe/import">Importieren</a>).</li>
      <li><b>Portionen wählen:</b> In der Rezeptansicht mit − und +. Alle Mengen in Zutaten und Schritten rechnen sich mit.</li>
      <li><b>Kochen:</b> „Mit dem Kochen beginnen“ startet den Kochmodus. Wischen oder „Weiter“ blättert, der Play-Knopf startet den Timer.</li>
    </ol>
    ${bild("rezept.png", "Rezeptansicht mit Portionen-Regler, Nährwerten und Ampel")}
    <p>Wichtig beim Anlegen: <b>Für wie viele Personen ist das Rezept?</b> Alle Umrechnungen bauen auf dieser Zahl auf.</p>`],

  ["neu-in-2", "Neu in Version 2.0", `
    <ul>
      <li><b>Kalorien und Nährwerte</b> werden aus den Zutaten berechnet – pro Portion und gesamt, mit Nutri-Score (Schätzung).</li>
      <li><b>Mein Profil:</b> Allergien, Unverträglichkeiten (Gluten, Laktose, Histamin, Diabetes) und „Mag ich nicht“. Jedes Rezept bekommt eine Ampel mit den betroffenen Zutaten und Ersatz-Vorschlägen.</li>
      <li><b>Lebensmittel-Datenbank:</b> Jede Zutat ist einem Lebensmittel zugeordnet. Daraus kommen Nährwerte, Allergene und die Abteilung im Laden.</li>
      <li><b>Gewürzschrank &amp; Rubs:</b> eigene Gewürzmischungen als Rezept, Empfehlungen passend zum Fleisch, Rub statt vieler Einzelgewürze.</li>
      <li><b>Was koche ich heute?</b> Vorschläge aus deinen Rezepten – passend zu Profil, Zeit und dem, was da ist.</li>
      <li><b>Training &amp; Fitness:</b> Tagesziele, Makros, Portion passend zum Ziel, Meal-Prep für mehrere Tage.</li>
      <li><b>Kochstart-Erinnerung</b> aufs Handy, wenn ein Gericht im Wochenplan steht.</li>
      <li><b>Import aus anderen Apps:</b> Mealie, Paprika, Tandoor, Nextcloud Kochbuch, Copy Me That, Plan to Eat.</li>
      <li><b>Home Assistant:</b> neue Schnittstelle für Automationen, Sprachassistent und Dashboard.</li>
    </ul>
    <h3>Was beim Update passiert ist</h3>
    <p>Beim ersten Start von 2.0 hat die App <b>vorher automatisch eine Sicherung</b> angelegt (Einstellungen → Sicherung → Automatische Sicherungen). Danach wurden alle Zutaten deiner Rezepte einem Lebensmittel zugeordnet. Wo das nicht eindeutig war, ist das Rezept mit <span class="z-marke pruefen">prüfen</span> markiert – in der Rezeptliste über den Filter „Zu prüfen“ findest du sie.</p>`],

  ["import", "Importieren", `
    <p>Unter „+ Neu“ → „Importieren“ gibt es zwei Felder: links <b>Foto, Handschrift oder PDF</b>, rechts <b>Link, Rezept-Datei oder andere App</b>. Bei Dateien erkennt die App selbst, was es ist.</p>
    <ul>
      <li><b>Link:</b> Adresse einer Rezeptseite einfügen. Funktioniert bei den meisten großen Rezeptseiten.</li>
      <li><b>YouTube-Video:</b> Link zum Kochvideo ins gleiche Feld. <b>Ohne KI</b> übernimmt die App nur ein Rezept, das in der Videobeschreibung steht (Zutatenliste, Anleitung falls vorhanden). <b>Mit KI</b> liest sie zusätzlich das Gesprochene (Untertitel) und schreibt die komplette Anleitung; nur gesagte Mengen und Zeiten sind zum Prüfen markiert. Gibt YouTube keine Untertitel heraus, steht in der Vorschau, dass nur die Beschreibung genutzt wurde. Das Vorschaubild des Videos kannst du in der Vorschau per Haken als Rezeptfoto übernehmen; beim Teilen als Rezept-Datei bleibt es draußen. Ein eigenes Foto geht natürlich auch.</li>
      <li><b>Foto oder PDF (KI):</b> Rezeptkarte, Kochbuchseite, Screenshot oder <b>Omas handschriftliches Rezept</b>. Mehrere Fotos pro Rezept sind möglich. Dafür muss in den Einstellungen ein KI-Dienst eingerichtet sein. Während die KI liest, zeigt die App die einzelnen Schritte und eine laufende Uhr.</li>
      <li><b>Foto oder PDF ohne KI (Texterkennung):</b> Knopf „Ohne KI lesen“. Liest <b>gedruckten</b> Text (Kochbuchseite, Ausdruck, PDF) und sucht darin Überschriften wie „Zutaten“ und „Zubereitung“. Handschrift kann die Texterkennung kaum lesen. Was nicht zugeordnet werden konnte, steht komplett in den Notizen. In der Windows-Version wird die Texterkennung per Häkchen im Setup mitinstalliert.</li>
      <li><b>Lokale KI (Ollama):</b> KI auf dem eigenen Rechner, ohne API-Key und ohne dass Fotos das Haus verlassen. Windows: Häkchen „Lokale KI“ im Setup – die App lädt danach das Modell und trägt es selbst ein. Ohne passende Grafikkarte dauert ein Foto einige Minuten. <a href="#/hilfe/ollama">Anleitung mit Bildern</a></li>
      <li><b>Gewürzmischung / Rub:</b> Haken „Das ist eine Gewürzmischung“ setzen – dann wird z. B. ein Etikett oder ein Rub-Rezept als Mischung gespeichert.</li>
      <li><b>Rezept-Datei (.granny):</b> ein geteiltes Rezept einlesen.</li>
      <li><b>Aus einer anderen App:</b> Export-Datei aus Mealie, Paprika, Tandoor, Nextcloud Kochbuch, Copy Me That oder Plan to Eat.</li>
    </ul>
    <p>Es wird <b>nie direkt gespeichert</b>: Du siehst immer erst eine Vorschau. Unsichere Stellen sind markiert, die Portionenzahl musst du bestätigen. Passt ein Rezept nicht zu deinem Profil, bietet die Vorschau Ersatz an (Original behalten, ersetzen oder als Variante speichern).</p>
    ${bild("import.png", "Import-Seite")}`],

  ["ollama", "Lokale KI (Ollama) einrichten", `
    <p>Mit Ollama läuft die KI auf deinem eigenen Rechner: ohne API-Key, und deine Fotos bleiben zu Hause. Nach der Installation sind es nur ein paar Klicks.</p>
    <h3>1. Ollama installieren</h3>
    <p><b>Windows:</b> Im Setup von Granny's Kitchen Box das Häkchen „Lokale KI“ setzen. Das geht auch nachträglich, einfach das Setup noch einmal ausführen. Danach läuft Ollama im Hintergrund. Öffnet sich dabei ein Ollama-Fenster, kannst du es schließen. Anmelden musst du dich dort nicht.</p>
    <p>Mit diesem Häkchen macht die App die Schritte 2 und 3 beim ersten Start von selbst. Dann geht es für dich bei Schritt 4 weiter, sobald „Lokale KI bereit“ in den Einstellungen steht.</p>
    <p><b>Home Assistant:</b> Ollama läuft auf einem anderen Rechner oder Server in deinem Heimnetz. Dort muss der Zugriff aus dem Netzwerk erlaubt sein.</p>
    <h3>2. Ollama als Dienst auswählen</h3>
    <p>In der App die <a href="#/einstellungen">Einstellungen</a> öffnen und bis „KI-Import“ gehen. Unter <b>Dienst</b> „Ollama (lokal)“ auswählen. Bei <b>Modell</b> wählst du die Größe: klein (ab 8 GB Arbeitsspeicher), mittel (ab 12 GB) oder groß (ab 16 GB, am besten mit guter Grafikkarte). Ist ein Modell für deinen PC sehr groß, sagt dir die App das vor dem Laden. Du kannst es trotzdem laden. Die <b>Server-Adresse</b> brauchst du nur, wenn Ollama auf einem anderen Rechner läuft, zum Beispiel <code>http://192.168.178.20:11434</code>.</p>
    ${bild("ollama-1.png", "Einstellungen: bei „Dienst“ Ollama (lokal) auswählen")}
    <h3>3. Modell laden</h3>
    <p>Etwas weiter unten bei „Lokale KI (Ollama)“ auf <b>„Modell in Ollama laden“</b> klicken und warten, bis „Lokale KI bereit“ erscheint. Das sind einige GB und dauert je nach Internet 10 bis 60 Minuten. Du kannst die App solange normal benutzen.</p>
    ${bild("ollama-2.png", "Nach dem Laden steht dort „Lokale KI bereit“")}
    <h3>4. Testen</h3>
    <p>Auf <b>„Ollama testen“</b> klicken. Die App lässt die KI ein kleines Beispielrezept lesen. Kommt „Verbindung klappt“, ist alles fertig. Wie lange der Test gedauert hat, steht dabei. Ein ganzes Rezept dauert ein Mehrfaches davon.</p>
    ${bild("ollama-3.png", "Der Test hat geklappt")}
    <h3>5. Speichern und loslegen</h3>
    <p>Ganz unten auf <b>„Speichern“</b> klicken. Danach unter <a href="#/import">Importieren</a> „Fotos oder PDF wählen“ und dann <b>„Mit KI auslesen“</b> anklicken.</p>
    ${bild("ollama-4.png", "Import: erst das Foto wählen, dann „Mit KI auslesen“")}
    <h3>Wenn es hakt</h3>
    <ul>
      <li><b>„Ollama antwortet nicht“:</b> Ollama über das Windows-Startmenü starten und noch einmal testen.</li>
      <li><b>Es dauert sehr lange:</b> Im Feld „Modell“ ein kleineres eintragen und laden: <code>qwen3-vl:4b-instruct</code> oder <code>qwen3-vl:2b-instruct</code>. Kleine Modelle sind ungenauer, vor allem bei 2b stimmen Mengen öfter nicht.</li>
      <li><b>Das Modell „denkt erst lange nach“:</b> Es fehlt der Zusatz <code>-instruct</code>. Nimm eines der Modelle mit diesem Zusatz.</li>
      <li><b>Mengen sind falsch oder die KI verrennt sich:</b> Wenn du <code>qwen3-vl:2b-instruct</code> benutzt, nimm <code>qwen3-vl:4b-instruct</code>. Das ist genauer, braucht aber mehr Zeit und Arbeitsspeicher.</li>
      <li><b>Sehen, was die KI schreibt:</b> In den Einstellungen bei „Lokale KI (Ollama)“ den Haken <b>„KI-Ausgabe mitlesen (Fehlersuche)“</b> setzen und unten speichern. Beim nächsten Import mit Ollama erscheint der Text live unter den Schritten. „Kopieren“ nimmt alles mit, zum Beispiel für eine Fehlermeldung.</li>
      <li><b>Gedruckter Text:</b> Hier ist „Ohne KI lesen (Texterkennung)“ meist viel schneller.</li>
    </ul>`],

  ["fremd", "Aus anderen Apps umziehen", `
    <table class="hilfe-tabelle">
      <tr><th>App</th><th>So bekommst du die Datei</th></tr>
      <tr><td>Mealie</td><td>Einstellungen → Sicherungen → Sicherung erstellen und herunterladen (ZIP). Einzelne Rezepte als JSON gehen auch.</td></tr>
      <tr><td>Paprika</td><td>Datei → Exportieren → „Paprika Recipe Format“ (.paprikarecipes)</td></tr>
      <tr><td>Tandoor</td><td>Export → Format „Default“ (ZIP)</td></tr>
      <tr><td>Nextcloud Kochbuch</td><td>Ordner „Recipes“ aus der Nextcloud als ZIP herunterladen</td></tr>
      <tr><td>Copy Me That</td><td>Account → Export (ZIP mit HTML)</td></tr>
      <tr><td>Plan to Eat</td><td>Recipes → Export (CSV)</td></tr>
    </table>
    <p>Danach siehst du alle gefundenen Rezepte in einer Liste, wählst aus, welche du übernehmen willst, und prüfst die Portionen. Fehlt eine Portionenzahl, ist das Feld rot.</p>`],

  ["kochmodus", "Kochmodus und Timer", `
    <ul>
      <li>Ein Schritt pro Bildschirm, große Schrift. Mengen sind schon umgerechnet und hervorgehoben.</li>
      <li>Timer starten mit dem Play-Knopf. Mehrere Timer können gleichzeitig laufen, sie bleiben unten in einer Leiste sichtbar.</li>
      <li>Im Add-on laufen Timer auf dem Server weiter, auch wenn das Tablet gesperrt ist. Bei Ablauf: Ton, Sprachansage, Push und auf Wunsch ein blinkendes Licht (etwa 10 Sekunden, danach ist es wieder wie vorher).</li>
      <li>Die App misst, wie lange du wirklich brauchst. Nach ein paar Mal Kochen siehst du „Bei dir: ø 1 h 35 min“.</li>
    </ul>`],

  ["einkauf", "Einkaufen", `
    <p>„Einkaufen“ in der Rezeptansicht öffnet ein Fenster: Personenzahl wählen (auch Erwachsene + Kinder), abwählen, was schon da ist, und dann auf die Home-Assistant-Einkaufsliste schicken, drucken oder als Text teilen.</p>
    <p>Neu in 2.0: Die Liste ist <b>nach Abteilungen im Laden</b> sortiert (Obst &amp; Gemüse, Kühlregal, Gewürze …). Abschaltbar in den Einstellungen. Im Wochenplan werden gleiche Lebensmittel aus mehreren Rezepten zusammengezählt.</p>
    ${bild("einkauf.png", "Einkaufsfenster nach Abteilungen")}`],

  ["wochenplan", "Wochenplan", `
    <p>Gerichte für die Woche eintragen, mit Personenzahl und auf Wunsch eigener Uhrzeit. Neben jedem Tag stehen die <b>Kalorien pro Person</b> (eine Portion je Mahlzeit) und dein Tagesziel, falls du eins eingetragen hast.</p>
    <p>Bei jedem Gericht steht, <b>wann du anfangen musst</b>, damit das Essen pünktlich fertig ist. „Für diese Woche einkaufen“ packt alle Zutaten in eine Liste.</p>
    ${bild("wochenplan.png", "Wochenplan mit Kalorien und Kochstart")}`],

  ["kochstart", "Kochstart-Erinnerung", `
    <p>Steht ein Gericht im Wochenplan, rechnet die App von der Essenszeit rückwärts: mit deiner eigenen gemessenen Kochzeit, sonst mit den Timern im Rezept plus etwas Arbeitszeit.</p>
    <ol>
      <li><b>Erinnerung</b> („In 30 Minuten mit Köfte anfangen …“) – die Minuten stellst du selbst ein.</li>
      <li><b>Letzter Aufruf</b> („Jetzt anfangen, sonst wird es knapp“).</li>
    </ol>
    <p>Beide Stufen sind einzeln abschaltbar (Einstellungen → Kochstart-Erinnerung). Die Nachricht geht an die Handys, die bei „Push-Benachrichtigung“ angehakt sind. Nur mit Home Assistant.</p>`],

  ["profil", "Mein Profil und die Ampel", `
    <p>Im Profil kreuzt du an, was du nicht verträgst. Es gibt drei Stufen:</p>
    <ul>
      <li><span class="ampel-punkt rot"></span> <b>Allergie</b> – die 14 EU-Hauptallergene und eigene. Strengste Stufe: Rezept wird rot.</li>
      <li><span class="ampel-punkt gelb"></span> <b>Unverträglichkeit</b> – Gluten, Laktose, Histamin (mit Liste verträglich / kleine Mengen / meiden und eigenen Auslösern), Diabetes (BE/KE pro Portion).</li>
      <li><b>Mag ich nicht</b> – wird dezent markiert, ohne Warnung.</li>
    </ul>
    <p>Jedes Rezept zeigt dann eine Ampel mit den betroffenen Zutaten und einen Knopf <b>„Ersatz vorschlagen“</b> (z. B. Reismehl statt Weizenmehl). Du kannst das Rezept ändern oder eine Variante speichern – das Original bleibt.</p>
    <p class="warnhinweis"><b>Automatische Einschätzung, keine ärztliche Beratung.</b> Die App kennt nur die Zutaten, die im Rezept stehen. Packungsangaben (Spuren, Zusätze) bitte immer selbst prüfen.</p>
    ${bild("profil.png", "Profil mit drei Stufen")}`],

  ["naehrwerte", "Kalorien und Nährwerte", `
    <p>Die App rechnet aus den Zutaten: Kalorien, Eiweiß, Kohlenhydrate, Zucker, Fett, Ballaststoffe und Salz – pro Portion und gesamt. Dazu der <b>Nutri-Score</b> (als Schätzung, nicht amtlich) und bei Diabetes BE bzw. KE.</p>
    <ul>
      <li>Grundlage sind <b>Durchschnittswerte</b> je Lebensmittel. Die echten Werte schwanken je nach Sorte und Marke.</li>
      <li>Stückzutaten („1 Zwiebel“) werden mit einem Durchschnittsgewicht gerechnet, Löffel über die Dichte.</li>
      <li>Kann eine Zutat nicht berechnet werden, steht das unter der Tabelle. Dann einfach im Editor ein Lebensmittel zuordnen.</li>
      <li>„Portion passend zu meinem Ziel“ stellt die Portionen so ein, dass eine Mahlzeit zu deinem Tagesziel passt.</li>
    </ul>
    ${bild("naehrwerte.png", "Nährwerte pro Portion mit Nutri-Score und Makros")}`],

  ["lebensmittel", "Lebensmittel-Datenbank", `
    <p>Hier stehen alle Lebensmittel mit Nährwerten je 100 g, Allergenen, Histamin-Einstufung, Stückgewicht und Abteilung im Laden. Die mitgelieferten Werte sind gerundete Durchschnittswerte.</p>
    <ul>
      <li><b>Eigenes Lebensmittel anlegen</b> – z. B. ein bestimmtes Produkt mit den Werten von der Packung.</li>
      <li><b>Werte ändern</b> – deine Änderung bleibt bei Updates erhalten. „Auf Standard zurück“ stellt den Lieferzustand wieder her.</li>
      <li><b>KI schätzen lassen</b> – füllt die Felder mit einer Schätzung, die du prüfst, bevor du speicherst.</li>
    </ul>
    <p>Im Rezept-Editor steht unter jeder Zutat das zugeordnete Lebensmittel. Ist es gelb markiert, war die Zuordnung unsicher – kurz prüfen und mit ✓ bestätigen.</p>`],

  ["papierkorb", "Papierkorb", `
    <p>Ein gelöschtes Rezept ist nicht sofort weg: Es liegt <b>30 Tage</b> im Papierkorb. Du findest ihn auf der Startseite in der Zeile unter der Überschrift.</p>
    <ul>
      <li><b>Zurückholen:</b> Das Rezept ist wieder da wie vorher, mit Fotos, Kochzeiten, Kochbüchern und seinen Einträgen im Wochenplan.</li>
      <li><b>Endgültig löschen:</b> Das Rezept wird sofort gelöscht, mit Fotos und Kochzeiten. Das lässt sich nicht rückgängig machen. Nach 30 Tagen macht die App das von selbst.</li>
      <li>Solange ein Rezept im Papierkorb liegt, taucht es nirgends sonst auf. Im Wochenplan steht dann „(gelöschtes Rezept)“.</li>
      <li>In der <b>Sicherung</b> sind Rezepte aus dem Papierkorb nicht enthalten.</li>
    </ul>`],

  ["gewuerze", "Gewürzschrank & Rubs", `
    <ul>
      <li><b>Gewürzschrank:</b> Hake an, was du zu Hause hast. Das nutzen die Vorschläge und der Gewürzersatz.</li>
      <li><b>Rubs und Mischungen</b> sind eigene Rezepte (Art „Gewürzmischung“). In einem Gericht kannst du eine Zutat mit einer Mischung verknüpfen – dann zählen Nährwerte und Allergene der Mischung mit.</li>
      <li><b>Empfehlungen:</b> Welche Gewürze passen zu Rind, Geflügel, Fisch, Gemüse …</li>
      <li><b>Rub statt Einzelgewürze:</b> In der Rezeptansicht unter „Würzen“ schlägt die App eine vorhandene Mischung vor, die mehrere Gewürze des Rezepts ersetzt – mit umgerechneter Menge und den Gewürzen, die noch fehlen.</li>
    </ul>`],

  ["heute", "Was koche ich heute?", `
    <p>Sag der App, was du da hast (oder fotografiere den Kühlschrank, wenn ein KI-Dienst eingerichtet ist) und wie viel Zeit du hast. Sie schlägt passende Rezepte aus deiner Sammlung vor – Rezepte mit roter Ampel nie.</p>
    <p>Mit KI gibt es zusätzlich eine kurze Begründung und auf Wunsch ein <b>neues Rezept</b>, das als Entwurf zum Prüfen geöffnet wird.</p>`],

  ["fitness", "Training & Fitness", `
    <ul>
      <li><b>Tagesziele</b> für Kalorien, Eiweiß, Kohlenhydrate und Fett im Profil eintragen.</li>
      <li>Filter <b>High Protein</b>, <b>Low Carb</b> und <b>unter 500 kcal</b> in der Rezeptliste (werden automatisch erkannt).</li>
      <li><b>Portion passend zum Ziel</b> in der Nährwert-Tabelle.</li>
      <li><b>Meal-Prep:</b> einmal kochen, auf mehrere Tage im Wochenplan verteilen.</li>
      <li><b>Tagesbilanz</b> im Wochenplan und als Sensor <code>sensor.kochbuch_tagesbilanz</code> in Home Assistant.</li>
    </ul>`],

  ["homeassistant", "Home Assistant", `
    <p>Als Add-on ist die App automatisch mit Home Assistant verbunden. Neu in 2.0:</p>
    <ul>
      <li><code>sensor.kochbuch_tagesbilanz</code> – Kalorien heute laut Wochenplan, mit Ziel, Rest und nächstem Essen.</li>
      <li>Ereignis <code>kochbuch_kochstart</code> – für eigene Automationen (z. B. Küchenlicht an).</li>
      <li>Schnittstelle <code>/api/ha/heute</code>, <code>/api/ha/vorschlag</code> und <code>/api/ha/rezepte</code> – z. B. für den Sprachassistenten („Was gibt es heute?“). Beispiele stehen in der Add-on-Dokumentation.</li>
    </ul>`],

  ["einstellungen", "Einstellungen", `
    <ul>
      <li><b>Home Assistant:</b> Timer-Helfer, Sprachansage, Push, Licht.</li>
      <li><b>Kochstart-Erinnerung</b> und <b>Essenszeiten</b>.</li>
      <li><b>Einkaufen:</b> Grundvorrat, Aufrunden, Sortierung nach Abteilung, Faktoren für Kinder.</li>
      <li><b>KI-Dienst:</b> Claude, Gemini, OpenAI oder ein lokales Modell (Ollama). Den API-Key bekommst du beim jeweiligen Anbieter. Wie du Ollama einrichtest, steht unter <a href="#/hilfe/ollama">Lokale KI (Ollama)</a>.</li>
      <li><b>Sicherung:</b> alles in einer ZIP-Datei herunterladen oder einspielen. Automatische Sicherungen vor Updates findest du dort auch.</li>
    </ul>`],
];

export function zeigeHilfe(thema = "") {
  const aktiv = THEMEN.find(([k]) => k === thema);
  app.onclick = null;
  app.innerHTML = `
    <a class="zurueck" href="${aktiv ? "#/hilfe" : "#/"}">‹ ${aktiv ? "Hilfe" : "Alle Rezepte"}</a>
    <div class="kopf"><h1>${aktiv ? esc(aktiv[1]) : "Hilfe"}</h1></div>
    ${aktiv ? `<article class="hilfe">${aktiv[2]}</article>
      <nav class="hilfe-weiter">${THEMEN.filter(([k]) => k !== thema).map(([k, t]) => `<a class="knopf klein" href="#/hilfe/${k}">${esc(t)}</a>`).join("")}</nav>`
    : `<ul class="hilfe-liste">${THEMEN.map(([k, t]) => `<li><a href="#/hilfe/${k}">${esc(t)}</a></li>`).join("")}</ul>
       <p class="feldhinweis">Granny's Kitchen Box – dein Kochbuch mit Kochmodus. Alle Daten bleiben auf deinem Server bzw. Rechner.</p>`}`;
  window.scrollTo(0, 0);
}
