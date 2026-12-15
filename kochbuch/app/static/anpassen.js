// Release 2.0: Ersatz passend zum Profil (Original behalten / ersetzen / als Variante) und Meal-Prep.
import { esc, zahlDe } from "./mengen.js";
import { api, hinweis, sheetOeffnen, appInfo } from "./hilfen.js";

const ZUSATZ = { Gluten: "glutenfrei", Laktose: "laktosefrei", "Histamin: meiden": "histaminarm" };

/**
 * Ersatzfenster.
 * - gespeichertes Rezept (r.id): „Als Variante speichern“ oder „Im Rezept ersetzen“ über die API
 * - Entwurf (Import/Editor): beiEntwurf(auswahl, alsVariante) übernimmt die Wahl in den Entwurf
 */
export async function oeffneErsatz(r, { beiEntwurf = null } = {}) {
  const { sheet, schliessen } = sheetOeffnen("Ersatz vorschlagen");
  const z = { daten: null, wahl: {}, laedt: true, ki: false, fehler: "" };
  const titelVorschlag = () => {
    const gruende = new Set((z.daten?.vorschlaege || []).filter((v) => z.wahl[v.zutat_id]).map((v) => ZUSATZ[v.grund]).filter(Boolean));
    return `${r.titel} (${gruende.size ? [...gruende].join(", ") : "angepasst"})`;
  };

  async function laden(ki = false) {
    z.laedt = true; z.ki = ki; zeichnen();
    try {
      z.daten = await api("ersatz", { method: "POST", body: r.id && !beiEntwurf ? { rezept_id: r.id, ki } : { rezept: r, ki } });
      for (const v of z.daten.vorschlaege) if (!(v.zutat_id in z.wahl)) z.wahl[v.zutat_id] = true;
      z.fehler = z.daten.ki_fehler || "";
    } catch (e) { z.fehler = e.message; }
    z.laedt = false;
    zeichnen();
  }

  function zeichnen() {
    const d = z.daten;
    const gewaehlt = d ? d.vorschlaege.filter((v) => z.wahl[v.zutat_id]) : [];
    sheet.innerHTML = `
      <div class="sheet-griff"></div>
      <div class="sheet-kopf"><div><h2>Ersatz für ${esc(r.titel)}</h2>
        <span class="feldhinweis">Passend zu deinem Profil. Du entscheidest je Zutat: Original behalten oder ersetzen.</span></div>
        <button class="rund" data-a="zu" aria-label="Schließen">✕</button></div>
      ${z.laedt ? `<p class="laedt">${z.ki ? "Die KI sucht passende Ersatzzutaten …" : "Suche Ersatz …"}</p>` : ""}
      ${d && !z.laedt ? `
        ${d.vorschlaege.length ? `<div class="ersatz-liste">${d.vorschlaege.map((v) => `
          <div class="ersatz-zeile">
            <div><b>${esc(v.zutat)}</b> <span class="feldhinweis">${esc(v.grund)}</span></div>
            <div class="umschalter" role="group">
              <button data-a="wahl" data-id="${esc(v.zutat_id)}" data-w="0" class="${z.wahl[v.zutat_id] ? "" : "aktiv"}">Original</button>
              <button data-a="wahl" data-id="${esc(v.zutat_id)}" data-w="1" class="${z.wahl[v.zutat_id] ? "aktiv" : ""}">→ ${esc(v.ersatz)}${v.faktor && v.faktor !== 1 ? ` (× ${zahlDe(v.faktor, false)})` : ""}</button>
            </div>
            ${v.begruendung ? `<p class="feldhinweis">${esc(v.begruendung)} <small>(KI-Vorschlag)</small></p>` : ""}
          </div>`).join("")}</div>` : '<p class="feldhinweis">Für diese Zutaten kennt die App keinen festen Ersatz.</p>'}
        ${d.ohne_vorschlag.length ? `<div class="block klein-block"><b>Ohne Vorschlag:</b> ${d.ohne_vorschlag.map((o) => `${esc(o.zutat)} <span class="feldhinweis">(${esc(o.grund)})</span>`).join(", ")}
          ${d.ki_moeglich ? `<div><button class="klein" data-a="ki">KI nach Ersatz fragen</button></div>` : '<p class="feldhinweis">Mit einem KI-Dienst (Einstellungen) bekommst du auch dafür Vorschläge.</p>'}</div>` : ""}
        ${z.fehler ? `<p class="fehler">${esc(z.fehler)}</p>` : ""}
        ${d.vorschlaege.length ? `
          <label>Name der Variante <input id="v-titel" value="${esc(titelVorschlag())}"></label>
          <div class="knopfzeile zwei">
            <button class="haupt" data-a="variante" ${gewaehlt.length ? "" : "disabled"}>Als Variante speichern</button>
            <button data-a="ersetzen" ${gewaehlt.length ? "" : "disabled"}>${beiEntwurf ? "Im Entwurf ersetzen" : "Im Rezept ersetzen"}</button>
          </div>
          <p class="feldhinweis">${beiEntwurf ? "Variante: Das Original wird wie ausgelesen gespeichert, die angepasste Fassung zusätzlich." : "Variante: Das Original bleibt unverändert, die angepasste Fassung wird ein eigenes Rezept."}</p>` : ""}
        <p class="feldhinweis">Automatische Einschätzung, keine ärztliche Beratung.</p>` : ""}`;
  }

  sheet.addEventListener("click", async (ev) => {
    const b = ev.target.closest("[data-a]");
    if (!b) return;
    if (b.dataset.a === "wahl") { z.wahl[b.dataset.id] = b.dataset.w === "1"; return zeichnen(); }
    if (b.dataset.a === "ki") return laden(true);
    if (b.dataset.a !== "variante" && b.dataset.a !== "ersetzen") return;
    const auswahl = z.daten.vorschlaege.filter((v) => z.wahl[v.zutat_id]);
    const titel = sheet.querySelector("#v-titel")?.value.trim();
    const variante = b.dataset.a === "variante";
    if (beiEntwurf) { beiEntwurf(auswahl, variante, titel); schliessen(); return; }
    b.disabled = true;
    try {
      const neu = await api("ersatz/anwenden", { method: "POST", body: { rezept_id: r.id, auswahl, als_variante: variante, titel } });
      hinweis(variante ? "Variante gespeichert" : "Zutaten ersetzt");
      schliessen();
      location.hash = `#/rezept/${neu.id}`;
      if (!variante) window.dispatchEvent(new HashChangeEvent("hashchange"));
    } catch (e) { hinweis(e.message); b.disabled = false; }
  });
  zeichnen();
  laden(false);
}

/** Meal-Prep: mehrere Portionen vorkochen und auf Tage verteilen. */
export async function oeffneMealPrep(r, portionen) {
  const { sheet, schliessen } = sheetOeffnen("Meal-Prep");
  const heute = new Date();
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const tage = Array.from({ length: 7 }, (_, i) => { const d = new Date(heute); d.setDate(d.getDate() + i + 1); return d; });
  const z = { tage: new Set(tage.slice(0, 3).map(iso)), personen: 1, mahlzeit: "Mittagessen" };
  const gesamt = () => z.tage.size * z.personen;
  function zeichnen() {
    sheet.innerHTML = `
      <div class="sheet-griff"></div>
      <div class="sheet-kopf"><div><h2>Meal-Prep: ${esc(r.titel)}</h2><span class="feldhinweis">Einmal kochen, an mehreren Tagen essen.</span></div>
        <button class="rund" data-a="zu" aria-label="Schließen">✕</button></div>
      <h3>An welchen Tagen?</h3>
      <div class="schnellwahl tage">${tage.map((d) => `<button data-a="tag" data-d="${iso(d)}" class="${z.tage.has(iso(d)) ? "aktiv" : ""}">${d.toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" })}</button>`).join("")}</div>
      <div class="zeile"><label>Mahlzeit <select id="mp-mahlzeit">${["Frühstück", "Mittagessen", "Abendessen"].map((m) => `<option ${m === z.mahlzeit ? "selected" : ""}>${m}</option>`).join("")}</select></label>
        <div><span class="feldhinweis">Personen pro Tag</span><div class="regler"><button data-a="p-minus" ${z.personen <= 1 ? "disabled" : ""}>−</button><span class="zahl">${z.personen}</span><button data-a="p-plus">+</button></div></div></div>
      <p class="gruppen-summe"><b>${zahlDe(gesamt())} Portionen kochen</b><span class="feldhinweis">Grundrezept: ${zahlDe(r.grund_portionen)} ${esc(r.portionen_einheit)} – die Mengen werden fürs Kochen umgerechnet${portionen && portionen !== gesamt() ? ` (gerade eingestellt: ${zahlDe(portionen)})` : ""}.</span></p>
      <button class="haupt breit" data-a="los" ${z.tage.size ? "" : "disabled"}>In den Wochenplan (${z.tage.size} ${z.tage.size === 1 ? "Tag" : "Tage"})</button>
      <p class="feldhinweis">Tipp: Vorgekochtes abgedeckt im Kühlschrank lagern und innerhalb von 3–4 Tagen essen.</p>`;
  }
  sheet.addEventListener("change", (ev) => { if (ev.target.id === "mp-mahlzeit") z.mahlzeit = ev.target.value; });
  sheet.addEventListener("click", async (ev) => {
    const b = ev.target.closest("[data-a]");
    if (!b) return;
    switch (b.dataset.a) {
      case "tag": z.tage.has(b.dataset.d) ? z.tage.delete(b.dataset.d) : z.tage.add(b.dataset.d); break;
      case "p-minus": z.personen = Math.max(1, z.personen - 1); break;
      case "p-plus": z.personen += 1; break;
      case "los":
        b.disabled = true;
        try {
          await api("mealprep", { method: "POST", body: { rezept_id: r.id, portionen: gesamt(), tage: [...z.tage], mahlzeit: z.mahlzeit, personen_pro_tag: z.personen } });
          hinweis(`${z.tage.size} Tage eingeplant – Kochmodus ist auf ${zahlDe(gesamt())} Portionen gestellt`);
          schliessen();
          location.hash = `#/rezept/${r.id}`;
          window.dispatchEvent(new HashChangeEvent("hashchange"));
        } catch (e) { hinweis(e.message); b.disabled = false; }
        return;
      default: return;
    }
    zeichnen();
  });
  zeichnen();
  appInfo();
}
