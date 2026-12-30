// Release 2.0: Vorschau beim Import aus anderen Apps (Mealie, Paprika, Tandoor, Nextcloud Cookbook, Copy Me That, Plan to Eat).
// Grundportionen müssen hier bestätigt werden (CLAUDE.md 4.0): Rezepte ohne Angabe sind rot markiert.
import { esc } from "./mengen.js";
import { api, hinweis } from "./hilfen.js";

const app = document.getElementById("app");

export async function zeigeFremdVorschau(kochbuecher) {
  const daten = JSON.parse(sessionStorage.getItem("fremdimport") || "null");
  if (!daten) { location.hash = "#/import"; return; }
  const liste = daten.entwuerfe.map((e) => ({ ...e, _an: true }));
  let kochbuch = "";

  function zeichnen(meldung = "") {
    const gewaehlt = liste.filter((e) => e._an);
    const fehlen = gewaehlt.filter((e) => !(e.grund_portionen >= 1)).length;
    const pruefen = gewaehlt.reduce((s, e) => s + e.zutaten.filter((z) => z.pruefen).length, 0);
    app.innerHTML = `
      <a class="zurueck" href="#/import">‹ Importieren</a>
      <div class="kopf"><h1>Import prüfen</h1></div>
      <p>${liste.length} ${liste.length === 1 ? "Rezept" : "Rezepte"} aus <b>${esc(daten.quelle)}</b> gefunden. Bitte bei jedem Rezept bestätigen, <b>für wie viele Personen</b> die Mengen gedacht sind.</p>
      <div class="knopfzeile"><button class="klein" data-a="alle">Alle auswählen</button><button class="klein" data-a="keine">Keine</button></div>
      <div class="fremd-liste">
        ${liste.map((e, i) => `
          <div class="fremd-zeile ${e._an ? "" : "aus"}">
            <label class="check"><input type="checkbox" data-i="${i}" data-f="an" ${e._an ? "checked" : ""}></label>
            ${e.bild ? `<img src="${esc(e.bild)}" alt="" loading="lazy">` : '<div class="kachel-leer klein"></div>'}
            <div class="fremd-info">
              <b>${esc(e.titel)}</b>
              <span class="feldhinweis">${e.zutaten.length} Zutaten · ${e.schritte.length} Schritte${e.portionen_quelle ? ` · Quelle: „${esc(e.portionen_quelle)}“` : ""}${e.zutaten.some((z) => z.pruefen) ? ` · ${e.zutaten.filter((z) => z.pruefen).length} Zutaten zu prüfen` : ""}</span>
            </div>
            <label class="fremd-portionen">für <input type="number" min="1" step="1" inputmode="numeric" data-i="${i}" data-f="p" value="${e.grund_portionen ?? ""}" class="${e.grund_portionen >= 1 ? "" : "pflicht-fehlt"}" aria-label="Grundportionen">
              <select data-i="${i}" data-f="einheit">${["Personen", "Portionen", "Stück", "Blech", "Glas", "Laib"].map((x) => `<option ${x === e.portionen_einheit ? "selected" : ""}>${x}</option>`).join("")}</select></label>
            <button class="klein" data-a="einzeln" data-i="${i}" title="Einzeln im Editor prüfen">Öffnen</button>
          </div>`).join("")}
      </div>
      <div class="block">
        <label>In welches Kochbuch? <select id="kb"><option value="">${esc(kochbuecher.find((k) => k.standard)?.name || "Meine Rezepte")}</option>${kochbuecher.filter((k) => !k.standard).map((k) => `<option value="${k.id}" ${String(k.id) === kochbuch ? "selected" : ""}>${esc(k.name)}</option>`).join("")}</select></label>
        ${pruefen ? `<p class="feldhinweis">${pruefen} Zutaten konnte die App keinem Lebensmittel sicher zuordnen – sie werden übernommen und im Editor gelb markiert.</p>` : ""}
        ${fehlen ? `<p class="warnungen">Bei ${fehlen} ${fehlen === 1 ? "Rezept fehlt" : "Rezepten fehlt"} die Personenzahl (rot). Bitte eintragen oder abwählen.</p>` : ""}
        ${meldung ? `<p class="warnungen">${meldung}</p>` : ""}
        <label class="check"><input type="checkbox" id="bestaetigt"> Ja, die Mengen gelten jeweils für die angegebene Personenzahl.</label>
        <button class="haupt breit" data-a="speichern" ${gewaehlt.length && !fehlen ? "" : "disabled"}>${gewaehlt.length} ${gewaehlt.length === 1 ? "Rezept" : "Rezepte"} übernehmen</button>
      </div>`;
  }

  app.oninput = (ev) => {
    const i = ev.target.dataset.i;
    if (i === undefined) return;
    if (ev.target.dataset.f === "p") {
      const n = parseInt(ev.target.value, 10);
      liste[+i].grund_portionen = n >= 1 ? n : null;
      ev.target.classList.toggle("pflicht-fehlt", !(n >= 1));
    }
  };
  app.onchange = (ev) => {
    const i = ev.target.dataset.i;
    if (ev.target.id === "kb") { kochbuch = ev.target.value; return; }
    if (i === undefined) return;
    if (ev.target.dataset.f === "an") { liste[+i]._an = ev.target.checked; zeichnen(); }
    if (ev.target.dataset.f === "einheit") liste[+i].portionen_einheit = ev.target.value;
    if (ev.target.dataset.f === "p") zeichnen();
  };
  app.onclick = async (ev) => {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    if (b.dataset.a === "alle" || b.dataset.a === "keine") { liste.forEach((e) => { e._an = b.dataset.a === "alle"; }); return zeichnen(); }
    if (b.dataset.a === "einzeln") {
      const { _an, ...e } = liste[+b.dataset.i];
      sessionStorage.setItem("entwurf", JSON.stringify(e));
      location.hash = "#/entwurf";
      return;
    }
    if (b.dataset.a === "speichern") {
      if (!document.getElementById("bestaetigt").checked) return zeichnen("Bitte bestätige die Personenzahlen.");
      b.disabled = true;
      b.textContent = "Speichere …";
      try {
        const entwuerfe = liste.filter((e) => e._an).map(({ _an, ...e }) => e);
        const erg = await api("import/fremd/speichern", { method: "POST", body: { entwuerfe, kochbuch_id: kochbuch ? +kochbuch : null } });
        sessionStorage.removeItem("fremdimport");
        hinweis(`${erg.angelegt} Rezepte übernommen`);
        if (erg.fehler.length) { zeichnen(`Nicht übernommen: ${esc(erg.fehler.join("; "))}`); return; }
        location.hash = "#/";
      } catch (e) { zeichnen(esc(e.message)); }
    }
  };
  zeichnen();
}
