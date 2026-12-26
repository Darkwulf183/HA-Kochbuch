// Mengen skalieren, runden und anzeigen (CLAUDE.md, Abschnitt 4.6).
// Gleiche Rundungsregeln wie app/mengen.py.

const auf = (w, s) => Math.round(Math.round(w / s) * s * 1e6) / 1e6;

export function runden(menge, einheit) {
  if (menge <= 0) return 0;
  if (einheit === "g" || einheit === "ml") {
    // Beim Backen zählt jedes Gramm, bei Hefe jedes Zehntel
    if (menge < 1) return auf(menge, 0.01) || 0.01;
    return auf(menge, menge < 10 ? 0.1 : 1);
  }
  if (einheit === "kg" || einheit === "l") return Math.round(runden(menge * 1000, "g") * 1000) / 1e6;
  if (einheit === "Prise") return Math.max(1, Math.round(menge));
  return menge >= 0.25 ? auf(menge, 0.25) : auf(menge, 0.01) || 0.01; // TL, EL, Tasse, Stück
}

// Brüche (½, ¼, ¾) statt Dezimalkomma – Option in den Einstellungen (4.6)
let brueche = false;
export function setBrueche(an) { brueche = !!an; }
const BRUCH = { 0.25: "¼", 0.5: "½", 0.75: "¾" };

export function zahlDe(wert, bruchErlaubt = true) {
  if (Number.isInteger(wert)) return String(wert);
  if (brueche && bruchErlaubt) {
    const ganz = Math.floor(wert), rest = Math.round((wert - ganz) * 100) / 100;
    if (BRUCH[rest]) return (ganz ? String(ganz) : "") + BRUCH[rest];
  }
  // Drei Stellen nur, wenn die Zahl dort endet (1,325 kg, aber 0,33 statt 0,333)
  const stellen = wert < 0.1 ? 4 : Math.abs(wert * 1000 - Math.round(wert * 1000)) < 1e-6 ? 3 : 2;
  return wert.toFixed(stellen).replace(/0+$/, "").replace(/\.$/, "").replace(".", ",");
}

// Ausgeschriebene Einheiten für den Kochmodus („500 Gramm“, „3 Esslöffel“)
const LANG = {
  g: ["Gramm", "Gramm"], kg: ["Kilogramm", "Kilogramm"], ml: ["Milliliter", "Milliliter"], l: ["Liter", "Liter"],
  TL: ["Teelöffel", "Teelöffel"], EL: ["Esslöffel", "Esslöffel"], Tasse: ["Tasse", "Tassen"], cup: ["Tasse", "Tassen"],
  Prise: ["Prise", "Prisen"], oz: ["Unze", "Unzen"], lb: ["Pfund", "Pfund"], "fl oz": ["Flüssigunze", "Flüssigunzen"],
};
export function einheitLang(einheit, menge) {
  const l = LANG[einheit];
  if (!l) return einheit;
  return menge !== null && menge <= 1 ? l[0] : l[1];
}

// US-Umrechnung: g → oz/lb, ml → fl oz/cup; TL/EL/Stück bleiben
const US = {
  g: (m) => (m >= 454 ? [m / 453.592, "lb", 0.1] : [m / 28.3495, "oz", m < 57 ? 0.05 : 0.5]),
  kg: (m) => [m * 2.20462, "lb", 0.1],
  ml: (m) => (m >= 60 ? [m / 240, "cup", 0.25] : [m / 29.5735, "fl oz", 0.05]),
  l: (m) => [m * 1000 / 240, "cup", 0.25],
};

/** Skalierte, gerundete Menge + Einheit für die Anzeige. */
export function anzeigeMenge(zutat, faktor, system = "metrisch") {
  if (zutat.menge === null || zutat.menge === undefined) return { menge: null, einheit: zutat.einheit || null };
  let m = zutat.menge * faktor;
  let e = zutat.einheit || null;
  // Kleinstmengen in g/ml: 0,005 kg Hefe wären sonst nicht lesbar
  if ((e === "kg" || e === "l") && m > 0 && m < 0.01) { m *= 1000; e = e === "kg" ? "g" : "ml"; }
  // Unter 10 g/ml bleibt es auch bei US-Einheiten metrisch, oz wären zu grob
  if (system === "us" && US[e] && !((e === "g" || e === "ml") && m < 10)) {
    const [wert, einheit, schritt] = US[e](m);
    return { menge: auf(wert, schritt) || schritt, einheit };
  }
  // Automatischer Einheitenwechsel ab 1000 g / 1000 ml
  if (e === "g" && m >= 1000) { m /= 1000; e = "kg"; }
  else if (e === "ml" && m >= 1000) { m /= 1000; e = "l"; }
  // Nicht umgerechnet → genau die Menge aus dem Rezept, ohne Runden
  if (Math.abs(faktor - 1) < 1e-9) return { menge: Math.round(m * 1e6) / 1e6, einheit: e };
  return { menge: runden(m, e), einheit: e };
}

export function zutatText(zutat, faktor, system, lang = false) {
  const { menge, einheit } = anzeigeMenge(zutat, faktor, system);
  const teile = [];
  if (menge !== null) teile.push(zahlDe(menge, !["g", "ml", "kg", "l"].includes(einheit)));
  if (einheit) teile.push(lang ? einheitLang(einheit, menge) : einheit);
  return { menge: teile.join(" "), name: zutat.name };
}

/** Einkaufsgerechtes Aufrunden (4.2): Stück ganz, g/ml auf Packungsgrößen (unter 10 g/ml genau). */
export function einkaufRunden(zutat, faktor, system) {
  const a = anzeigeMenge(zutat, faktor, system);
  if (a.menge === null) return a;
  const e = a.einheit;
  let m = a.menge;
  if (!e) m = Math.ceil(m - 1e-9);
  else if (e === "g" || e === "ml") m = m < 10 ? m : m < 100 ? Math.ceil(m / 10) * 10 : m < 1000 ? Math.ceil(m / 50) * 50 : Math.ceil(m / 100) * 100;
  else if (e === "kg" || e === "l") m = Math.ceil(m * 4 - 1e-9) / 4;
  return { menge: m, einheit: e, exakt: a.menge };
}

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
export { esc };

/** Platzhalter {0001} im Schritttext durch aktuelle Menge + Zutat ersetzen (HTML). */
export function textAufloesen(text, zutaten, faktor, system, lang = false) {
  const nachId = Object.fromEntries(zutaten.map((z) => [z.id, z]));
  return esc(text).replace(/\{(\d{4})\}/g, (roh, id) => {
    const z = nachId[id];
    if (!z) return roh; // unbekannte ID bleibt als Klartext stehen (4.7)
    const { menge, name } = zutatText(z, faktor, system, lang);
    return `<span class="menge">${esc(menge ? `${menge} ${name}` : name)}</span>`;
  });
}

export function dauerText(sek) {
  const h = Math.floor(sek / 3600), m = Math.floor((sek % 3600) / 60), s = sek % 60;
  const zz = (n) => String(n).padStart(2, "0");
  return h ? `${h}:${zz(m)}:${zz(s)}` : `${zz(m)}:${zz(s)}`;
}

export function dauerWort(sek) {
  const min = Math.round(sek / 60);
  if (min < 60) return `${min} Minuten`;
  const h = Math.floor(min / 60), r = min % 60;
  return r ? `${h} Std. ${r} Min.` : `${h} ${h === 1 ? "Stunde" : "Stunden"}`;
}
