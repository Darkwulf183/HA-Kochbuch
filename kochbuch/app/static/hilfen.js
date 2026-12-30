// Gemeinsame Hilfen für alle Ansichten.
import { esc, zahlDe, setBrueche } from "./mengen.js";
import { themaSetzen } from "./thema.js";

export { esc };

export async function api(pfad, optionen = {}) {
  const istForm = optionen.body instanceof FormData;
  const r = await fetch(`api/${pfad}`, {
    ...optionen,
    headers: istForm ? {} : { "Content-Type": "application/json" },
    body: optionen.body ? (istForm ? optionen.body : JSON.stringify(optionen.body)) : undefined,
  });
  if (r.status === 204) return null;
  const daten = await r.json().catch(() => ({}));
  if (!r.ok) {
    const d = daten.detail;
    throw new Error(Array.isArray(d) ? d.join("\n") : d || `Fehler ${r.status}`);
  }
  return daten;
}

export function hinweis(text) {
  const el = document.getElementById("hinweis");
  el.textContent = text;
  el.classList.add("sichtbar");
  clearTimeout(hinweis.t);
  hinweis.t = setTimeout(() => el.classList.remove("sichtbar"), 3200);
}

let einstellungenCache = null;
export async function einstellungen(neu = false) {
  if (!einstellungenCache || neu) {
    einstellungenCache = await api("einstellungen");
    setBrueche(einstellungenCache.brueche);
    themaSetzen(einstellungenCache.thema);
  }
  return einstellungenCache;
}

export const einheitText = (n, einheit) => `${zahlDe(n, false)} ${einheit}`;

export function dauerKurz(sek) {
  if (sek === null || sek === undefined) return "–";
  const min = Math.round(sek / 60);
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60), m = min % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

// Papierkorb, Filter, Buch, Schlagwort, Profil und Flamme nach Lucide
// (https://lucide.dev, ISC-Lizenz, Copyright (c) Lucide Contributors)
export const ICON = {
  stift: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
  teilen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="m16 6-4-4-4 4"/><path d="M12 2v13"/></svg>',
  drucken: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v8H6z"/></svg>',
  kopieren: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
  korb: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 11h14l-1.5 9h-11z"/><path d="m9 11 3-7 3 7"/></svg>',
  zahnrad: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>',
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>',
  pause: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg>',
  stopp: '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="1"/></svg>',
  papierkorb: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M10 11v6M14 11v6"/></svg>',
  filter: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 3H2l8 9.5V19l4 2v-8.5z"/></svg>',
  buch: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/></svg>',
  schlagwort: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 0-3.4z"/><path d="M7.5 7.5h.01"/></svg>',
  profil: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="9" cy="7" r="4"/><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="m16 11 2 2 4-4"/></svg>',
  hantel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6v12M18 6v12M3 9v6M21 9v6M6 12h12"/></svg>',
  aehre: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21V3M12 9 7.500 5M12 9l4.500-4M12 15l-5.500-4.500M12 15l5.500-4.500"/><path d="M3 20 21 4"/></svg>',
  flamme: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.400-.5-2-1-3-1.100-2.100-.2-4.100 2-6 .5 2.500 2 4.900 4 6.500s3 3.500 3 5.500a7 7 0 1 1-14 0c0-1.200.400-2.300 1-3a2.500 2.500 0 0 0 2.500 2.500z"/></svg>',
  streuer: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.500 9h9l1.200 10a2 2 0 0 1-2 2.200H8.300a2 2 0 0 1-2-2.200z"/><path d="M8 9a4 4 0 0 1 8 0"/><path d="M10.500 6.500h.01M13.500 6.500h.01"/></svg>',
  pruefen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7.500v5.500"/><path d="M12 16.500h.01"/></svg>',
  x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
};

// ---------- Ton und Vibration bei Timer-Ablauf (4.4) ----------
let audio = null;
export function tonFreischalten() {
  // iOS erlaubt Ton erst nach einer Berührung
  if (!audio) {
    try { audio = new (window.AudioContext || window.webkitAudioContext)(); } catch { audio = null; }
  }
  if (audio && audio.state === "suspended") audio.resume();
}
document.addEventListener("pointerdown", tonFreischalten, { once: false, passive: true });

export function alarm() {
  if (navigator.vibrate) navigator.vibrate([400, 150, 400, 150, 800]);
  if (!audio) return;
  const t0 = audio.currentTime;
  for (let i = 0; i < 6; i++) {
    const o = audio.createOscillator(), g = audio.createGain();
    o.type = "sine";
    o.frequency.value = i % 2 ? 660 : 880;
    g.gain.setValueAtTime(0.0001, t0 + i * 0.35);
    g.gain.exponentialRampToValueAtTime(0.4, t0 + i * 0.35 + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + i * 0.35 + 0.3);
    o.connect(g).connect(audio.destination);
    o.start(t0 + i * 0.35);
    o.stop(t0 + i * 0.35 + 0.32);
  }
}

// ---------- Timer-Abgleich mit dem Server ----------
// Der Server ist die Uhr; hier wird nur angezeigt und bei Ablauf gemeldet.
const bekannt = new Map(); // id -> status
let timerListe = [];
let abfrageZeit = 0;
const hoerer = new Set();

export function timerAbonnieren(fn) { hoerer.add(fn); fn(timerJetzt()); return () => hoerer.delete(fn); }

export function timerJetzt() {
  const vergangen = (Date.now() - abfrageZeit) / 1000;
  return timerListe.map((t) => ({ ...t, rest: t.status === "laeuft" ? Math.max(0, Math.round(t.rest - vergangen)) : t.rest }));
}

export async function timerAbfragen() {
  try {
    const liste = await api("timer");
    abfrageZeit = Date.now();
    for (const t of liste) {
      if (t.status === "abgelaufen" && bekannt.get(t.id) && bekannt.get(t.id) !== "abgelaufen") alarm();
      bekannt.set(t.id, t.status);
    }
    timerListe = liste;
  } catch { /* offline: letzte Liste weiter anzeigen */ }
  hoerer.forEach((fn) => fn(timerJetzt()));
}

export async function timerAktion(id, aktion, sekunden) {
  await api(`timer/${id}/${aktion}${sekunden ? `?sekunden=${sekunden}` : ""}`, { method: "POST" });
  await timerAbfragen();
}

export async function timerStarten(daten) {
  tonFreischalten();
  const t = await api("timer", { method: "POST", body: daten });
  bekannt.set(t.id, t.status);
  await timerAbfragen();
  return t;
}

setInterval(() => hoerer.forEach((fn) => fn(timerJetzt())), 1000);
setInterval(timerAbfragen, 4000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) timerAbfragen(); });

// ---------- App-Info (Add-on, Windows oder eigener Server) ----------
let infoCache = null;
export async function appInfo(neu = false) {
  if (!infoCache || neu) infoCache = await api("info").catch(() => ({ modus: "server", ha: false }));
  return infoCache;
}
/** Ohne Home Assistant (Windows-Version ohne Verbindung) entfallen HA-Listen. */
export const ohneHA = (info) => info.modus === "windows" && !info.ha;

// ---------- Lebensmittel-Datenbank (2.0) ----------
let lmCache = null;
export async function lebensmittelDaten(neu = false) {
  if (!lmCache || neu) {
    const [liste, info] = await Promise.all([api("lebensmittel"), api("lebensmittel/info")]);
    lmCache = { liste, info, nach: Object.fromEntries(liste.map((x) => [x.schluessel, x])) };
  }
  return lmCache;
}
export const ABTEILUNG_REIHENFOLGE = ["obst_gemuese", "brot", "fleisch_fisch", "kuehlregal", "trocken", "konserven", "gewuerze", "oele", "suesses", "getraenke", "tiefkuehl", "sonstiges"];
/** Zeilen [{…, abteilung}] nach Abteilung gruppieren → [[name, zeilen], …] in Ladenreihenfolge. */
export function nachAbteilung(zeilen, info) {
  const gruppen = new Map();
  for (const z of zeilen) {
    const a = z.abteilung || "sonstiges";
    if (!gruppen.has(a)) gruppen.set(a, []);
    gruppen.get(a).push(z);
  }
  return ABTEILUNG_REIHENFOLGE.filter((a) => gruppen.has(a)).map((a) => [info?.abteilungen?.[a] || a, gruppen.get(a)]);
}

/** Fenster von unten (Bottom Sheet) mit Schließen per ✕, Esc, Hintergrund und Seitenwechsel. */
export function sheetOeffnen(label) {
  const huelle = document.createElement("div");
  huelle.className = "sheet-huelle";
  huelle.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-label="${esc(label)}"></div>`;
  document.body.appendChild(huelle);
  requestAnimationFrame(() => huelle.classList.add("offen"));
  const taste = (ev) => { if (ev.key === "Escape") schliessen(); };
  const schliessen = () => {
    huelle.classList.remove("offen"); setTimeout(() => huelle.remove(), 250);
    document.removeEventListener("keydown", taste); window.removeEventListener("hashchange", schliessen);
  };
  document.addEventListener("keydown", taste);
  window.addEventListener("hashchange", schliessen);
  huelle.addEventListener("click", (ev) => { if (ev.target === huelle || ev.target.closest("[data-a=zu]")) schliessen(); });
  return { huelle, sheet: huelle.firstChild, schliessen };
}

// ---------- KI-Lampe und Kosten-Info (2.5) ----------
/** Lampe „KI verbunden ja/nein“ in el; unten (optional) der rote Hinweis, wenn keine KI da ist. */
export async function kiLampe(el, unten = null) {
  const malen = (art, text) => { el.innerHTML = `<span class="ki-lampe ${art}" role="status"><i></i><span>${text}</span></span>`; };
  malen("prueft", "KI-Verbindung wird geprüft …");
  const s = await api("ki/status").catch(() => null);
  if (!el.isConnected) return;
  if (!s) return malen("prueft", "KI-Verbindung lässt sich gerade nicht prüfen");
  if (s.status === "ok") return malen("an", `KI verbunden: ${esc(s.dienst)}${s.ersatz ? ` (Ersatz-Dienst, denn beim ersten gilt: ${esc(s.meldung)})` : ""}`);
  malen("aus", s.status === "aus" ? "Keine KI verbunden" : `Keine KI verbunden. ${esc(s.dienst)}: ${esc(s.meldung)}`);
  if (unten) {
    unten.hidden = false;
    unten.innerHTML = `Ohne KI geht der Import nur eingeschränkt: Handschrift kann die App nicht lesen, bei Fotos und YouTube-Videos fehlt oft etwas.
      <a href="${s.status === "aus" ? "#/hilfe/ki" : "#/einstellungen"}">${s.status === "aus" ? "So verbindest du eine KI" : "Einstellungen öffnen"}</a>`;
  }
}

/** Große Info beim allerersten Öffnen: KI-Dienste können Geld kosten. Danach nie wieder. */
let kostenInfoOffen = false;
export async function kostenInfoZeigen() {
  if (kostenInfoOffen || (await einstellungen()).kosten_hinweis_gesehen) return;
  kostenInfoOffen = true;
  const dlg = document.createElement("dialog");
  dlg.className = "kosten-info";
  dlg.setAttribute("aria-labelledby", "kosten-titel");
  dlg.innerHTML = `
    <h2 id="kosten-titel">Gut zu wissen: KI-Dienste können Geld kosten</h2>
    <p>Granny's Kitchen Box läuft auch ganz ohne KI. Mit einer KI kann die App zusätzlich Rezepte von Fotos, aus Handschrift und aus YouTube-Videos ablesen.</p>
    <p><b>Dienste wie Claude, OpenAI oder Google Gemini musst du dafür selbst beim Anbieter buchen, und das ist meist kostenpflichtig.</b> Abgerechnet wird direkt mit dem Anbieter, nach Verbrauch.</p>
    <p>Kostenlos geht es mit Ollama. Diese KI läuft auf deinem eigenen Rechner.</p>
    <p class="feldhinweis">Solange du keinen Dienst einträgst, entstehen durch die KI keine Kosten.</p>
    <div class="knoepfe"><button type="button" data-a="hilfe">Mehr dazu in der Hilfe</button><button type="button" class="haupt" data-a="ok" autofocus>Verstanden</button></div>`;
  document.body.appendChild(dlg);
  let ziel = "";
  dlg.onclick = (ev) => {
    const a = ev.target.closest("button")?.dataset.a;
    if (!a) return;
    if (a === "hilfe") ziel = "#/hilfe/ki";
    dlg.close();
  };
  dlg.onclose = async () => {
    dlg.remove();
    if (ziel) location.hash = ziel;
    try { await api("einstellungen", { method: "PUT", body: { kosten_hinweis_gesehen: true } }); await einstellungen(true); }
    catch { /* dann erscheint die Info beim nächsten Öffnen noch einmal */ }
  };
  dlg.showModal();
}

// ---------- Kochbücher (2.5) ----------
/** Gehört das Rezept in dieses Kochbuch? Rezepte ohne Kochbuch gehören zum Standard-Kochbuch. */
export function imKochbuch(r, buch, buecher) {
  return r.kochbuch_ids.includes(buch.id) || (buch.standard && !r.kochbuch_ids.some((id) => buecher.some((b) => b.id === id)));
}

export const hilfeKnopf = (thema = "") => `<a class="knopf symbol hilfe-knopf" href="#/hilfe${thema ? "/" + thema : ""}" title="Hilfe" aria-label="Hilfe">?</a>`;

// ---------- Einkaufsliste drucken (4.8) ----------
export function druckeEinkaufsliste({ titel, unterzeile, zeilen, abteilungen = null }) {
  document.getElementById("druck-einkauf")?.remove();
  const el = document.createElement("section");
  el.id = "druck-einkauf";
  const datum = new Date().toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
  el.innerHTML = `
    <h1>Einkaufsliste</h1>
    <p class="druck-unter"><b>${esc(titel)}</b>${unterzeile ? ` · ${esc(unterzeile)}` : ""} · ${esc(datum)}</p>
    ${(abteilungen ? nachAbteilung(zeilen, abteilungen) : [["", zeilen]]).map(([name, liste]) => `${name ? `<h2>${esc(name)}</h2>` : ""}
    <ul>${liste.map((z) => `<li><span class="kaestchen"></span><span>${z.menge ? `<b>${esc(z.menge)}</b> ` : ""}${esc(z.name)}${z.hinweis ? `<small>${esc(z.hinweis)}</small>` : ""}</span></li>`).join("")}</ul>`).join("")}
    <p class="druck-fuss">Granny's Kitchen Box</p>`;
  document.body.appendChild(el);
  document.body.classList.add("druck-einkauf");
  const weg = () => { document.body.classList.remove("druck-einkauf"); el.remove(); window.removeEventListener("afterprint", weg); };
  window.addEventListener("afterprint", weg);
  window.print();
  // manche Browser (z. B. iOS) melden afterprint nicht zuverlässig
  setTimeout(() => { if (!window.matchMedia("print").matches) weg(); }, 60000);
}

// ---------- Teilen und Kopieren mit Rückfall ----------
// In der HA-Seitenleiste läuft die App in einem iframe (Ingress). Dort blockiert
// der Browser oft Web Share und die Zwischenablage-API. Dann zeigen wir den Text
// in einem Fenster zum Kopieren oder Speichern an.
function kopierenAlt(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.cssText = "position:fixed;top:0;left:0;opacity:0;";
  document.body.appendChild(ta);
  ta.select();
  ta.setSelectionRange(0, text.length);
  let ok = false;
  try { ok = document.execCommand("copy"); } catch { ok = false; }
  ta.remove();
  return ok;
}

export async function kopieren(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; }
  } catch { /* weiter mit Rückfall */ }
  return kopierenAlt(text);
}

export function textFenster(titel, text, rezeptDatei = null) {
  document.getElementById("text-fenster")?.remove();
  const huelle = document.createElement("div");
  huelle.id = "text-fenster";
  huelle.className = "sheet-huelle offen";
  huelle.innerHTML = `
    <div class="sheet" role="dialog" aria-modal="true" aria-label="${esc(titel)}">
      <div class="sheet-kopf"><div><h2>${esc(titel)}</h2><span class="feldhinweis">Text markieren und kopieren, z. B. für WhatsApp oder eine E-Mail.</span></div>
        <button class="rund" data-a="zu" aria-label="Schließen">✕</button></div>
      <textarea class="teil-text" readonly rows="14">${esc(text)}</textarea>
      <div class="knopfzeile zwei">
        <button class="haupt" data-a="kopie">Kopieren</button>
        <button data-a="datei">Als Textdatei speichern</button>
      </div>
      ${rezeptDatei ? `<p class="feldhinweis">Oder als <a href="${esc(rezeptDatei)}" download>Rezept-Datei speichern</a> – die kann jemand anderes in Granny's Kitchen Box unter „Importieren → Datei wählen“ einlesen.</p>` : ""}
    </div>`;
  document.body.appendChild(huelle);
  const ta = huelle.querySelector("textarea");
  ta.focus(); ta.select();
  const zu = () => { huelle.remove(); document.removeEventListener("keydown", taste); window.removeEventListener("hashchange", zu); };
  const taste = (ev) => { if (ev.key === "Escape") zu(); };
  document.addEventListener("keydown", taste);
  window.addEventListener("hashchange", zu);
  huelle.addEventListener("click", async (ev) => {
    if (ev.target === huelle) return zu();
    const b = ev.target.closest("[data-a]");
    if (!b) return;
    if (b.dataset.a === "zu") return zu();
    if (b.dataset.a === "kopie") {
      ta.select();
      if (await kopieren(text)) { hinweis("Kopiert"); b.textContent = "Kopiert ✓"; }
      else hinweis("Bitte den markierten Text selbst kopieren");
    }
    if (b.dataset.a === "datei") {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
      a.download = `${titel.replace(/[\\/:*?"<>|]+/g, "").trim() || "text"}.txt`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    }
  });
}

/** Teilen-Menü des Geräts; geht das nicht (z. B. im HA-iframe), Textfenster. */
export async function teilen(titel, text, rezeptDatei = null) {
  if (navigator.share) {
    try { await navigator.share({ title: titel, text }); return; }
    catch (e) { if (e && e.name === "AbortError") return; } // vom Nutzer abgebrochen
  }
  textFenster(titel, text, rezeptDatei);
}

/** Kopieren; klappt die Zwischenablage nicht, Textfenster. */
export async function kopierenOderZeigen(titel, text, meldung = "Kopiert") {
  if (await kopieren(text)) hinweis(meldung);
  else textFenster(titel, text);
}

// ---------- Rezept teilen: als .granny-Datei oder als Text ----------
// Die .granny-Datei enthält das Rezept samt Foto (JSON). Empfänger lesen sie in
// Granny's Kitchen Box unter „Importieren“ ein, unter Windows per Doppelklick.
export function rezeptTeilenFenster(r, text) {
  document.getElementById("text-fenster")?.remove();
  const url = `api/rezepte/${r.id}/export`;
  let datei = null; // vorab laden: iOS erlaubt Teilen nur direkt nach dem Tippen
  fetch(url).then(async (a) => {
    if (!a.ok) return;
    const name = (/filename="([^"]+)"/.exec(a.headers.get("content-disposition") || "") || [])[1] || "rezept.granny";
    const blob = await a.blob();
    for (const typ of ["application/octet-stream", "application/json", "text/plain"]) {
      const f = new File([blob], name, { type: typ });
      if (navigator.canShare?.({ files: [f] })) { datei = f; break; }
    }
  }).catch(() => {});

  const huelle = document.createElement("div");
  huelle.id = "text-fenster";
  huelle.className = "sheet-huelle offen";
  huelle.innerHTML = `
    <div class="sheet" role="dialog" aria-modal="true" aria-label="Rezept teilen">
      <div class="sheet-kopf"><div><h2>${esc(r.titel)} teilen</h2>
        <span class="feldhinweis">Als Datei bekommt der Empfänger das komplette Rezept mit Foto und kann es in Granny's Kitchen Box importieren.</span></div>
        <button class="rund" data-a="zu" aria-label="Schließen">✕</button></div>
      <div class="teil-optionen">
        <button class="haupt breit" data-a="datei-teilen">Rezept-Datei senden <small>WhatsApp, E-Mail, AirDrop …</small></button>
        <a class="knopf breit" href="${esc(url)}" download data-a="datei-speichern">Rezept-Datei speichern <small>.granny auf dieses Gerät</small></a>
        <button class="breit" data-a="text-teilen">Als Text teilen <small>zum Lesen ohne App</small></button>
      </div>
      <p class="feldhinweis">Empfänger: in Granny's Kitchen Box auf „Importieren → Datei wählen“ tippen und die Datei wählen. Unter Windows reicht ein Doppelklick auf die Datei.</p>
    </div>`;
  document.body.appendChild(huelle);
  const zu = () => { huelle.remove(); document.removeEventListener("keydown", taste); window.removeEventListener("hashchange", zu); };
  const taste = (ev) => { if (ev.key === "Escape") zu(); };
  document.addEventListener("keydown", taste);
  window.addEventListener("hashchange", zu);
  huelle.addEventListener("click", async (ev) => {
    if (ev.target === huelle) return zu();
    const b = ev.target.closest("[data-a]");
    if (!b) return;
    switch (b.dataset.a) {
      case "zu": return zu();
      case "datei-speichern": hinweis("Rezept-Datei wird gespeichert"); return;
      case "datei-teilen":
        if (datei) {
          try { await navigator.share({ files: [datei], title: r.titel }); return zu(); }
          catch (e) { if (e && e.name === "AbortError") return; }
        }
        // Teilen von Dateien geht hier nicht (z. B. in der HA-Seitenleiste): speichern
        huelle.querySelector("[data-a=datei-speichern]").click();
        hinweis("Datei gespeichert – du kannst sie jetzt z. B. an eine E-Mail anhängen");
        return;
      case "text-teilen": zu(); return teilen(r.titel, text);
      default:
    }
  });
}

// ---------- Fortschritt langer Importe (2.2) ----------
const uhr = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** Startet die Anzeige in `el` und gibt { vorgang, stopp } zurück.
 *  vorgang an die Import-Anfrage hängen, stopp() nach Ende aufrufen.
 *  Zeigt die Schritte (erledigt ✓, aktueller mit laufender Uhr) – ohne Prozent,
 *  weil niemand vorher weiß, wie lange die KI braucht. */
let letzteAusgabe = "";
/** Was Ollama beim letzten Import geschrieben hat (nur mit „KI-Ausgabe mitlesen“). */
export const letzteKiAusgabe = () => letzteAusgabe;

/** Kasten unter der Fortschrittsanzeige: der Rohtext der KI, live, mit Knopf zum Kopieren (2.4.6). */
function ausgabeKasten(el) {
  let kasten = null;
  return (text) => {
    if (text === undefined || !el.isConnected) return;
    if (!kasten) {
      kasten = document.createElement("div");
      kasten.className = "ki-ausgabe";
      kasten.innerHTML = '<div class="kopf"><b>KI-Ausgabe</b><button type="button" class="klein">Kopieren</button></div><pre></pre>';
      kasten.querySelector("button").onclick = async () => {
        if (await kopieren(letzteAusgabe)) hinweis("Kopiert"); else textFenster("KI-Ausgabe", letzteAusgabe);
      };
      el.after(kasten);
    }
    const pre = kasten.querySelector("pre");
    const unten = pre.scrollHeight - pre.scrollTop - pre.clientHeight < 40; // mitlaufen, außer jemand hat hochgescrollt
    if (text) letzteAusgabe = text;
    pre.textContent = text || "Die KI hat noch nichts geschrieben …";
    if (unten) pre.scrollTop = pre.scrollHeight;
  };
}

export function fortschrittStarten(el, erster = "Wird hochgeladen") {
  const vorgang = (crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`).replace(/[^A-Za-z0-9-]/g, "").slice(0, 40);
  const start = Date.now();
  let schritte = [{ text: erster, seit: 0 }];
  let aus = false;
  el.className = "laedt fortschritt";
  if (el.nextElementSibling?.classList.contains("ki-ausgabe")) el.nextElementSibling.remove();
  const ausgabe = ausgabeKasten(el);
  const malen = () => {
    const jetzt = (Date.now() - start) / 1000;
    el.innerHTML = `<ol>${schritte.map((s, i) => {
      const letzter = i === schritte.length - 1;
      const dauer = (letzter ? jetzt : schritte[i + 1].seit) - s.seit;
      return `<li class="${letzter ? "aktiv" : "fertig"}"><span class="zeichen">${letzter ? '<span class="dreher"></span>' : "✓"}</span>${esc(s.text)}${letzter ? " …" : ""} <span class="zeit">${uhr(Math.max(0, dauer))}</span></li>`;
    }).join("")}</ol><div class="gesamt">Insgesamt ${uhr(jetzt)}</div>`;
  };
  const holen = async () => {
    if (aus) return;
    try {
      const f = await api(`import/fortschritt/${vorgang}`);
      ausgabe(f.ausgabe);
      if (f.bekannt && f.schritte.length) {
        // Hochladen ist fertig, sobald der Server meldet
        schritte = [{ text: erster, seit: 0 }, ...f.schritte.map((s) => ({ text: s.text, seit: Math.max(0.1, s.seit) }))];
      }
    } catch { /* Anzeige läuft trotzdem weiter */ }
  };
  malen();
  const t1 = setInterval(malen, 1000);
  const t2 = setInterval(holen, 1000);
  return { vorgang, stopp() {
    aus = true; clearInterval(t1); clearInterval(t2);
    api(`import/fortschritt/${vorgang}`).then((f) => { if (f.ausgabe) letzteAusgabe = f.ausgabe; ausgabe(f.ausgabe); }).catch(() => {});
  } };
}

/** Lokale KI (Windows-Setup mit Häkchen bzw. Modell-Download): Stand anzeigen, solange er läuft (2.2).
 *  beiFertig wird aufgerufen, wenn ein laufendes Einrichten geklappt hat. lief = true: gerade per
 *  Knopf gestartet – ist das Modell schon da, kann es vor der ersten Abfrage fertig sein. */
export async function lokaleKiAnzeigen(el, immer = false, beiFertig = null, lief = false) {
  if (!el) return;
  const gb = (b) => (b / 1e9).toLocaleString("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const malen = async () => {
    if (!el.isConnected) return false;
    let z;
    try { z = await api("lokale-ki"); } catch { return false; }
    const laeuft = ["startet", "wartet", "laedt", "pausiert"].includes(z.status);
    if (!laeuft && !(immer && z.status !== "aus") && !(z.status === "fehler" && z.vom_setup)) { el.innerHTML = ""; return false; }
    let inhalt = "";
    const detail = z.detail ? `<details class="feldhinweis"${el.querySelector("details")?.open ? " open" : ""}><summary>Technische Meldung</summary>${esc(z.detail)}</details>` : "";
    if (laeuft) {
      const teil = z.gesamt ? `${gb(z.geladen)} von ${gb(z.gesamt)} GB` : "";
      inhalt = `<b>Lokale KI wird eingerichtet</b> (Modell ${esc(z.modell || "")})<br>${esc(z.text || "")}${teil ? ` – ${teil}` : ""}
        ${z.gesamt ? `<progress max="${z.gesamt}" value="${z.geladen}"></progress>` : ""}
        <span class="feldhinweis">Das läuft im Hintergrund weiter. Bis es fertig ist, geht der KI-Import mit einem anderen Dienst oder per Texterkennung.</span>${detail}`;
    } else if (z.status === "fertig") {
      inhalt = `<b>Lokale KI bereit</b> (Modell ${esc(z.modell || "")}). ${esc(z.text || "")}`;
    } else if (z.status === "fehler") {
      inhalt = `<b>Lokale KI: Einrichten hat nicht geklappt.</b> ${esc(z.text || "")}<br>${z.naechster_start ? "Beim nächsten Start der App wird es erneut versucht. Sofort geht es" : "Noch einmal versuchen:"} unter Einstellungen → Lokale KI mit „Modell in Ollama laden“.${detail}`;
    }
    el.innerHTML = `<div class="lokale-ki">${inhalt}</div>`;
    if (lief && z.status === "fertig") beiFertig?.();
    lief = laeuft;
    return laeuft;
  };
  if (await malen()) {
    const t = setInterval(async () => { if (!(await malen())) clearInterval(t); }, 2000);
  }
}
