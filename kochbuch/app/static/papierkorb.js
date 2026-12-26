// Papierkorb (2.4.7): gelöschte Rezepte 30 Tage lang zurückholen oder sofort endgültig löschen.
import { api, hinweis, esc, hilfeKnopf } from "./hilfen.js";

const app = document.getElementById("app");

const restText = (tage) => tage <= 1 ? "wird spätestens morgen endgültig gelöscht" : `wird in ${tage} Tagen endgültig gelöscht`;
const datum = (iso) => new Date(iso).toLocaleDateString("de-DE");

export async function zeigePapierkorb() {
  app.innerHTML = '<p class="laedt">Lade Papierkorb …</p>';
  const liste = await api("papierkorb");
  app.innerHTML = `
    <a class="zurueck" href="#/">‹ Alle Rezepte</a>
    <div class="kopf"><h1>Papierkorb</h1><div class="aktionen">${hilfeKnopf("papierkorb")}${liste.length ? '<button class="gefahr" data-a="leeren">Papierkorb leeren</button>' : ""}</div></div>
    <p class="feldhinweis">Gelöschte Rezepte bleiben hier 30 Tage. Beim Zurückholen sind auch Fotos, Kochzeiten und Wochenplan-Einträge wieder da.</p>
    ${liste.length ? `<ul class="papierkorb">${liste.map((r) => `
      <li data-id="${r.id}">
        ${r.bild ? `<img src="${esc(r.bild)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : '<div class="kachel-leer"></div>'}
        <div class="angaben"><b>${esc(r.titel)}</b>
          <p class="feldhinweis">gelöscht am ${datum(r.geloescht)}, ${restText(r.resttage)}</p></div>
        <div class="knopfzeile"><button class="klein" data-a="zurueck">Zurückholen</button><button class="klein gefahr" data-a="weg">Endgültig löschen</button></div>
      </li>`).join("")}</ul>` : '<p class="leer">Der Papierkorb ist leer.</p>'}`;

  app.onclick = async (ev) => {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    const id = b.closest("li")?.dataset.id;
    const a = b.dataset.a;
    // Endgültiges Löschen erst beim zweiten Tippen
    if (a !== "zurueck" && b.dataset.sicher !== "1") {
      b.dataset.sicher = "1";
      b.textContent = a === "leeren" ? `Wirklich alle ${liste.length} löschen?` : "Wirklich löschen?";
      return;
    }
    b.disabled = true;
    try {
      if (a === "zurueck") { await api(`papierkorb/${id}/wiederherstellen`, { method: "POST" }); hinweis("Rezept ist wieder da"); }
      if (a === "weg") { await api(`papierkorb/${id}`, { method: "DELETE" }); hinweis("Endgültig gelöscht"); }
      if (a === "leeren") { await api("papierkorb", { method: "DELETE" }); hinweis("Papierkorb geleert"); }
    } catch (err) { hinweis(err.message); }
    // Nur neu zeichnen, wenn man noch hier ist
    if (location.hash === "#/papierkorb") await zeigePapierkorb().catch((err) => hinweis(err.message));
  };
}
