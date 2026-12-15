// Release 2.0: Gewürzschrank, Rubs/Mischungen und Würzempfehlungen (CLAUDE.md 4.14).
import { esc } from "./mengen.js";
import { api, hinweis, hilfeKnopf } from "./hilfen.js";

const app = document.getElementById("app");

export async function zeigeGewuerze() {
  const d = await api("gewuerze");
  const schrank = new Set(d.schrank);
  let suche = "";
  let nurSchrank = false;

  function gewuerzListe() {
    const q = suche.trim().toLowerCase();
    return d.gewuerze.filter((g) => (!q || g.name.toLowerCase().includes(q)) && (!nurSchrank || schrank.has(g.schluessel)))
      .map((g) => `<label class="check gewuerz ${schrank.has(g.schluessel) ? "da" : ""}"><input type="checkbox" data-k="${esc(g.schluessel)}" ${schrank.has(g.schluessel) ? "checked" : ""}> ${esc(g.name)}</label>`).join("")
      || '<p class="feldhinweis">Nichts gefunden. Fehlt ein Gewürz? Unter <a href="#/lebensmittel">Lebensmittel</a> anlegen (Merkmal „Gewürz“).</p>';
  }

  function zeichnen() {
    app.innerHTML = `
      <a class="zurueck" href="#/">‹ Alle Rezepte</a>
      <div class="kopf"><h1>Gewürzschrank &amp; Rubs</h1><div class="aktionen">${hilfeKnopf("gewuerze")}
        <a class="knopf" href="#/import">Rub per Foto</a><a class="knopf haupt" href="#/neu/mischung">+ Neue Mischung</a></div></div>
      <div class="block">
        <h2>Rubs &amp; Mischungen</h2>
        ${d.mischungen.length ? `<div class="mischungen">${d.mischungen.map((m) => `
          <div class="mischung">
            <label class="check" title="Habe ich fertig gemischt im Schrank"><input type="checkbox" data-k="rezept:${m.id}" ${schrank.has(`rezept:${m.id}`) ? "checked" : ""}> im Schrank</label>
            <div><a href="#/rezept/${m.id}"><b>${esc(m.titel)}</b></a>
              <span class="feldhinweis">${esc(m.gewuerze.join(", "))}</span>
              <span class="${m.mischbar ? "ok" : "fehlt"}">${m.mischbar ? "✓ kannst du aus deinem Schrank mischen" : `fehlt: ${esc(m.fehlt.join(", "))}`}</span></div>
          </div>`).join("")}</div>`
          : '<p class="feldhinweis">Noch keine Mischungen. Lege eine an oder fotografiere einen Rezeptzettel oder das Etikett einer Packung (Importieren → „Das ist eine Gewürzmischung“).</p>'}
        <p class="feldhinweis">Mischungen lassen sich in Rezepten als Zutat verlinken. Die App schlägt vor, wo ein Rub mehrere Einzelgewürze ersetzen kann – und umgekehrt, wie du einen Rub aus Einzelgewürzen mischst.</p>
      </div>
      <div class="block">
        <h2>Gewürzschrank <span class="feldhinweis">${[...schrank].filter((k) => !k.startsWith("rezept:")).length} von ${d.gewuerze.length} vorhanden</span></h2>
        <div class="filter"><input type="search" id="g-suche" placeholder="Gewürz suchen …" value="${esc(suche)}">
          <label class="check"><input type="checkbox" id="nur-schrank" ${nurSchrank ? "checked" : ""}> nur vorhandene</label></div>
        <div class="checkliste spalten" id="g-liste">${gewuerzListe()}</div>
      </div>
      <div class="block">
        <h2>Was passt wozu?</h2>
        <div class="empfehlungen">${Object.entries(d.empfehlungen).map(([g, namen]) => `<div><b>${esc(d.gruppen[g] || g)}</b><span>${esc(namen.join(", "))}</span></div>`).join("")}</div>
        <p class="feldhinweis">Faustregeln – in jedem Rezept zeigt die App unter „Würzen“, was davon schon drin ist und was du im Schrank hast.</p>
      </div>`;
  }

  let speichernT = null;
  const speichern = () => {
    clearTimeout(speichernT);
    speichernT = setTimeout(async () => {
      try { await api("gewuerze/schrank", { method: "PUT", body: { schrank: [...schrank] } }); }
      catch (e) { hinweis(e.message); }
    }, 400);
  };
  app.oninput = (ev) => { if (ev.target.id === "g-suche") { suche = ev.target.value; document.getElementById("g-liste").innerHTML = gewuerzListe(); } };
  app.onchange = async (ev) => {
    if (ev.target.id === "nur-schrank") { nurSchrank = ev.target.checked; document.getElementById("g-liste").innerHTML = gewuerzListe(); return; }
    const k = ev.target.dataset.k;
    if (!k) return;
    ev.target.checked ? schrank.add(k) : schrank.delete(k);
    ev.target.closest("label")?.classList.toggle("da", ev.target.checked);
    speichern();
    if (!k.startsWith("rezept:")) {
      // Mischbarkeit neu berechnen
      const neu = await api("gewuerze/schrank", { method: "PUT", body: { schrank: [...schrank] } }).then(() => api("gewuerze"));
      d.mischungen = neu.mischungen;
      const pos = window.scrollY;
      zeichnen();
      window.scrollTo(0, pos);
    }
  };
  zeichnen();
}
