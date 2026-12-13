// Hell/Dunkel (CLAUDE.md 4.9).
// Einstellung "thema": "auto" | "hell" | "dunkel".
// "auto" richtet sich im Home-Assistant-Add-on nach dem Design der HA-Oberfläche
// (die App läuft dort im Ingress-iframe auf derselben Adresse wie HA und kann
// dessen Farben lesen), sonst – z. B. in der Windows-Version – nach dem System.

const MERK = "gkb-thema-zuletzt";   // letzter wirksamer Modus, gegen Aufblitzen beim Start
const MERK_WAHL = "gkb-thema-wahl";  // Einstellung, bis der Server geantwortet hat
let wahl = "auto";
try { wahl = localStorage.getItem(MERK_WAHL) || "auto"; } catch { /* egal */ }
let uhr = null;

const systemDunkel = window.matchMedia("(prefers-color-scheme: dark)");

function helligkeit(farbe) {
  // "#fafafa", "#111", "rgb(250, 250, 250)" → 0..1, sonst null
  farbe = (farbe || "").trim();
  let r, g, b;
  let m = farbe.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i);
  if (m) {
    let h = m[1];
    if (h.length === 3) h = h.split("").map((x) => x + x).join("");
    [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
  } else if ((m = farbe.match(/rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)/i))) {
    [r, g, b] = [m[1], m[2], m[3]].map(Number);
  } else return null;
  return (0.299 * r + 0.587 * g + 0.114 * b) / 255;
}

// Liefert "hell"/"dunkel", wenn die App in der HA-Oberfläche läuft, sonst null.
export function haThema() {
  let p;
  try {
    if (window.parent === window) return null;
    p = window.parent.document;      // wirft bei fremder Herkunft
  } catch { return null; }
  if (!p.querySelector("home-assistant")) return null;
  // 1) tatsächlich angewendete Hintergrundfarbe des HA-Designs
  const stil = window.parent.getComputedStyle(p.documentElement);
  for (const v of ["--primary-background-color", "--card-background-color"]) {
    const h = helligkeit(stil.getPropertyValue(v));
    if (h !== null) return h < 0.5 ? "dunkel" : "hell";
  }
  // 2) gespeicherte Auswahl im Profil („Design“ – Hell/Dunkel/Automatisch)
  try {
    const s = JSON.parse(localStorage.getItem("selectedTheme") || "null");
    if (s && typeof s.dark === "boolean") return s.dark ? "dunkel" : "hell";
  } catch { /* egal */ }
  return null;
}

function wirksam() {
  if (wahl === "hell" || wahl === "dunkel") return wahl;
  return haThema() || (systemDunkel.matches ? "dunkel" : "hell");
}

function anwenden() {
  const t = wirksam();
  const html = document.documentElement;
  if (html.dataset.thema !== t) {
    html.dataset.thema = t;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = t === "hell" ? "#f6f4f0" : "#1a1a1a";
  }
  try { localStorage.setItem(MERK, t); } catch { /* egal */ }
}

export function themaSetzen(neu) {
  wahl = ["hell", "dunkel"].includes(neu) ? neu : "auto";
  try { localStorage.setItem(MERK_WAHL, wahl); } catch { /* egal */ }
  anwenden();
  clearInterval(uhr);
  // HA-Design kann jederzeit im Profil umgestellt werden → kurz nachsehen
  if (wahl === "auto" && haThema() !== null) uhr = setInterval(anwenden, 2000);
}

systemDunkel.addEventListener?.("change", anwenden);

// Sofort beim Laden: letzten Stand übernehmen, danach genau bestimmen
try {
  const z = localStorage.getItem(MERK);
  if (z) document.documentElement.dataset.thema = z;
} catch { /* egal */ }
anwenden();
