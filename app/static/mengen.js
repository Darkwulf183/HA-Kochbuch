// Mengen skalieren, runden und anzeigen (CLAUDE.md, Abschnitt 4.6).
// Gleiche Rundungsregeln wie app/mengen.py.

const auf = (w, s) => Math.round(Math.round(w / s) * s * 1e6) / 1e6;

export function runden(menge, einheit) {
  if (menge <= 0) return 0;
  if (einheit === "g" || einheit === "ml") {
    if (menge < 10) return auf(menge, 1) || 1;
    if (menge < 100) return auf(menge, 5);
    return auf(menge, 10);
  }
  if (einheit === "kg" || einheit === "l") return auf(menge, 0.1) || 0.1;
  if (einheit === "Prise") return Math.max(1, Math.round(menge));
  return auf(menge, 0.25) || 0.25; // TL, EL, Tasse, Stück
}

export function zahlDe(wert) {
  if (Number.isInteger(wert)) return String(wert);
  return wert.toFixed(2).replace(/0+$/, "").replace(/\.$/, "").replace(".", ",");
}

// US-Umrechnung: g → oz/lb, ml → fl oz/cup; TL/EL/Stück bleiben
const US = {
  g: (m) => (m >= 454 ? [m / 453.592, "lb", 0.1] : [m / 28.3495, "oz", 0.5]),
  kg: (m) => [m * 2.20462, "lb", 0.1],
  ml: (m) => (m >= 60 ? [m / 240, "cup", 0.25] : [m / 29.5735, "fl oz", 0.5]),
  l: (m) => [m * 1000 / 240, "cup", 0.25],
};

/** Skalierte, gerundete Menge + Einheit für die Anzeige. */
export function anzeigeMenge(zutat, faktor, system = "metrisch") {
  if (zutat.menge === null || zutat.menge === undefined) return { menge: null, einheit: zutat.einheit || null };
  let m = zutat.menge * faktor;
  let e = zutat.einheit || null;
  if (system === "us" && US[e]) {
    const [wert, einheit, schritt] = US[e](m);
    return { menge: auf(wert, schritt) || schritt, einheit };
  }
  // Automatischer Einheitenwechsel ab 1000 g / 1000 ml
  if (e === "g" && m >= 1000) { m /= 1000; e = "kg"; }
  else if (e === "ml" && m >= 1000) { m /= 1000; e = "l"; }
  return { menge: runden(m, e), einheit: e };
}

export function zutatText(zutat, faktor, system) {
  const { menge, einheit } = anzeigeMenge(zutat, faktor, system);
  const teile = [];
  if (menge !== null) teile.push(zahlDe(menge));
  if (einheit) teile.push(einheit);
  return { menge: teile.join(" "), name: zutat.name };
}

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
export { esc };

/** Platzhalter {0001} im Schritttext durch aktuelle Menge + Zutat ersetzen (HTML). */
export function textAufloesen(text, zutaten, faktor, system) {
  const nachId = Object.fromEntries(zutaten.map((z) => [z.id, z]));
  return esc(text).replace(/\{(\d{4})\}/g, (roh, id) => {
    const z = nachId[id];
    if (!z) return roh; // unbekannte ID bleibt als Klartext stehen (4.7)
    const { menge, name } = zutatText(z, faktor, system);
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
