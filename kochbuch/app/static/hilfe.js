// Release 2.0: Hilfe in der App („?“-Knopf oben rechts). Bilder sind eigene
// Screenshots der App (static/hilfe/), keine Fotos aus dem Internet.
import { esc } from "./mengen.js";
import { ANLEITUNGEN, anleitungHtml } from "./kianbieter.js";

const app = document.getElementById("app");

const bild = (datei, text) => `<figure class="hilfe-bild"><img src="${new URL(`hilfe/${datei}`, import.meta.url)}" alt="${esc(text)}" loading="lazy" onerror="this.parentElement.remove()"><figcaption>${esc(text)}</figcaption></figure>`;

// Reihenfolge = Inhaltsverzeichnis
const THEMEN = [
  // ----- Zum Einstieg -----
  ["start", "Erste Schritte", `
    <p>Granny's Kitchen Box ist dein Kochbuch auf dem Bildschirm. Du sammelst darin Rezepte, und beim Kochen führt dich die App Schritt für Schritt durch.</p>
    ${bild("start.png", "Die Startseite mit deinen Kochbüchern")}
    <h3>Das erste Rezept in vier Schritten</h3>
    <ol>
      <li><b>Rezept anlegen.</b> Klicke auf der Startseite oben auf <b>„+ Neues Rezept“</b> und tippe es ein. Oder klicke auf <b>„Importieren“</b> und lass die App ein Rezept von einer Internetseite, einem Foto oder einem YouTube-Video übernehmen. Mehr dazu unter <a href="#/hilfe/import">Rezepte importieren</a>.</li>
      <li><b>Personenzahl eintragen.</b> Gib an, für wie viele Personen die Mengen gedacht sind. Das ist die wichtigste Angabe, denn damit rechnet die App alle Mengen um.</li>
      <li><b>Portionen wählen.</b> Öffne das Rezept. Mit <b>−</b> und <b>+</b> stellst du ein, für wie viele du heute kochst. Alle Mengen ändern sich sofort mit.</li>
      <li><b>Kochen.</b> Klicke auf <b>„Mit dem Kochen beginnen“</b>. Jetzt siehst du immer nur einen Schritt in großer Schrift. Mit „Weiter“ geht es zum nächsten.</li>
    </ol>
    ${bild("rezept.png", "Ein Rezept: Mit − und + änderst du die Portionen")}
    <h3>Was ist wo auf der Startseite?</h3>
    <ul>
      <li><b>Zahnrad:</b> die <a href="#/hilfe/einstellungen">Einstellungen</a>.</li>
      <li><b>Fragezeichen:</b> diese Hilfe. Auf vielen Seiten öffnet es gleich das passende Thema.</li>
      <li><b>Was koche ich heute?:</b> <a href="#/hilfe/heute">Vorschläge</a> aus deinen Rezepten.</li>
      <li><b>Wochenplan:</b> <a href="#/hilfe/wochenplan">planen</a>, was es wann gibt.</li>
      <li><b>Papierkorb:</b> gelöschte Rezepte <a href="#/hilfe/papierkorb">zurückholen</a>.</li>
    </ul>
    <p>Du kannst nichts kaputt machen: Gelöschte Rezepte bleiben 30 Tage im Papierkorb.</p>`],

  ["neu-in-2-5", "Neu in Version 2.5", `
    <ul>
      <li><b>Kochbücher auf der Startseite:</b> Statt aller Rezepte siehst du zuerst deine Kochbücher. Willst du lieber wieder alle Rezepte sehen, nimm den Haken bei „Kochbücher anzeigen“ weg. <a href="#/hilfe/kochbuecher">Mehr dazu</a></li>
      <li><b>Ein Kochbuch, das immer da ist:</b> Darin liegen alle Rezepte, die in keinem anderen Kochbuch sind. Es heißt am Anfang „Meine Rezepte“, und du darfst es umbenennen.</li>
      <li><b>Alle Filter an einer Stelle:</b> Low Carb, viel Eiweiß, Schlagwörter und mehr findest du jetzt hinter dem Knopf „Filter“. <a href="#/hilfe/suche">Mehr dazu</a></li>
      <li><b>KI-Lampe beim Import:</b> Du siehst sofort, ob eine KI verbunden ist.</li>
      <li><b>API-Key leicht gemacht:</b> In den Einstellungen steht für jeden Anbieter, wie du an den Schlüssel kommst. <a href="#/hilfe/api-key">Mehr dazu</a></li>
      <li><b>Diese Hilfe</b> ist ausführlicher und erklärt auch Fachwörter. <a href="#/hilfe/begriffe">Zu den Begriffen</a></li>
    </ul>`],

  ["begriffe", "Begriffe einfach erklärt", `
    <dl class="hilfe-begriffe">
      <dt>Add-on</dt><dd>Eine Erweiterung für Home Assistant. Diese App gibt es als Add-on und als Windows-Programm.</dd>
      <dt>API-Key</dt><dd>Dein persönlicher Schlüssel für einen KI-Dienst. <a href="#/hilfe/api-key">Mehr dazu</a></dd>
      <dt>Browser</dt><dd>Das Programm, mit dem du Internetseiten ansiehst, zum Beispiel Chrome, Edge, Firefox oder Safari.</dd>
      <dt>Entwurf</dt><dd>Ein Rezept, das noch nicht gespeichert ist. Du prüfst es und klickst dann auf „Speichern“.</dd>
      <dt>Filter</dt><dd>Zeigt nur Rezepte, die passen, zum Beispiel nur solche mit wenig Kalorien. <a href="#/hilfe/suche">Mehr dazu</a></dd>
      <dt>GB (Gigabyte)</dt><dd>Eine Maßeinheit für Datenmengen. Ein KI-Modell ist mehrere GB groß und braucht zum Laden etwas Zeit.</dd>
      <dt>Home Assistant</dt><dd>Eine Zentrale für das Zuhause, die Lampen, Lautsprecher und mehr steuert. <a href="#/hilfe/homeassistant">Mehr dazu</a></dd>
      <dt>Importieren</dt><dd>Ein fertiges Rezept übernehmen, statt es abzutippen. <a href="#/hilfe/import">Mehr dazu</a></dd>
      <dt>KI</dt><dd>Künstliche Intelligenz. Ein Programm, das Bilder und Texte versteht. <a href="#/hilfe/ki">Mehr dazu</a></dd>
      <dt>Link</dt><dd>Die Adresse einer Internetseite. Sie beginnt meist mit <code>https://</code>.</dd>
      <dt>Modell</dt><dd>Das „Gehirn“ einer KI. Es gibt kleine, schnelle und große, genaue Modelle.</dd>
      <dt>Ollama</dt><dd>Ein kostenloses Programm, mit dem eine KI auf dem eigenen Rechner läuft. <a href="#/hilfe/ollama">Mehr dazu</a></dd>
      <dt>PDF</dt><dd>Eine Datei, die aussieht wie eine gedruckte Seite.</dd>
      <dt>Push-Nachricht</dt><dd>Eine Mitteilung, die auf dem Handy aufploppt.</dd>
      <dt>Rub</dt><dd>Eine trockene Gewürzmischung, mit der man Fleisch einreibt.</dd>
      <dt>Schlagwort (Tag)</dt><dd>Ein Stichwort am Rezept, zum Beispiel „schnell“. Damit findest du es leichter wieder.</dd>
      <dt>Server</dt><dd>Ein Rechner, der für andere Geräte arbeitet. In den Einstellungen ist damit meist der Rechner gemeint, auf dem die KI läuft.</dd>
      <dt>Texterkennung</dt><dd>Liest gedruckte Buchstaben von einem Foto ab. Sie versteht den Inhalt nicht so gut wie eine KI, kostet aber nichts.</dd>
      <dt>ZIP-Datei</dt><dd>Ein Paket, in dem mehrere Dateien stecken.</dd>
    </dl>`],

  ["probleme", "Wenn etwas nicht klappt", `
    <h3>Die KI-Lampe ist rot</h3>
    <ul>
      <li><b>„Keine KI verbunden“ ohne weiteren Text:</b> Es ist noch kein Dienst eingetragen. Das ist kein Fehler. <a href="#/hilfe/ki">Brauche ich eine KI?</a></li>
      <li><b>Der Schlüssel wird abgelehnt:</b> Kopiere den API-Key noch einmal vollständig, ohne Leerzeichen davor oder dahinter. Vielleicht ist er auch abgelaufen. Dann brauchst du einen neuen.</li>
      <li><b>Der Dienst ist nicht erreichbar:</b> Prüfe, ob dein Internet geht. Bei Ollama muss der Rechner an sein und Ollama laufen.</li>
    </ul>
    <h3>Die Lampe ist grün, aber das Auslesen scheitert</h3>
    <p>Meist ist das Guthaben beim Anbieter leer. Die Lampe kann das nicht sehen. Melde dich beim Anbieter an und schau unter „Billing“ (Abrechnung) nach. Hast du gerade erst aufgeladen, warte ein paar Minuten.</p>
    <h3>Ein Link lässt sich nicht importieren</h3>
    <p>Manche Seiten geben ihr Rezept nicht lesbar heraus. Mach dann einen Screenshot (ein Foto vom Bildschirm) und importiere ihn als Foto.</p>
    <h3>Die Mengen stimmen nicht</h3>
    <p>Prüfe, ob die Personenzahl des Grundrezepts richtig ist. Beim Bearbeiten gibt es dafür „Grundportionen korrigieren“. Dabei bleiben die eingetragenen Mengen gleich.</p>
    <h3>Ich finde ein Rezept nicht mehr</h3>
    <ol>
      <li>Schau auf der Startseite, ob noch ein Filter aktiv ist.</li>
      <li>Suche nach einem Wort aus dem Titel. Die Suche geht durch alle Kochbücher.</li>
      <li>Sieh im <a href="#/papierkorb">Papierkorb</a> nach.</li>
    </ol>
    <h3>Ein Rezept hat eine rote oder gelbe Ampel</h3>
    <p>Dann passt eine Zutat nicht zu deinem <a href="#/hilfe/profil">Profil</a>. Welche, steht im Rezept.</p>
    <h3>Eine KI auf dem eigenen Rechner macht Ärger</h3>
    <p>Dafür gibt es unter <a href="#/hilfe/ollama">Lokale KI (Ollama)</a> ganz unten eigene Tipps.</p>`],

  // ----- Rezepte sammeln und finden -----
  ["import", "Rezepte importieren", `
    <p>Importieren heißt: Die App übernimmt ein fertiges Rezept, und du musst es nicht abtippen. Klicke dazu auf der Startseite auf <b>„Importieren“</b>.</p>
    <h3>Die Lampe oben: Ist eine KI verbunden?</h3>
    <ul>
      <li><b>Grün:</b> Eine KI ist verbunden. Du kannst alles nutzen.</li>
      <li><b>Rot:</b> Es ist keine KI verbunden, oder sie antwortet nicht. Dann steht der Grund daneben.</li>
    </ul>
    ${bild("import.png", "Import-Seite: Oben zeigt die Lampe, ob eine KI verbunden ist")}
    <p>Was eine KI ist und ob du sie brauchst, steht unter <a href="#/hilfe/ki">KI einfach erklärt</a>.</p>
    <h3>Was geht mit und was ohne KI?</h3>
    <table class="hilfe-tabelle">
      <tr><th>Woher kommt das Rezept?</th><th>Ohne KI</th><th>Mit KI</th></tr>
      <tr><td>Internetseite (Link)</td><td>ja</td><td>ja</td></tr>
      <tr><td>Rezept-Datei oder andere App</td><td>ja</td><td>ja</td></tr>
      <tr><td>Foto oder PDF, gedruckt</td><td>meistens, du musst öfter nachbessern</td><td>ja</td></tr>
      <tr><td>Handschrift</td><td>nein</td><td>ja, bitte gut prüfen</td></tr>
      <tr><td>YouTube-Video</td><td>nur, wenn das Rezept unter dem Video steht</td><td>ja, auch Gesprochenes</td></tr>
    </table>
    <h3>Von einer Internetseite</h3>
    <ol>
      <li>Öffne das Rezept im Browser. Klicke oben in die Adresszeile und kopiere die Adresse (den „Link“).</li>
      <li>Füge sie in der App rechts in das Feld <b>„Link zum Rezept“</b> ein.</li>
      <li>Klicke auf <b>„Rezept laden“</b>.</li>
    </ol>
    <h3>Von einem YouTube-Video</h3>
    <p>Das geht genauso, mit dem Link zum Video. <b>Mit KI</b> liest die App auch das Gesprochene. Mengen, die nur gesagt wurden, sind zum Prüfen markiert. <b>Ohne KI</b> findet sie nur ein Rezept, das als Text unter dem Video steht. Das Vorschaubild des Videos kannst du per Haken übernehmen. Beim Teilen als Rezept-Datei bleibt es draußen.</p>
    <h3>Von einem Foto oder PDF</h3>
    <ol>
      <li>Klicke links auf <b>„Fotos oder PDF wählen“</b>. Am Handy kannst du auch gleich fotografieren. Mehrere Fotos für ein Rezept sind möglich, zum Beispiel Vorder- und Rückseite.</li>
      <li>Klicke auf <b>„Mit KI auslesen“</b> oder auf <b>„Ohne KI lesen (Texterkennung)“</b>.</li>
      <li>Warte, bis die Vorschau erscheint. Eine Uhr zeigt, dass die App noch arbeitet.</li>
    </ol>
    <p>Tipp: Fotografiere gerade von oben, bei gutem Licht und ohne Schatten.</p>
    <p>Ist es eine Gewürzmischung, setze vorher den Haken „Das ist eine Gewürzmischung“.</p>
    <h3>Aus einer Datei</h3>
    <p>Hat dir jemand ein Rezept als <code>.granny</code>-Datei geschickt, klicke rechts auf „Datei wählen“. Hier liest du auch Rezepte <a href="#/hilfe/fremd">aus anderen Koch-Apps</a> ein.</p>
    <h3>Danach: kurz prüfen</h3>
    <p>Es wird <b>nie sofort gespeichert</b>. Du siehst immer erst eine Vorschau. Unsichere Stellen sind markiert, und du bestätigst, für wie viele Personen das Rezept ist. Erst mit „Speichern“ landet es in deinem Kochbuch.</p>`],

  ["kochbuecher", "Kochbücher", `
    <p>Ein Kochbuch ist wie ein Ordner für Rezepte, zum Beispiel „Omas Rezepte“, „Suppen“ oder „Weihnachten“. Ein Rezept darf auch in mehreren Kochbüchern liegen.</p>
    <h3>Kochbücher oder alle Rezepte zeigen</h3>
    <p>Auf der Startseite gibt es den Haken <b>„Kochbücher anzeigen“</b>:</p>
    <ul>
      <li><b>Haken gesetzt:</b> Du siehst deine Kochbücher. Klicke eins an, dann siehst du die Rezepte darin.</li>
      <li><b>Haken weg:</b> Du siehst alle Rezepte auf einmal.</li>
    </ul>
    <p>Die Suche auf der Startseite findet immer alle Rezepte, egal in welchem Kochbuch sie liegen.</p>
    <h3>Ein Kochbuch anlegen, umbenennen oder löschen</h3>
    <ol>
      <li>Klicke auf der Startseite auf <b>„Kochbücher bearbeiten“</b>.</li>
      <li><b>Anlegen:</b> Schreibe unten einen Namen in das leere Feld und klicke auf „Anlegen“.</li>
      <li><b>Umbenennen:</b> Ändere den Namen im Feld und klicke daneben. Er ist dann gespeichert.</li>
      <li><b>Löschen:</b> Klicke auf „Löschen“ und bestätige. Die Rezepte daraus bleiben erhalten.</li>
    </ol>
    ${bild("kochbuecher.png", "Kochbücher anlegen, umbenennen und löschen")}
    <h3>Rezepte einsortieren</h3>
    <p>Öffne ein Rezept und klicke auf den Stift (Bearbeiten). Unter <b>„Einordnen“</b> hakst du die passenden Kochbücher an. Dann unten auf „Speichern“ klicken.</p>
    <h3>Das Standard-Kochbuch</h3>
    <p>Ein Kochbuch ist immer da und lässt sich nicht löschen. Es heißt am Anfang „Meine Rezepte“. Darin landet jedes Rezept, das in keinem anderen Kochbuch liegt, auch wenn du ein Kochbuch löschst. So geht nichts verloren.</p>`],

  ["suche", "Rezepte suchen und filtern", `
    <h3>Suchen</h3>
    <p>Tippe auf der Startseite in das Suchfeld, was du suchst, zum Beispiel „Kartoffeln“ oder „Suppe“. Die App sucht im Titel, in der Beschreibung, in den Zutaten und in den Schlagwörtern. Mehrere Wörter grenzen die Suche ein: „Nudeln Tomaten“ findet nur Rezepte, in denen beides vorkommt.</p>
    <h3>Filtern</h3>
    <p>Klicke auf den Knopf <b>„Filter“</b> neben dem Suchfeld. Tippe an, was du sehen willst. Du kannst mehreres auswählen, dann muss alles zutreffen.</p>
    ${bild("filter.png", "Alle Filter stehen an einer Stelle")}
    <ul>
      <li><b>Viel Eiweiß (High Protein):</b> Rezepte mit mindestens 20 g Eiweiß pro Portion, das mindestens ein Viertel der Kalorien ausmacht.</li>
      <li><b>Wenig Kohlenhydrate (Low Carb):</b> Rezepte mit höchstens 20 g Kohlenhydraten pro Portion. Kohlenhydrate stecken vor allem in Brot, Nudeln, Reis, Kartoffeln und Zucker.</li>
      <li><b>Unter 500 kcal:</b> eine Portion hat weniger als 500 Kilokalorien.</li>
      <li><b>Passt zu meinem Profil:</b> Rezepte ohne Warnung für dich. Erscheint nur, wenn du ein <a href="#/hilfe/profil">Profil</a> ausgefüllt hast.</li>
      <li><b>Rubs &amp; Gewürzmischungen:</b> nur Mischungen, keine Gerichte.</li>
      <li><b>Zutaten prüfen:</b> Rezepte, bei denen die App sich bei einer Zutat nicht sicher war.</li>
      <li><b>Schlagwörter:</b> eigene Stichwörter wie „schnell“ oder „Grillen“. Du vergibst sie beim Bearbeiten eines Rezepts unter „Tags“.</li>
    </ul>
    <p>Angezeigt werden nur Filter, zu denen es auch Rezepte gibt. Aktive Filter stehen danach unter dem Suchfeld. Tippst du einen an, verschwindet er wieder.</p>`],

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

  ["papierkorb", "Papierkorb", `
    <p>Ein gelöschtes Rezept ist nicht sofort weg: Es liegt <b>30 Tage</b> im Papierkorb. Du findest ihn auf der Startseite oben beim Papierkorb-Symbol. Liegt etwas darin, steht die Anzahl dahinter.</p>
    <ul>
      <li><b>Zurückholen:</b> Das Rezept ist wieder da wie vorher, mit Fotos, Kochzeiten, Kochbüchern und seinen Einträgen im Wochenplan.</li>
      <li><b>Endgültig löschen:</b> Das Rezept wird sofort gelöscht, mit Fotos und Kochzeiten. Das lässt sich nicht rückgängig machen. Nach 30 Tagen macht die App das von selbst.</li>
      <li>Solange ein Rezept im Papierkorb liegt, taucht es nirgends sonst auf. Im Wochenplan steht dann „(gelöschtes Rezept)“.</li>
      <li>In der <b>Sicherung</b> sind Rezepte aus dem Papierkorb nicht enthalten.</li>
    </ul>`],

  // ----- KI (künstliche Intelligenz) -----
  ["ki", "KI einfach erklärt", `
    <h3>Was ist eine KI?</h3>
    <p>KI steht für „künstliche Intelligenz“. Das ist ein Computerprogramm, das Bilder und Texte ziemlich gut versteht. In dieser App liest die KI zum Beispiel Omas handgeschriebenen Zettel und macht daraus ein ordentliches Rezept.</p>
    <h3>Brauche ich das?</h3>
    <p><b>Nein.</b> Rezepte eintippen, von Internetseiten übernehmen, planen, einkaufen und kochen geht alles ohne KI. Mit KI kommt dazu:</p>
    <ul>
      <li>Handschrift und schwierige Fotos auslesen</li>
      <li>Rezepte aus YouTube-Videos samt Gesprochenem</li>
      <li>neue Rezeptideen, Ersatz für Zutaten und geschätzte Nährwerte</li>
    </ul>
    <h3>Woher bekomme ich eine KI?</h3>
    <p>Die App bringt selbst keine KI mit. Du hast zwei Möglichkeiten:</p>
    <ol>
      <li><b>Ein Dienst im Internet:</b> Claude, OpenAI oder Google Gemini. Schnell und genau, und dein Gerät muss nicht stark sein. Du brauchst dort ein eigenes Konto und einen <a href="#/hilfe/api-key">API-Key</a>. Das ist meist kostenpflichtig, siehe <a href="#/hilfe/kosten">Was kostet die KI?</a></li>
      <li><b>Eine KI auf dem eigenen Rechner:</b> Sie heißt Ollama und ist kostenlos. Deine Fotos bleiben zu Hause. Dafür brauchst du einen kräftigen Rechner, und das Auslesen dauert länger. <a href="#/hilfe/ollama">Zur Anleitung</a></li>
    </ol>
    <h3>Was passiert mit meinen Fotos?</h3>
    <p>Bei einem Dienst im Internet schickt die App das Foto oder den Text an den Anbieter, den du eingetragen hast, und zwar erst, wenn du eine KI-Funktion benutzt. Fragst du nach Ersatz oder Ideen, können auch Angaben aus deinem Profil dabei sein, zum Beispiel Allergien. Für die Lampe auf der Import-Seite schickt sie nur deinen Schlüssel. Was der Anbieter damit macht, steht in seinen Bedingungen. Bei Ollama bleibt alles in deinem Heimnetz.</p>
    <h3>Macht die KI Fehler?</h3>
    <p>Ja, das kommt vor. Deshalb siehst du immer erst eine Vorschau. Prüfe vor allem die Mengen.</p>`],

  ["api-key", "API-Key: der Schlüssel zur KI", `
    <h3>Was ist ein API-Key?</h3>
    <p>Ein API-Key ist wie ein persönlicher Schlüssel. Damit darf die App in deinem Namen einen KI-Dienst benutzen, zum Beispiel um ein Rezept von einem Foto abzulesen. Du bekommst ihn beim Anbieter und fügst ihn einmal in der App ein. Gib ihn nicht weiter, denn wer ihn hat, kann den Dienst auf deine Kosten nutzen.</p>
    <p>Er sieht aus wie eine lange Reihe aus Buchstaben und Zahlen, zum Beispiel <code>sk-abc123…</code>. Merken musst du ihn dir nicht. Du kopierst ihn einfach.</p>
    <p>Ohne KI brauchst du keinen API-Key, und für Ollama auch nicht.</p>
    <h3>So kopierst du ihn in die App</h3>
    <ol>
      <li>Markiere den Schlüssel beim Anbieter und kopiere ihn. Am PC geht das mit den Tasten <b>Strg</b> und <b>C</b>. Meist gibt es auch einen Knopf „Copy“ (Kopieren).</li>
      <li>Öffne in der App die <a href="#/einstellungen">Einstellungen</a> und gehe zu „KI-Import“.</li>
      <li>Wähle bei „Dienst“ den Anbieter aus.</li>
      <li>Klicke in das Feld „API-Key“ und füge den Schlüssel ein. Am PC mit <b>Strg</b> und <b>V</b>, am Handy lange auf das Feld tippen und „Einsetzen“ wählen.</li>
      <li>Klicke ganz unten auf „Speichern“ und danach auf „KI-Verbindung testen“.</li>
    </ol>
    ${bild("api-key.png", "In den Einstellungen steht die Anleitung direkt unter dem Feld")}
    <h3>Wo bekomme ich ihn?</h3>
    <p>Klicke deinen Anbieter an. Dann klappt die Anleitung auf.</p>
    ${["claude", "openai", "gemini"].map((d) => `<details class="anleitung"><summary>${ANLEITUNGEN[d].name}</summary>${anleitungHtml(d)}</details>`).join("")}
    <h3>Schlüssel verloren oder weitergegeben?</h3>
    <p>Melde dich beim Anbieter an und lösche dort den alten Schlüssel. Er funktioniert dann nicht mehr. Lege einen neuen an und trage ihn in der App ein.</p>`],

  ["kosten", "Was kostet die KI?", `
    <p>Granny's Kitchen Box selbst berechnet dir für die KI nichts. Die Dienste im Internet kosten aber meist Geld, und das zahlst du direkt beim Anbieter.</p>
    <h3>So funktioniert die Abrechnung</h3>
    <ul>
      <li>Du lädst beim Anbieter ein Guthaben auf, meist ab 5 US-Dollar. Das ist ähnlich wie bei einer Prepaid-Karte fürs Handy.</li>
      <li>Jedes Mal, wenn die KI arbeitet, geht ein kleiner Betrag ab. Als grobe Schätzung sind es oft ein paar Cent pro Rezept. Bei vielen Fotos oder langen Videos kann es mehr sein. Die genauen Preise stehen beim Anbieter.</li>
      <li>Ist das Guthaben leer, meldet die App einen Fehler. Alles ohne KI geht weiter.</li>
    </ul>
    <h3>So behältst du die Kosten im Griff</h3>
    <ul>
      <li>Schalte beim Anbieter das <b>automatische Aufladen</b> aus (auf Englisch „auto reload“ oder „auto recharge“). Dann wird nie mehr abgebucht, als du selbst aufgeladen hast.</li>
      <li>Lade erst einmal nur den kleinsten Betrag auf. Unbenutztes Guthaben verfällt bei Claude und OpenAI nach einem Jahr.</li>
      <li>Für gedruckten Text reicht oft „Ohne KI lesen (Texterkennung)“. Das kostet nichts.</li>
    </ul>
    <h3>Ich habe doch schon ein Abo?</h3>
    <p>Ein Abo für ChatGPT oder Claude gilt normalerweise nur für den Chat des Anbieters. Apps wie diese werden getrennt abgerechnet.</p>
    <h3>Geht es auch kostenlos?</h3>
    <p>Ja, mit <a href="#/hilfe/ollama">Ollama auf dem eigenen Rechner</a>. Google Gemini hat außerdem eine kostenlose Stufe mit Einschränkungen. Was du dabei wissen solltest, steht unter <a href="#/hilfe/api-key">API-Key</a>.</p>
    <p>Die KI-Lampe auf der Import-Seite kostet nichts. Sie fragt nur, ob der Dienst erreichbar ist.</p>`],

  ["ollama", "Lokale KI (Ollama) einrichten", `
    <p>Ollama ist ein kostenloses Programm. Damit läuft die KI auf deinem eigenen Rechner: ohne Konto, ohne API-Key, und deine Fotos bleiben zu Hause. Nach der Installation sind es nur ein paar Klicks.</p>
    <h3>1. Ollama installieren</h3>
    <p><b>Windows:</b> Im Setup von Granny's Kitchen Box das Häkchen „Lokale KI“ setzen. Das geht auch nachträglich, einfach das Setup noch einmal ausführen. Danach läuft Ollama im Hintergrund. Öffnet sich dabei ein Ollama-Fenster, kannst du es schließen. Anmelden musst du dich dort nicht.</p>
    <p>Mit diesem Häkchen macht die App die Schritte 2 und 3 beim ersten Start von selbst. Dann geht es für dich bei Schritt 4 weiter, sobald „Lokale KI bereit“ in den Einstellungen steht.</p>
    <p><b>Home Assistant:</b> Ollama läuft auf einem anderen Rechner oder Server in deinem Heimnetz. Dort muss der Zugriff aus dem Netzwerk erlaubt sein.</p>
    <h3>2. Ollama als Dienst auswählen</h3>
    <p>In der App die <a href="#/einstellungen">Einstellungen</a> öffnen und bis „KI-Import“ gehen. Unter <b>Dienst</b> „Ollama (lokal)“ auswählen. Bei <b>Modell</b> wählst du die Größe. Ein Modell ist sozusagen das Gehirn der KI: Je größer, desto genauer, aber auch langsamer. Zur Wahl stehen klein (ab 8 GB Arbeitsspeicher), mittel (ab 12 GB) oder groß (ab 16 GB, am besten mit guter Grafikkarte). Ist ein Modell für deinen PC sehr groß, sagt dir die App das vor dem Laden. Du kannst es trotzdem laden. Für <b>YouTube-Videos</b> nimm mindestens das mittlere, das kleine schreibt dabei oft falsche Mengen. Die <b>Server-Adresse</b> brauchst du nur, wenn Ollama auf einem anderen Rechner läuft, zum Beispiel <code>http://192.168.178.20:11434</code>.</p>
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
      <li><b>Es dauert sehr lange:</b> Bei „Modell“ eine kleinere Größe wählen und laden: <code>qwen3-vl:4b-instruct</code> oder <code>qwen3-vl:2b-instruct</code>. Kleine Modelle sind ungenauer, vor allem bei 2b stimmen Mengen öfter nicht.</li>
      <li><b>Das Modell „denkt erst lange nach“:</b> Es fehlt der Zusatz <code>-instruct</code>. Nimm eines der Modelle mit diesem Zusatz.</li>
      <li><b>Mengen sind falsch oder die KI verrennt sich:</b> Wenn du <code>qwen3-vl:2b-instruct</code> benutzt, nimm <code>qwen3-vl:4b-instruct</code>. Das ist genauer, braucht aber mehr Zeit und Arbeitsspeicher.</li>
      <li><b>Sehen, was die KI schreibt:</b> In den Einstellungen bei „Lokale KI (Ollama)“ den Haken <b>„KI-Ausgabe mitlesen (Fehlersuche)“</b> setzen und unten speichern. Beim nächsten Import mit Ollama erscheint der Text live unter den Schritten. „Kopieren“ nimmt alles mit, zum Beispiel für eine Fehlermeldung.</li>
      <li><b>Gedruckter Text:</b> Hier ist „Ohne KI lesen (Texterkennung)“ meist viel schneller.</li>
    </ul>`],

  // ----- Kochen, planen und einkaufen -----
  ["kochmodus", "Kochmodus und Timer", `
    <p>Im Kochmodus siehst du immer nur einen Schritt, in großer Schrift. Die Mengen sind schon auf deine Portionen umgerechnet.</p>
    <ol>
      <li>Öffne ein Rezept und klicke auf <b>„Mit dem Kochen beginnen“</b>.</li>
      <li>Mit <b>„Weiter“</b> und <b>„Zurück“</b> blätterst du. Am Tablet oder Handy kannst du auch wischen.</li>
      <li>Gehört zu einem Schritt eine Wartezeit, steht dort ein Timer. Der runde Knopf mit dem Dreieck startet ihn.</li>
      <li>Beim letzten Schritt klickst du auf <b>„Fertig“</b>. Dann kannst du die Kochzeit speichern, Sterne vergeben und dir etwas notieren.</li>
    </ol>
    <h3>Gut zu wissen</h3>
    <ul>
      <li>Es können mehrere Timer gleichzeitig laufen. Sie bleiben in einer Leiste sichtbar, auch wenn du weiterblätterst.</li>
      <li>Der Bildschirm bleibt beim Kochen an, wenn dein Gerät das unterstützt.</li>
      <li>Wirst du unterbrochen, nutze die Pause. Diese Zeit zählt nicht als Kochzeit.</li>
      <li><b>Mit Home Assistant</b> laufen Timer auch weiter, wenn das Tablet gesperrt ist. Zum Schluss gibt es je nach Einstellung einen Ton, eine Ansage, eine Nachricht aufs Handy oder ein blinkendes Licht.</li>
      <li><b>In der Windows-Version</b> muss die App geöffnet bleiben, damit der Timer läuft und klingelt.</li>
      <li>Die App misst, wie lange du wirklich brauchst. Nach ein paar Mal steht beim Rezept zum Beispiel „Bei dir: ø 1 h 35 min“.</li>
    </ul>`],

  ["einkauf", "Einkaufen", `
    <p>Klicke im Rezept auf „Einkaufen“. Dann öffnet sich ein Fenster:</p>
    <ol>
      <li>Wähle, für wie viele Personen du kochst. Mit „Erwachsene + Kinder“ rechnet die App kleinere Portionen für Kinder.</li>
      <li>Nimm den Haken bei allem weg, was du schon zu Hause hast. Salz, Öl und andere Vorräte sind schon abgewählt.</li>
      <li>Schicke die Liste an die Einkaufsliste von Home Assistant, drucke sie aus oder teile sie als Text, zum Beispiel per WhatsApp.</li>
    </ol>
    <p>Beim Einkaufen rundet die App auf, damit es sicher reicht. Die genaue Menge steht daneben.</p>
    <p>Die Liste ist <b>nach Abteilungen im Laden</b> sortiert (Obst &amp; Gemüse, Kühlregal, Gewürze …). Abschaltbar in den Einstellungen. Im Wochenplan werden gleiche Lebensmittel aus mehreren Rezepten zusammengezählt.</p>
    ${bild("einkauf.png", "Einkaufsfenster nach Abteilungen")}`],

  ["wochenplan", "Wochenplan", `
    <p>Hier planst du, was es wann gibt. Mit <b>„+ Gericht“</b> trägst du bei einem Tag etwas ein, mit Personenzahl und auf Wunsch eigener Uhrzeit. Neben jedem Tag stehen die <b>Kalorien pro Person</b> (eine Portion je Mahlzeit) und dein Tagesziel, falls du eins eingetragen hast.</p>
    <p>Bei jedem Gericht steht, <b>wann du anfangen musst</b>, damit das Essen pünktlich fertig ist. „Für diese Woche einkaufen“ packt alle Zutaten in eine Liste.</p>
    ${bild("wochenplan.png", "Wochenplan mit Kalorien und Kochstart")}`],

  ["kochstart", "Kochstart-Erinnerung", `
    <p>Steht ein Gericht im Wochenplan, rechnet die App von der Essenszeit rückwärts: mit deiner eigenen gemessenen Kochzeit, sonst mit den Timern im Rezept plus etwas Arbeitszeit.</p>
    <ol>
      <li><b>Erinnerung</b> („In 30 Minuten mit Köfte anfangen …“) – die Minuten stellst du selbst ein.</li>
      <li><b>Letzter Aufruf</b> („Jetzt anfangen, sonst wird es knapp“).</li>
    </ol>
    <p>Beide Stufen sind einzeln abschaltbar (Einstellungen → Kochstart-Erinnerung). Die Nachricht geht an die Handys, die bei „Push-Benachrichtigung“ angehakt sind. Nur mit Home Assistant.</p>`],

  ["heute", "Was koche ich heute?", `
    <p>Sag der App, was du da hast (oder fotografiere den Kühlschrank, wenn ein KI-Dienst eingerichtet ist) und wie viel Zeit du hast. Sie schlägt passende Rezepte aus deiner Sammlung vor – Rezepte mit roter Ampel nie.</p>
    <p>Mit KI gibt es zusätzlich eine kurze Begründung und auf Wunsch ein <b>neues Rezept</b>, das als Entwurf zum Prüfen geöffnet wird.</p>`],

  ["gewuerze", "Gewürzschrank & Rubs", `
    <ul>
      <li><b>Gewürzschrank:</b> Hake an, was du zu Hause hast. Das nutzen die Vorschläge und der Gewürzersatz.</li>
      <li><b>Rubs und Mischungen</b> sind eigene Rezepte (Art „Gewürzmischung“). In einem Gericht kannst du eine Zutat mit einer Mischung verknüpfen – dann zählen Nährwerte und Allergene der Mischung mit.</li>
      <li><b>Empfehlungen:</b> Welche Gewürze passen zu Rind, Geflügel, Fisch, Gemüse …</li>
      <li><b>Rub statt Einzelgewürze:</b> In der Rezeptansicht unter „Würzen“ schlägt die App eine vorhandene Mischung vor, die mehrere Gewürze des Rezepts ersetzt – mit umgerechneter Menge und den Gewürzen, die noch fehlen.</li>
    </ul>`],

  // ----- Gesundheit und Ernährung -----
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

  ["fitness", "Training & Fitness", `
    <ul>
      <li><b>Tagesziele</b> für Kalorien, Eiweiß, Kohlenhydrate und Fett im Profil eintragen.</li>
      <li>Filter <b>High Protein</b>, <b>Low Carb</b> und <b>unter 500 kcal</b> auf der Startseite unter „Filter“. Die App erkennt selbst, welche Rezepte passen.</li>
      <li><b>Portion passend zum Ziel</b> in der Nährwert-Tabelle.</li>
      <li><b>Meal-Prep:</b> einmal kochen, auf mehrere Tage im Wochenplan verteilen.</li>
      <li><b>Tagesbilanz</b> im Wochenplan und als Sensor <code>sensor.kochbuch_tagesbilanz</code> in Home Assistant.</li>
    </ul>`],

  // ----- Einstellungen und Technik -----
  ["einstellungen", "Einstellungen", `
    <p>Du findest die Einstellungen auf der Startseite hinter dem Zahnrad. <b>Wichtig: Klicke nach einer Änderung ganz unten auf „Speichern“.</b></p>
    <ul>
      <li><b>Anzeige:</b> helle oder dunkle Oberfläche und die Art, wie Mengen geschrieben werden.</li>
      <li><b>KI-Import:</b> der KI-Dienst und dein Schlüssel. Ein Ersatz-Dienst springt ein, wenn der erste nicht antwortet. Siehe <a href="#/hilfe/api-key">API-Key</a> und <a href="#/hilfe/ollama">Lokale KI</a>.</li>
      <li><b>Einkaufen:</b> was du immer zu Hause hast (Grundvorrat), Aufrunden und Sortierung nach Abteilung.</li>
      <li><b>Essenszeiten und Kochstart-Erinnerung:</b> wann du isst und ob dich die App rechtzeitig erinnert.</li>
      <li><b>Home Assistant und Timer:</b> Ansage, Nachricht aufs Handy und Licht, wenn ein Timer abläuft.</li>
      <li><b>Sicherung:</b> siehe <a href="#/hilfe/sicherung">Rezepte sichern</a>.</li>
    </ul>
    <p>Oben in den Einstellungen steht auch, welche Version der App du hast.</p>`],

  ["sicherung", "Rezepte sichern", `
    <p>Eine Sicherung ist eine Kopie deiner Rezepte in einer Datei. Geht dein Gerät kaputt, holst du damit alles zurück. Mach am besten ab und zu eine, vor allem nach vielen neuen Rezepten.</p>
    <h3>Sicherung machen</h3>
    <ol>
      <li>Öffne die <a href="#/einstellungen">Einstellungen</a> und gehe zu „Sicherung“.</li>
      <li>Klicke auf <b>„Sicherung herunterladen“</b>. Es entsteht eine ZIP-Datei. Das ist ein Paket, in dem mehrere Dateien stecken.</li>
      <li>Bewahre sie an einem anderen Ort auf, zum Beispiel auf einem USB-Stick.</li>
    </ol>
    <h3>Sicherung zurückholen</h3>
    <p>Klicke an derselben Stelle auf <b>„Sicherung einspielen“</b> und wähle die ZIP-Datei. Vorhandene Rezepte bleiben, fehlende kommen dazu. So kannst du auch mit deinen Rezepten auf ein anderes Gerät umziehen.</p>
    <p>Deine API-Keys sind aus Sicherheitsgründen nicht in der Datei. Trage sie danach neu ein. Rezepte aus dem Papierkorb sind auch nicht dabei.</p>`],

  ["homeassistant", "Home Assistant", `
    <p>Home Assistant ist eine Zentrale für das Zuhause, die zum Beispiel Lampen und Lautsprecher steuert. Läuft die App dort als Add-on, ist sie automatisch verbunden. Dann kann sie abgelaufene Timer ansagen, Nachrichten aufs Handy schicken, eine Lampe blinken lassen und Zutaten auf die Einkaufsliste setzen. Was davon passieren soll, stellst du in den <a href="#/einstellungen">Einstellungen</a> ein.</p>
    <p>In der Windows-Version gibt es diese Funktionen nicht.</p>
    <h3>Für Fortgeschrittene</h3>
    <ul>
      <li><code>sensor.kochbuch_tagesbilanz</code> – Kalorien heute laut Wochenplan, mit Ziel, Rest und nächstem Essen.</li>
      <li>Ereignis <code>kochbuch_kochstart</code> – für eigene Automationen (z. B. Küchenlicht an).</li>
      <li>Schnittstelle <code>/api/ha/heute</code>, <code>/api/ha/vorschlag</code> und <code>/api/ha/rezepte</code> – z. B. für den Sprachassistenten („Was gibt es heute?“). Beispiele stehen in der Add-on-Dokumentation.</li>
    </ul>`],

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
    <p>Beim ersten Start von 2.0 hat die App <b>vorher automatisch eine Sicherung</b> angelegt (Einstellungen → Sicherung → Automatische Sicherungen). Danach wurden alle Zutaten deiner Rezepte einem Lebensmittel zugeordnet. Wo das nicht eindeutig war, ist das Rezept mit <span class="z-marke pruefen">prüfen</span> markiert – auf der Startseite unter „Filter“ → „Zutaten prüfen“ findest du sie.</p>`],
];

// Gruppen im Inhaltsverzeichnis; jedes Thema steht in genau einer
const GRUPPEN = [
  ["Zum Einstieg", ["start", "neu-in-2-5", "begriffe", "probleme"]],
  ["Rezepte sammeln und finden", ["import", "kochbuecher", "suche", "fremd", "papierkorb"]],
  ["KI (künstliche Intelligenz)", ["ki", "api-key", "kosten", "ollama"]],
  ["Kochen, planen und einkaufen", ["kochmodus", "einkauf", "wochenplan", "kochstart", "heute", "gewuerze"]],
  ["Gesundheit und Ernährung", ["profil", "naehrwerte", "lebensmittel", "fitness"]],
  ["Einstellungen und Technik", ["einstellungen", "sicherung", "homeassistant", "neu-in-2"]],
];

const themenListe = (liste) => `<ul class="hilfe-liste">${liste.map((k) => `<li><a href="#/hilfe/${k}">${esc(THEMEN.find(([x]) => x === k)[1])}</a></li>`).join("")}</ul>`;

export function zeigeHilfe(thema = "") {
  const aktiv = THEMEN.find(([k]) => k === thema);
  const gruppe = GRUPPEN.find(([, liste]) => liste.includes(thema));
  app.onclick = null;
  app.innerHTML = `
    <a class="zurueck" href="${aktiv ? "#/hilfe" : "#/"}">‹ ${aktiv ? "Hilfe" : "Startseite"}</a>
    <div class="kopf"><h1>${aktiv ? esc(aktiv[1]) : "Hilfe"}</h1></div>
    ${aktiv ? `<article class="hilfe">${aktiv[2]}</article>
      <nav class="hilfe-weiter" aria-label="Weitere Themen"><h2>${esc(gruppe[0])}</h2>${themenListe(gruppe[1].filter((k) => k !== thema))}</nav>`
    : `${GRUPPEN.map(([g, liste]) => `<section class="hilfe-gruppe"><h2>${esc(g)}</h2>${themenListe(liste)}</section>`).join("")}
       <p class="feldhinweis">Granny's Kitchen Box – dein Kochbuch mit Kochmodus. Deine Rezepte bleiben auf deinem Server bzw. Rechner.</p>`}`;
  window.scrollTo(0, 0);
}
