// Service Worker: App-Hülle offline verfügbar halten. API-Aufrufe gehen
// immer ans Netz (Rezepte sollen aktuell sein); fällt das Netz aus, wird die
// zuletzt geladene Antwort gezeigt.
const CACHE = "kochbuch-v26";
const HUELLE = ["./", "static/app.js", "static/mengen.js", "static/hilfen.js", "static/kochmodus.js", "static/einkauf.js", "static/einstellungen.js", "static/wochenplan.js", "static/thema.js", "static/naehrwerte.js", "static/anpassen.js", "static/profil.js", "static/gewuerze.js", "static/heute.js", "static/lebensmittel.js", "static/hilfe.js", "static/papierkorb.js", "static/fremdimport.js", "static/style.css", "manifest.webmanifest", "static/icons/icon.svg"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(HUELLE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || url.pathname.includes("/api/timer") || url.pathname.includes("/api/ha/")) return;
  // Netz zuerst, Cache als Rückfall
  e.respondWith(
    fetch(req).then((res) => {
      const kopie = res.clone();
      if (res.ok) caches.open(CACHE).then((c) => c.put(req, kopie));
      return res;
    }).catch(() => caches.match(req))
  );
});
