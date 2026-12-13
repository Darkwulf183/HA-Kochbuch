// Gemeinsame Hilfen für alle Ansichten.
import { esc, zahlDe, setBrueche } from "./mengen.js";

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

// ---------- Einkaufsliste drucken (4.8) ----------
export function druckeEinkaufsliste({ titel, unterzeile, zeilen }) {
  document.getElementById("druck-einkauf")?.remove();
  const el = document.createElement("section");
  el.id = "druck-einkauf";
  const datum = new Date().toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
  el.innerHTML = `
    <h1>Einkaufsliste</h1>
    <p class="druck-unter"><b>${esc(titel)}</b>${unterzeile ? ` · ${esc(unterzeile)}` : ""} · ${esc(datum)}</p>
    <ul>${zeilen.map((z) => `<li><span class="kaestchen"></span><span>${z.menge ? `<b>${esc(z.menge)}</b> ` : ""}${esc(z.name)}${z.hinweis ? `<small>${esc(z.hinweis)}</small>` : ""}</span></li>`).join("")}</ul>
    <p class="druck-fuss">Granny's Kitchen Box</p>`;
  document.body.appendChild(el);
  document.body.classList.add("druck-einkauf");
  const weg = () => { document.body.classList.remove("druck-einkauf"); el.remove(); window.removeEventListener("afterprint", weg); };
  window.addEventListener("afterprint", weg);
  window.print();
  // manche Browser (z. B. iOS) melden afterprint nicht zuverlässig
  setTimeout(() => { if (!window.matchMedia("print").matches) weg(); }, 60000);
}
