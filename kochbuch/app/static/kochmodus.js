// Kochmodus (CLAUDE.md 4.3–4.5): ein Schritt pro Bildschirm, Timer, Aufzeichnung.
import { esc, zutatText, textAufloesen, dauerText, dauerWort, zahlDe } from "./mengen.js";
import { api, hinweis, ICON, einstellungen, dauerKurz, timerAbonnieren, timerAbfragen, timerAktion, timerStarten, tonFreischalten } from "./hilfen.js";

const app = document.getElementById("app");

export async function zeigeKochmodus(rid, startIndex) {
  await einstellungen();
  const [r, statistik] = await Promise.all([api(`rezepte/${rid}`), api(`rezepte/${rid}/statistik`)]);
  if (!r.schritte.length) { hinweis("Dieses Rezept hat keine Schritte."); location.hash = `#/rezept/${rid}`; return; }
  const speicherKey = `kochsitzung:${rid}`;
  let gespeichert = JSON.parse(localStorage.getItem(speicherKey) || "null");
  let sitzung = null;
  if (gespeichert) {
    sitzung = await api(`sitzungen/${gespeichert.sid}`).catch(() => null);
    if (!sitzung || sitzung.status !== "laeuft") { sitzung = null; gespeichert = null; }
  }
  const z = {
    index: gespeichert ? gespeichert.index : 0,
    portionen: gespeichert ? gespeichert.portionen : (r.zuletzt_gewaehlte_portionen || r.grund_portionen),
    pausiert: false,
    ende: false,
    menu: false,
    timer: [],
  };
  if (Number.isInteger(startIndex) && startIndex >= 0 && startIndex < r.schritte.length) z.index = startIndex;
  if (!sitzung) sitzung = await api("sitzungen", { method: "POST", body: { rezept_id: r.id, portionen: z.portionen, schritt_id: r.schritte[z.index].id } });
  if (sitzung.ereignisse.length) {
    const letzte = [...sitzung.ereignisse].reverse().find((e) => e.typ === "pause_start" || e.typ === "pause_ende");
    z.pausiert = letzte?.typ === "pause_start";
  }
  const merken = () => localStorage.setItem(speicherKey, JSON.stringify({ sid: sitzung.id, index: z.index, portionen: z.portionen }));
  merken();

  // Bildschirm bleibt an (Wake Lock API)
  let sperre = null;
  const wachHalten = async () => { try { sperre = await navigator.wakeLock?.request("screen"); } catch { /* nicht unterstützt */ } };
  wachHalten();
  const sichtbar = () => { if (!document.hidden && !z.ende) wachHalten(); };
  document.addEventListener("visibilitychange", sichtbar);

  const faktor = () => z.portionen / r.grund_portionen;
  const schritt = () => r.schritte[z.index];
  const meineTimer = () => z.timer.filter((t) => t.sitzung_id === sitzung.id || !t.sitzung_id);

  function sitzungsZeit() {
    let pause = 0, start = null;
    for (const e of sitzung.ereignisse) {
      if (e.typ === "pause_start") start = e.t;
      if (e.typ === "pause_ende" && start) { pause += e.t - start; start = null; }
    }
    const jetzt = start ?? Date.now() / 1000;
    return Math.max(0, jetzt - sitzung.start - pause);
  }

  function timerBlock(s) {
    const t = meineTimer().find((x) => x.schritt_id === s.id && x.status !== "gestoppt");
    if (t && t.status === "abgelaufen" && !t.quittiert) {
      return `<div class="k-timer abgelaufen">
          <div class="k-zeit serif">Fertig!</div>
          <div class="k-timer-knoepfe">
            <button data-a="t-plus" data-id="${t.id}" data-s="300">+5 min</button>
            <button class="haupt" data-a="t-ok" data-id="${t.id}">OK</button>
          </div></div>`;
    }
    if (t && (t.status === "laeuft" || t.status === "pausiert")) {
      return `<div class="k-timer ${t.status}">
          <div class="k-zeit serif">${dauerText(t.rest)}</div>
          <div class="k-timer-knoepfe">
            <button data-a="t-minus" data-id="${t.id}" aria-label="Eine Minute weniger">−1</button>
            <button class="rund" data-a="${t.status === "laeuft" ? "t-pause" : "t-weiter"}" data-id="${t.id}" aria-label="${t.status === "laeuft" ? "Pause" : "Fortsetzen"}">${t.status === "laeuft" ? ICON.pause : ICON.play}</button>
            <button data-a="t-plus" data-id="${t.id}" data-s="60" aria-label="Eine Minute mehr">+1</button>
            <button data-a="t-stopp" data-id="${t.id}" aria-label="Timer stoppen">${ICON.stopp}</button>
          </div></div>`;
    }
    if (!s.timer_sekunden) return "";
    const zuletzt = statistik.timer_zuletzt?.[s.id];
    const vorschlag = zuletzt && Math.abs(zuletzt - s.timer_sekunden) >= 60
      ? `<button class="k-vorschlag" data-a="t-start" data-s="${zuletzt}">Du hast hier zuletzt ${Math.round(zuletzt / 60)} statt ${Math.round(s.timer_sekunden / 60)} min gebraucht – Timer auf ${Math.round(zuletzt / 60)} min stellen?</button>` : "";
    return `<div class="k-timer">
        <div class="k-zeit serif">${esc(dauerWort(s.timer_sekunden))}</div>
        <button class="rund gross" data-a="t-start" data-s="${s.timer_sekunden}" aria-label="Timer ${esc(dauerWort(s.timer_sekunden))} starten">${ICON.play}</button>
        ${vorschlag}</div>`;
  }

  function zeichnen() {
    if (z.ende) return zeichneAbschluss();
    const s = schritt();
    const n = r.schritte.length;
    const ids = [...new Set((s.text.match(/\{(\d{4})\}/g) || []).map((p) => p.slice(1, 5)))];
    const zutaten = ids.map((id) => r.zutaten.find((x) => x.id === id)).filter(Boolean);
    const eigene = statistik.schritte?.[s.id];
    const laufend = meineTimer().filter((t) => t.schritt_id !== s.id && ["laeuft", "pausiert", "abgelaufen"].includes(t.status) && !(t.status === "abgelaufen" && t.quittiert));
    app.innerHTML = `
      <section class="kochmodus" id="km">
        <header class="k-kopf">
          <button class="rund" data-a="schliessen" aria-label="Kochmodus schließen">${ICON.x}</button>
          <div class="k-titel"><b>${esc(r.titel)}</b><span class="k-uhr" id="uhr">${dauerText(Math.round(sitzungsZeit()))}</span></div>
          <div class="k-rechts">
            <button class="klein" data-a="menu" aria-label="Portionen">${zahlDe(z.portionen)} P.</button>
            <button class="rund" data-a="pause" aria-label="Kochen pausieren">${ICON.pause}</button>
          </div>
        </header>
        ${z.menu ? `<div class="k-menu"><span>Portionen</span>
            <button data-a="p-minus" ${z.portionen <= 1 ? "disabled" : ""}>−</button><b>${zahlDe(z.portionen)}</b><button data-a="p-plus">+</button>
            <span class="feldhinweis">Grundrezept: ${zahlDe(r.grund_portionen)} ${esc(r.portionen_einheit)}</span></div>` : ""}
        <nav class="k-punkte" aria-label="Schritte">
          ${r.schritte.map((x, i) => `<button class="${i === z.index ? "aktiv" : ""}" data-a="springen" data-i="${i}" aria-label="Schritt ${i + 1}: ${esc(x.titel)}"></button>`).join("")}
        </nav>
        ${laufend.length ? `<div class="k-leiste">${laufend.map((t) => `
            <button class="k-chip ${t.status}" data-a="zu-timer" data-schritt="${esc(t.schritt_id || "")}">
              ${t.status === "abgelaufen" ? "⏰" : t.status === "pausiert" ? "⏸" : "⏱"} ${esc(t.name)} <b>${t.status === "abgelaufen" ? "fertig" : dauerText(t.rest)}</b></button>`).join("")}</div>` : ""}
        <div class="k-inhalt">
          <h1 class="k-schritt serif">${esc(s.titel)}</h1>
          ${zutaten.length && zutaten.length <= 5 ? `<ul class="k-zutaten">${zutaten.map((x) => { const t = zutatText(x, faktor(), "metrisch", true); return `<li>${t.menge ? `<b>${esc(t.menge)}</b> ` : ""}${esc(t.name)}</li>`; }).join("")}</ul>` : ""}
          <p class="k-text${s.text.length > 220 ? " lang" : ""}">${textAufloesen(s.text, r.zutaten, faktor(), "metrisch", true)}</p>
          ${eigene >= 60 ? `<p class="k-eigen">Bei dir meist ${dauerKurz(eigene)}${s.timer_sekunden ? ` (Rezept: ${dauerKurz(s.timer_sekunden)})` : ""}</p>` : ""}
          ${timerBlock(s)}
        </div>
        <footer class="k-fuss">
          <button data-a="zurueck" ${z.index === 0 ? "disabled" : ""}>Zurück</button>
          <span>${z.index + 1} von ${n}</span>
          <button class="haupt" data-a="weiter">${z.index === n - 1 ? "Fertig" : "Weiter"}</button>
        </footer>
        ${z.pausiert ? `<div class="k-pause"><div class="serif">Pause</div><p>Die Zeit läuft nicht mit. Laufende Timer zählen weiter.</p><button class="haupt" data-a="pause-ende">Weiter kochen</button></div>` : ""}
      </section>`;
  }

  async function wechseln(neu) {
    if (neu < 0 || neu >= r.schritte.length || neu === z.index) return;
    z.index = neu;
    merken();
    zeichnen();
    sitzung = await api(`sitzungen/${sitzung.id}/ereignis`, { method: "POST", body: { typ: "schritt", schritt_id: schritt().id } });
  }

  function zeichneAbschluss() {
    const zeit = sitzungsZeit();
    app.innerHTML = `
      <section class="kochmodus abschluss">
        <header class="k-kopf"><button class="rund" data-a="zurueck-kochen" aria-label="Zurück zum letzten Schritt">‹</button><div class="k-titel"><b>${esc(r.titel)}</b></div><div></div></header>
        <div class="k-inhalt">
          <h1 class="k-schritt serif">Guten Appetit!</h1>
          <p class="k-text">Gekocht in ${dauerKurz(zeit)} für ${zahlDe(z.portionen)} ${esc(r.portionen_einheit)}.</p>
          ${r.notizen ? `<div class="notizen"><h3>Notizen</h3><p>${esc(r.notizen)}</p></div>` : ""}
          <div class="sterne" role="radiogroup" aria-label="Bewertung">${[1, 2, 3, 4, 5].map((i) => `<button data-a="stern" data-w="${i}" class="${i <= (z.bewertung || 0) ? "an" : ""}" aria-label="${i} Sterne">★</button>`).join("")}</div>
          <textarea id="notiz" rows="2" placeholder="Notiz, z. B. „Ofen braucht 10 min länger“">${esc(z.notiz || "")}</textarea>
          <div class="k-abschluss-knoepfe">
            <button data-a="verwerfen">Verwerfen</button>
            <button class="haupt" data-a="speichern">Sitzung speichern</button>
          </div>
          <p class="feldhinweis">Verwerfen, wenn du zwischendurch etwas anderes gemacht hast – dann zählt diese Zeit nicht in die Statistik.</p>
        </div>
      </section>`;
  }

  async function beenden(speichern) {
    const notiz = document.getElementById("notiz")?.value.trim() || null;
    const erg = await api(`sitzungen/${sitzung.id}/abschluss`, { method: "POST", body: { speichern, bewertung: z.bewertung || null, notiz } });
    localStorage.removeItem(speicherKey);
    aufraeumen();
    if (speichern && erg.auswertung) {
      const a = erg.auswertung;
      hinweis(`Gespeichert: ${dauerKurz(a.gesamt_sekunden)} (aktiv ${dauerKurz(a.aktiv_sekunden)}, Warten ${dauerKurz(a.warte_sekunden)})`);
    } else {
      hinweis("Sitzung verworfen");
    }
    location.hash = `#/rezept/${r.id}`;
  }

  // ---------- Bedienung ----------
  async function klick(ev) {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    tonFreischalten();
    const s = schritt();
    const id = b.dataset.id ? +b.dataset.id : null;
    try {
      switch (b.dataset.a) {
        case "weiter": return z.index === r.schritte.length - 1 ? (z.ende = true, zeichnen()) : wechseln(z.index + 1);
        case "zurueck": return wechseln(z.index - 1);
        case "springen": return wechseln(+b.dataset.i);
        case "zu-timer": { const i = r.schritte.findIndex((x) => x.id === b.dataset.schritt); if (i >= 0) wechseln(i); return; }
        case "schliessen": z.ende = true; return zeichnen();
        case "zurueck-kochen": z.ende = false; return zeichnen();
        case "menu": z.menu = !z.menu; return zeichnen();
        case "p-minus": case "p-plus":
          z.portionen = b.dataset.a === "p-plus" ? Math.floor(z.portionen) + 1 : Math.max(1, Math.ceil(z.portionen) - 1);
          merken(); zeichnen();
          api(`sitzungen/${sitzung.id}/ereignis`, { method: "POST", body: { typ: "portionen", portionen: z.portionen } }).catch(() => {});
          return;
        case "pause":
          z.pausiert = true; zeichnen();
          sitzung = await api(`sitzungen/${sitzung.id}/ereignis`, { method: "POST", body: { typ: "pause_start" } });
          return;
        case "pause-ende":
          z.pausiert = false;
          sitzung = await api(`sitzungen/${sitzung.id}/ereignis`, { method: "POST", body: { typ: "pause_ende" } });
          return zeichnen();
        case "t-start":
          await timerStarten({ name: s.titel, sekunden: +b.dataset.s, sitzung_id: sitzung.id, rezept_id: r.id, schritt_id: s.id });
          return;
        case "t-pause": return timerAktion(id, "pause");
        case "t-weiter": return timerAktion(id, "fortsetzen");
        case "t-plus": return timerAktion(id, "plus", +b.dataset.s || 60);
        case "t-minus": return timerAktion(id, "minus", 60);
        case "t-stopp": return timerAktion(id, "stopp");
        case "t-ok": return timerAktion(id, "quittieren");
        case "stern": z.bewertung = +b.dataset.w; z.notiz = document.getElementById("notiz")?.value; return zeichnen();
        case "speichern": return beenden(true);
        case "verwerfen": return beenden(false);
        default:
      }
    } catch (e) { hinweis(e.message); }
  }
  app.onclick = klick;

  // Wischen links/rechts
  let startX = null, startY = null;
  app.ontouchstart = (e) => { if (e.touches.length === 1) { startX = e.touches[0].clientX; startY = e.touches[0].clientY; } };
  app.ontouchend = (e) => {
    if (startX === null || z.ende || z.pausiert) return;
    const dx = e.changedTouches[0].clientX - startX, dy = e.changedTouches[0].clientY - startY;
    startX = null;
    if (Math.abs(dx) > 70 && Math.abs(dx) > Math.abs(dy) * 1.5) wechseln(z.index + (dx < 0 ? 1 : -1));
  };
  const tasten = (e) => {
    if (z.ende || e.target.closest("textarea, input")) return;
    if (e.key === "ArrowRight") wechseln(z.index + 1);
    if (e.key === "ArrowLeft") wechseln(z.index - 1);
  };
  document.addEventListener("keydown", tasten);

  // Timer und Uhr aktuell halten, ohne den ganzen Bildschirm ständig neu zu bauen
  let signatur = "";
  const abbestellen = timerAbonnieren((liste) => {
    z.timer = liste;
    if (z.ende) return;
    const neu = liste.map((t) => `${t.id}:${t.status}:${t.quittiert}:${t.rest}`).join("|");
    const uhr = document.getElementById("uhr");
    if (uhr) uhr.textContent = dauerText(Math.round(sitzungsZeit()));
    if (neu !== signatur) { signatur = neu; if (document.getElementById("km")) zeichnen(); }
  });

  function aufraeumen() {
    abbestellen();
    document.removeEventListener("keydown", tasten);
    document.removeEventListener("visibilitychange", sichtbar);
    sperre?.release?.().catch(() => {});
    app.ontouchstart = app.ontouchend = null;
    window.removeEventListener("hashchange", wegnavigiert);
  }
  const wegnavigiert = () => { if (!location.hash.startsWith(`#/kochen/${rid}`)) aufraeumen(); };
  window.addEventListener("hashchange", wegnavigiert);

  zeichnen();
  timerAbfragen();
}
