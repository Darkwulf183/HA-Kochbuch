// Release 2.0: Profil mit drei Stufen + Tagesziele (CLAUDE.md 4.11). Keine medizinischen Fragen –
// nur das, was du selbst ankreuzt. Gespeichert wird nur im eigenen Server.
import { esc } from "./mengen.js";
import { api, hinweis, einstellungen, lebensmittelDaten, hilfeKnopf } from "./hilfen.js";

const app = document.getElementById("app");
const STUFE = ["verträglich", "kleine Mengen", "meiden"];

export async function zeigeProfil() {
  const [e, LM] = await Promise.all([einstellungen(true), lebensmittelDaten()]);
  const p = structuredClone(e.profil);
  let suche = "";

  const zeilen = (liste) => (liste || []).join("\n");
  const ausText = (t) => t.split("\n").map((x) => x.trim()).filter(Boolean);

  function histaminListe() {
    const q = suche.trim().toLowerCase();
    const alle = LM.liste.filter((x) => (q ? (x.name + " " + x.synonyme.join(" ")).toLowerCase().includes(q) : (p.histamin_liste[x.schluessel] ?? x.histamin) > 0));
    return alle.slice(0, q ? 40 : 200).map((x) => {
      const eigen = x.schluessel in p.histamin_liste;
      const stufe = p.histamin_liste[x.schluessel] ?? x.histamin;
      return `<div class="hist-zeile ${eigen ? "eigen" : ""}"><span>${esc(x.name)}</span>
        <div class="umschalter" role="group">${STUFE.map((t, i) => `<button type="button" data-a="hist" data-k="${esc(x.schluessel)}" data-s="${i}" class="${stufe === i ? "aktiv s" + i : ""}">${t}</button>`).join("")}</div>
        ${eigen ? `<button type="button" class="mini" data-a="hist-weg" data-k="${esc(x.schluessel)}" title="Auf Standard zurück">↺</button>` : ""}</div>`;
    }).join("") || '<p class="feldhinweis">Nichts gefunden.</p>';
  }

  function zeichnen() {
    app.innerHTML = `
      <a class="zurueck" href="#/">‹ Alle Rezepte</a>
      <div class="kopf"><h1>Mein Profil</h1><div class="aktionen">${hilfeKnopf("profil")}</div></div>
      <p class="feldhinweis">Die App markiert Rezepte mit einer Ampel und nennt die betroffenen Zutaten. <b>Automatische Einschätzung, keine ärztliche Beratung</b> – Packungsangaben bitte immer selbst prüfen.</p>
      <form id="pf" class="einstellungen">
        <div class="block stufe-rot">
          <h2>1. Allergien <span class="feldhinweis">strengste Stufe, Ampel rot</span></h2>
          <div class="checkliste spalten">${Object.entries(LM.info.allergene).map(([k, n]) => `<label class="check"><input type="checkbox" name="allergie" value="${k}" ${p.allergien.includes(k) ? "checked" : ""}> ${esc(n)}</label>`).join("")}</div>
          <label>Weitere Allergien (eine pro Zeile, z. B. Kiwi) <textarea name="allergien_eigene" rows="2">${esc(zeilen(p.allergien_eigene))}</textarea></label>
          <p class="feldhinweis">Bei Allergien gelten Zutaten, die keinem Lebensmittel zugeordnet sind, als „nicht geprüft“ (gelb).</p>
        </div>
        <div class="block stufe-gelb">
          <h2>2. Unverträglichkeiten <span class="feldhinweis">Ampel gelb</span></h2>
          <label class="check"><input type="checkbox" name="gluten" ${p.gluten ? "checked" : ""}> Gluten</label>
          <label class="check"><input type="checkbox" name="laktose" ${p.laktose ? "checked" : ""}> Laktose</label>
          <label class="check"><input type="checkbox" name="histamin" ${p.histamin ? "checked" : ""}> Histamin</label>
          ${p.histamin ? `<div class="histamin">
            <p class="feldhinweis">Deine Liste: „meiden“ macht die Ampel gelb, „kleine Mengen“ ist ein Hinweis. Die Voreinstellung ist eine grobe Faustregel – passe sie an deine Verträglichkeit an.</p>
            <input type="search" id="hist-suche" placeholder="Lebensmittel suchen und einstufen …" value="${esc(suche)}">
            <div id="hist-liste">${histaminListe()}</div>
          </div>` : ""}
          <label>Eigene Auslöser (eine pro Zeile, z. B. Zwiebel) <textarea name="ausloeser" rows="2">${esc(zeilen(p.ausloeser))}</textarea></label>
          <label class="check"><input type="checkbox" name="diabetes" ${p.diabetes ? "checked" : ""}> Diabetes – Kohlenhydrate pro Portion anzeigen als
            <select name="diabetes_einheit"><option value="BE" ${p.diabetes_einheit === "BE" ? "selected" : ""}>BE (12 g)</option><option value="KE" ${p.diabetes_einheit === "KE" ? "selected" : ""}>KE (10 g)</option></select></label>
        </div>
        <div class="block stufe-mag">
          <h2>3. Mag ich nicht <span class="feldhinweis">dezente Markierung</span></h2>
          <label>Zutaten (eine pro Zeile, z. B. Koriander) <textarea name="mag_nicht" rows="3">${esc(zeilen(p.mag_nicht))}</textarea></label>
        </div>
        <div class="block">
          <h2>Tagesziele <span class="feldhinweis">pro Person, für Training &amp; Fitness</span></h2>
          <div class="faktoren">
            <label>Kalorien (kcal)<input type="number" min="0" step="50" name="ziel_kcal" value="${p.ziel_kcal ?? ""}"></label>
            <label>Eiweiß (g)<input type="number" min="0" step="5" name="ziel_eiweiss" value="${p.ziel_eiweiss ?? ""}"></label>
            <label>Kohlenhydrate (g)<input type="number" min="0" step="5" name="ziel_kh" value="${p.ziel_kh ?? ""}"></label>
            <label>Fett (g)<input type="number" min="0" step="5" name="ziel_fett" value="${p.ziel_fett ?? ""}"></label>
            <label>Mahlzeiten pro Tag<input type="number" min="1" max="8" step="1" name="mahlzeiten_pro_tag" value="${p.mahlzeiten_pro_tag}"></label>
          </div>
          <p class="feldhinweis">Mit einem Kalorienziel zeigt jedes Rezept, wie viele Portionen zu deinem Ziel passen, und der Wochenplan rechnet jeden Tag gegen das Ziel. Leer lassen = kein Ziel.</p>
        </div>
        <div class="leiste"><button class="haupt">Profil speichern</button></div>
      </form>`;
  }

  function einlesen() {
    const f = document.getElementById("pf");
    p.allergien = [...f.querySelectorAll("input[name=allergie]:checked")].map((x) => x.value);
    p.allergien_eigene = ausText(f.allergien_eigene.value);
    for (const k of ["gluten", "laktose", "histamin", "diabetes"]) p[k] = f[k].checked;
    p.diabetes_einheit = f.diabetes_einheit.value;
    p.ausloeser = ausText(f.ausloeser.value);
    p.mag_nicht = ausText(f.mag_nicht.value);
    for (const k of ["ziel_kcal", "ziel_eiweiss", "ziel_kh", "ziel_fett"]) p[k] = f[k].value ? +f[k].value : null;
    p.mahlzeiten_pro_tag = Math.max(1, +f.mahlzeiten_pro_tag.value || 3);
  }

  app.onchange = (ev) => { if (ev.target.name === "histamin") { einlesen(); zeichnen(); } };
  app.oninput = (ev) => {
    if (ev.target.id === "hist-suche") { suche = ev.target.value; document.getElementById("hist-liste").innerHTML = histaminListe(); }
  };
  app.onclick = (ev) => {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    if (b.dataset.a === "hist") p.histamin_liste[b.dataset.k] = +b.dataset.s;
    if (b.dataset.a === "hist-weg") delete p.histamin_liste[b.dataset.k];
    document.getElementById("hist-liste").innerHTML = histaminListe();
  };
  app.onsubmit = async (ev) => {
    ev.preventDefault();
    einlesen();
    try {
      await api("einstellungen", { method: "PUT", body: { profil: p } });
      await einstellungen(true);
      hinweis("Profil gespeichert");
    } catch (err) { hinweis(err.message); }
  };
  zeichnen();
}
