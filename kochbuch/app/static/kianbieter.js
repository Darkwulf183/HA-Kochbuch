// Anleitungen: So kommt man bei jedem KI-Anbieter an den API-Key (2.5).
// Eine Quelle für Einstellungen und Hilfe. Links und Schritte werden einmal im
// Monat geprüft (CLAUDE.md 4.20); danach GEPRUEFT anpassen.
import { esc } from "./mengen.js";

export const GEPRUEFT = "30.12.2026";

const link = (url, text) => `<a href="${url}" target="_blank" rel="noopener">${text}</a>`;

export const ANLEITUNGEN = {
  claude: {
    name: "Claude (Anthropic)",
    kosten: "Kostenpflichtig, bezahlt wird im Voraus. Du lädst ein Guthaben auf, mindestens 5 US-Dollar (Steuern können dazukommen). Ein kostenloses Probeguthaben gibt es nicht. Das Guthaben verfällt nach einem Jahr.",
    schritte: [
      `Öffne ${link("https://platform.claude.com/", "platform.claude.com")} und melde dich an. Wenn du noch kein Konto hast, legst du dort eins an.`,
      `Öffne die Seite ${link("https://platform.claude.com/spending/billing", "Billing")} (Abrechnung) und lade mit <b>„Buy credits“</b> ein Guthaben auf.`,
      `Öffne die Seite ${link("https://platform.claude.com/keys/api-keys", "API keys")} und klicke auf <b>„Create key“</b>. Fragt die Seite zuerst, womit du dich verbinden willst, wähle <b>„Somewhere else“</b>.`,
      "Gib dem Schlüssel einen Namen, zum Beispiel „Kochbuch“. Bei <b>„Linked account“</b> wählst du deinen eigenen Namen, bei <b>„Expires“</b>, wie lange der Schlüssel gelten soll. Danach brauchst du einen neuen.",
      "Kopiere den Schlüssel sofort. Er beginnt mit <code>sk-ant-</code> und wird nur dieses eine Mal ganz angezeigt.",
    ],
    hinweis: "Ein Claude-Abo für den Chat ist etwas anderes als der Zugang für Apps. Einige Abos enthalten ein monatliches Guthaben für Apps, das du in der Console erst einlösen musst.",
  },
  openai: {
    name: "OpenAI (ChatGPT)",
    kosten: "Kostenpflichtig, bezahlt wird im Voraus. Du lädst ein Guthaben auf, mindestens 5 US-Dollar (Steuern können dazukommen). Das Guthaben verfällt nach einem Jahr.",
    schritte: [
      `Öffne ${link("https://platform.openai.com/", "platform.openai.com")} und melde dich an. Dein ChatGPT-Konto geht auch hier.`,
      `Öffne die Seite ${link("https://platform.openai.com/settings/organization/billing/overview", "Billing")} (Abrechnung), trage eine Zahlungsart ein und lade ein Guthaben auf.`,
      `Öffne die Seite ${link("https://platform.openai.com/api-keys", "API keys")} und klicke auf <b>„Create new secret key“</b>.`,
      "Gib dem Schlüssel einen Namen, zum Beispiel „Kochbuch“, und bestätige.",
      "Kopiere den Schlüssel sofort. Er beginnt mit <code>sk-</code> und lässt sich später nicht noch einmal anzeigen.",
    ],
    hinweis: "Ein ChatGPT-Abo wie Plus wird getrennt abgerechnet und ersetzt das Guthaben normalerweise nicht.",
  },
  gemini: {
    name: "Google Gemini",
    kosten: "Es gibt eine kostenlose Stufe mit begrenzter Anzahl Anfragen und eine bezahlte. Für die bezahlte Stufe zahlen neue Konten meist im Voraus, mindestens 5 US-Dollar.",
    schritte: [
      `Öffne ${link("https://aistudio.google.com/api-keys", "aistudio.google.com")} und melde dich mit deinem Google-Konto an. Beim ersten Mal stimmst du den Nutzungsbedingungen zu.`,
      "Oft hat Google schon einen Schlüssel für dich angelegt, dann steht er in der Liste. Sonst klicke auf <b>„Create API key“</b>.",
      "Kopiere den Schlüssel.",
      "Für die bezahlte Stufe klickst du auf derselben Seite auf <b>„Set up billing“</b> und trägst eine Zahlungsart ein.",
    ],
    hinweis: "In der kostenlosen Stufe darf Google deine Fotos und Texte zur Verbesserung seiner Dienste nutzen, auch Mitarbeiter dürfen sie ansehen. Für Apps, die Nutzern in der EU, der Schweiz und Großbritannien angeboten werden, verlangt Google die bezahlte Stufe. Wir empfehlen deshalb, die Abrechnung einzurichten.",
  },
  ollama: {
    name: "Ollama (auf deinem eigenen Rechner)",
    kosten: "Kostenlos. Du brauchst kein Konto und keinen API-Key, nur einen Rechner mit genug Arbeitsspeicher.",
    ohneKey: true,
    schritte: [
      "Das Feld „API-Key“ bleibt leer.",
      'Wie du Ollama einrichtest, steht mit Bildern unter <a href="#/hilfe/ollama">Lokale KI (Ollama)</a>.',
    ],
    hinweis: "Deine Fotos bleiben dabei in deinem Heimnetz.",
  },
  openai_kompatibel: {
    name: "OpenAI-kompatibler Server",
    kosten: "Das hängt davon ab, wer den Server betreibt.",
    ohneKey: true,
    schritte: [
      "Diese Auswahl ist für Fortgeschrittene, die einen eigenen KI-Server haben oder einen anderen Anbieter mit passender Schnittstelle nutzen.",
      "Trage die <b>Server-Adresse</b> und den Namen des <b>Modells</b> ein. Einen API-Key brauchst du nur, wenn der Server einen verlangt.",
    ],
    hinweis: "Wenn du nicht weißt, was das ist, nimm lieber einen der anderen Dienste.",
  },
};

/** Anleitung zu einem Dienst. inEinstellungen: der letzte Schritt spricht vom Feld „weiter oben“. */
export function anleitungHtml(dienst, inEinstellungen = false) {
  const a = ANLEITUNGEN[dienst];
  if (!a) return "";
  const einfuegen = inEinstellungen
    ? 'Füge ihn oben in das Feld <b>„API-Key“</b> ein und klicke ganz unten auf <b>„Speichern“</b>. Mit <b>„KI-Verbindung testen“</b> siehst du, ob alles klappt.'
    : 'Öffne hier in der App die <a href="#/einstellungen">Einstellungen</a>. Wähle bei „KI-Import“ den Dienst aus, füge den Schlüssel in das Feld <b>„API-Key“</b> ein und klicke ganz unten auf <b>„Speichern“</b>. Mit <b>„KI-Verbindung testen“</b> siehst du, ob alles klappt.';
  return `
    <p><b>Kosten:</b> ${a.kosten}</p>
    <ol>${[...a.schritte, ...(a.ohneKey ? [] : [einfuegen])].map((s) => `<li>${s}</li>`).join("")}</ol>
    <p>${a.hinweis}</p>
    ${a.ohneKey ? "" : `<p class="feldhinweis">Zuletzt geprüft am ${esc(GEPRUEFT)}. Die Seiten der Anbieter sind auf Englisch und können sich ändern.</p>`}`;
}
