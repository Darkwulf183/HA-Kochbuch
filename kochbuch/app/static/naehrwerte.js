// Release 2.0: Nährwerte, Makro-Kreis, Nutri-Score, BE/KE und Profil-Ampel (CLAUDE.md 4.10–4.12).
import { esc, zahlDe } from "./mengen.js";

const NAMEN = [
  ["kcal", "Kalorien", "kcal"], ["eiweiss", "Eiweiß", "g"], ["kh", "Kohlenhydrate", "g"], ["zucker", "davon Zucker", "g"],
  ["fett", "Fett", "g"], ["ges_fett", "davon gesättigt", "g"], ["ballaststoffe", "Ballaststoffe", "g"], ["salz", "Salz", "g"],
];
const NUTRI_FARBE = { A: "#038141", B: "#85bb2f", C: "#fecb02", D: "#ee8100", E: "#e63e11" };
const AMPEL_TEXT = { rot: "Passt nicht zu deinem Profil", gelb: "Mit Vorsicht – bitte prüfen", gruen: "Passt zu deinem Profil" };

const zahl = (w, einheit) => (einheit === "kcal" ? Math.round(w).toLocaleString("de-DE") : zahlDe(Math.round(w * 10) / 10, false));

export function ampelPunkt(ampel, titel = "") {
  if (!ampel) return "";
  return `<span class="ampel-punkt ${ampel}" title="${esc(titel || AMPEL_TEXT[ampel])}" aria-label="${esc(AMPEL_TEXT[ampel])}"></span>`;
}

export function nutriBadge(ns, klein = false) {
  if (!ns) return "";
  return `<span class="nutri ${klein ? "klein" : ""}" title="Nutri-Score ${ns.klasse} – Schätzung aus den Zutaten">
    ${klein ? "" : '<span class="nutri-name">Nutri-Score</span>'}${"ABCDE".split("").map((k) => `<b class="${k === ns.klasse ? "an" : ""}" style="--f:${NUTRI_FARBE[k]}">${k}</b>`).join("")}
    ${klein ? "" : '<small>Schätzung</small>'}</span>`;
}

/** Makros als Kreisdiagramm (Anteile an der Energie). */
export function makroKreis(m, groesse = 96) {
  if (!m || !(m.eiweiss + m.kh + m.fett)) return "";
  const teile = [["eiweiss", "Eiweiß", "var(--makro-eiweiss)"], ["kh", "Kohlenhydrate", "var(--makro-kh)"], ["fett", "Fett", "var(--makro-fett)"]];
  const r = 15.915, umfang = 100;
  let start = 0;
  const ringe = teile.map(([k, , farbe]) => {
    const anteil = m[k] || 0;
    const s = `<circle r="${r}" cx="21" cy="21" fill="none" stroke="${farbe}" stroke-width="6" stroke-dasharray="${anteil} ${umfang - anteil}" stroke-dashoffset="${25 - start}"/>`;
    start += anteil;
    return s;
  }).join("");
  return `<figure class="makro-kreis">
    <svg viewBox="0 0 42 42" width="${groesse}" height="${groesse}" role="img" aria-label="Makros: ${teile.map(([k, n]) => `${n} ${m[k]} %`).join(", ")}">${ringe}</svg>
    <figcaption>${teile.map(([k, n, farbe]) => `<span><i style="background:${farbe}"></i>${n} ${m[k]} %</span>`).join("")}</figcaption>
  </figure>`;
}

/** Nährwert-Abschnitt der Rezept-Übersicht. portionen = gerade gewählt. */
export function naehrwertBlock(r, a, portionen, e) {
  if (!a || !a.abdeckung.gesamt) return "";
  const f = portionen / r.grund_portionen;
  const p = e.profil || {};
  const fehlend = a.abdeckung.fehlend;
  const zielMahlzeit = p.ziel_kcal ? p.ziel_kcal / (p.mahlzeiten_pro_tag || 3) : null;
  let ziel = "";
  if (zielMahlzeit && a.portion.kcal > 0 && r.art !== "mischung") {
    const faktor = zielMahlzeit / a.portion.kcal;
    ziel = `<p class="ziel-portion">Für dein Ziel (${Math.round(zielMahlzeit)} kcal pro Mahlzeit): <b>${zahlDe(Math.round(faktor * 10) / 10, false)} Portionen</b> ≈ ${Math.round(a.portion_gramm * faktor)} g
      <button class="klein" data-a="ziel-portion" data-p="${Math.max(1, Math.round(faktor * 4) / 4)}">so viel einstellen</button></p>`;
  }
  return `
    <section class="naehrwerte" id="naehrwerte">
      <div class="nw-kopf">
        <h2 class="abschnitt">Nährwerte</h2>
        ${nutriBadge(a.nutri_score)}
      </div>
      <div class="nw-raster">
        <table class="nw-tabelle">
          <thead><tr><th></th><th>pro Portion</th><th>gesamt (${esc(zahlDe(portionen))} ${esc(r.portionen_einheit)})</th></tr></thead>
          <tbody>${NAMEN.map(([k, name, einheit]) => `<tr class="${k === "zucker" || k === "ges_fett" ? "unter" : ""}"><td>${name}</td>
            <td>${zahl(a.portion[k], einheit)} ${einheit}</td><td>${zahl(a.gesamt[k] * f, einheit)} ${einheit}</td></tr>`).join("")}
            ${p.diabetes ? `<tr class="be"><td>${p.diabetes_einheit === "KE" ? "Kohlenhydrateinheiten" : "Broteinheiten"}</td><td><b>${zahlDe(p.diabetes_einheit === "KE" ? a.ke : a.be, false)} ${p.diabetes_einheit}</b></td><td>${zahlDe(Math.round((p.diabetes_einheit === "KE" ? a.ke : a.be) * portionen * 10) / 10, false)} ${p.diabetes_einheit}</td></tr>` : ""}
          </tbody>
        </table>
        ${makroKreis(a.makros)}
      </div>
      ${a.auto_tags.length ? `<p class="auto-tags">${a.auto_tags.map((t) => `<span>${esc(t)}</span>`).join("")}</p>` : ""}
      ${ziel}
      <p class="feldhinweis">Eine Portion ≈ ${a.portion_gramm} g. ${esc(a.hinweis)}${fehlend.length ? ` <b>Nicht berechnet:</b> ${esc(fehlend.join(", "))}${a.abdeckung.zuverlaessig ? "" : " – die Werte sind deshalb unvollständig"}.` : ""}
        ${fehlend.length || a.pruefen.length ? ` <a class="nicht-drucken" href="#/bearbeiten/${r.id}">Zutaten zuordnen</a>` : ""}</p>
    </section>`;
}

/** Ampel mit betroffenen Zutaten (nur wenn ein Profil eingerichtet ist). */
export function ampelBlock(a, mitKnopf = true) {
  const p = a?.profil;
  if (!p || (!p.ampel && !p.mag_nicht.length)) return "";
  const zeilen = p.treffer.map((t) => `<li class="${t.stufe}"><b>${esc(t.grund)}:</b> ${esc(t.zutaten.join(", "))}</li>`)
    .concat(p.hinweise.map((h) => `<li class="info"><b>${esc(h.grund)}:</b> ${esc(h.zutaten.join(", "))}</li>`))
    .concat(p.mag_nicht.length ? [`<li class="mag"><b>Magst du nicht:</b> ${esc(p.mag_nicht.join(", "))}</li>`] : []);
  return `<section class="ampel ${p.ampel || "neutral"}">
    <div class="ampel-kopf">${ampelPunkt(p.ampel)}<b>${esc(AMPEL_TEXT[p.ampel] || "Hinweise zu deinem Profil")}</b>
      ${mitKnopf && (p.treffer.length || p.mag_nicht.length) ? '<button class="klein nicht-drucken" data-a="ersatz">Ersatz vorschlagen</button>' : ""}</div>
    ${zeilen.length ? `<ul>${zeilen.join("")}</ul>` : ""}
    <p class="feldhinweis">${esc(p.hinweis)}</p>
  </section>`;
}

/** Markierung einer Zutat in der Liste: rot/gelb/mag nicht. */
export function zutatMarke(a, name) {
  const p = a?.profil;
  if (!p) return "";
  const t = p.treffer.find((x) => x.zutaten.includes(name));
  if (t) return `<span class="z-marke ${t.stufe}" title="${esc(t.grund)}">${t.stufe === "rot" ? "!" : "⚠"}</span>`;
  if (p.mag_nicht.includes(name)) return '<span class="z-marke mag" title="magst du nicht">♡</span>';
  return "";
}
