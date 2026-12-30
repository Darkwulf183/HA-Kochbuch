// Service Worker: App-Hülle offline verfügbar halten. API-Aufrufe gehen
// immer ans Netz (Rezepte sollen aktuell sein); fällt das Netz aus, wird die
// zuletzt geladene Antwort gezeigt.
// __VERSION__ setzt der Server beim Ausliefern ein (main.py, _mit_version).
const CACHE = "kochbuch-__VERSION__";
const HUELLE = ["./", "static/v__VERSION__/app.js", "static/v__VERSION__/mengen.js", "static/v__VERSION__/hilfen.js", "static/v__VERSION__/kochmodus.js", "static/v__VERSION__/einkauf.js", "static/v__VERSION__/einstellungen.js", "static/v__VERSION__/wochenplan.js", "static/v__VERSION__/thema.js", "static/v__VERSION__/naehrwerte.js", "static/v__VERSION__/anpassen.js", "static/v__VERSION__/profil.js", "static/v__VERSION__/gewuerze.js", "static/v__VERSION__/heute.js", "static/v__VERSION__/lebensmittel.js", "static/v__VERSION__/hilfe.js", "static/v__VERSION__/kianbieter.js", "static/v__VERSION__/papierkorb.js", "static/v__VERSION__/fremdimport.js", "static/v__VERSION__/style.css", "manifest.webmanifest", "static/v__VERSION__/icons/icon.svg"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(HUELLE.map((u) => new Request(u, { cache: "reload" })))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || url.pathname.includes("/api/timer") || url.pathname.includes("/api/ha/") || url.pathname.includes("/api/ki/status")) return;
  // Netz zuerst, Cache als Rückfall. Dateien der Oberfläche immer beim Server
  // nachprüfen, sonst kommt nach einem Update die alte aus dem Browser-Speicher.
  e.respondWith(
    fetch(req, url.pathname.includes("/static/") ? { cache: "no-cache" } : undefined).then((res) => {
      const kopie = res.clone();
      if (res.ok) caches.open(CACHE).then((c) => c.put(req, kopie));
      return res;
    }).catch(() => caches.match(req))
  );
});
