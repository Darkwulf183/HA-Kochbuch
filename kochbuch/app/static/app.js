// HA-Kochbuch – Frontend. Einfacher Hash-Router, kein Build-Schritt.
import { esc, zutatText, textAufloesen, dauerText, dauerWort, zahlDe } from "./mengen.js";
import { api, hinweis, ICON, einstellungen, einheitText, dauerKurz, timerAbonnieren, timerAbfragen, timerAktion, timerStarten, kopierenOderZeigen, rezeptTeilenFenster, lebensmittelDaten, hilfeKnopf, appInfo, fortschrittStarten, lokaleKiAnzeigen, kiLampe, kostenInfoZeigen, imKochbuch } from "./hilfen.js";
import { naehrwertBlock, ampelBlock, ampelPunkt, nutriBadge, zutatMarke } from "./naehrwerte.js";
import { oeffneErsatz, oeffneMealPrep } from "./anpassen.js";
import { zeigeProfil } from "./profil.js";
import { zeigeGewuerze } from "./gewuerze.js";
import { zeigeHeute } from "./heute.js";
import { zeigeLebensmittel, lebensmittelAnlegen } from "./lebensmittel.js";
import { zeigePapierkorb } from "./papierkorb.js";
import { zeigeHilfe } from "./hilfe.js";
import { zeigeFremdVorschau } from "./fremdimport.js";
import { zeigeKochmodus } from "./kochmodus.js";
import { oeffneEinkauf } from "./einkauf.js";
import { zeigeEinstellungen } from "./einstellungen.js";
import { zeigeWochenplan } from "./wochenplan.js";

let KOCHBUECHER = [];
const kochbuecherLaden = async () => (KOCHBUECHER = await api("kochbuecher").catch(() => []));

const app = document.getElementById("app");
const EINHEITEN = ["", "g", "kg", "ml", "l", "TL", "EL", "Tasse", "fl oz", "oz", "lb", "Prise"];
const PORTIONS_EINHEITEN = ["Personen", "Portionen", "Stück", "Blech", "Glas", "Laib"];

const wartezeit = (r) => r.schritte.reduce((s, x) => s + (x.timer_sekunden || 0), 0);
// Eigenes Foto = lokal gespeichert und ohne Web-Herkunft (bild_quelle).
const istEigenesBild = (r) => !!r.bild && (r.bild.startsWith("api/dateien/") || r.bild.startsWith("data:image/")) && !r.bild_quelle;
const bildDomain = (r) => domainVon(r.bild_quelle || r.quelle_url || "");
// Nur echte Web-Adressen werden ein Link – nie z. B. „javascript:…“ aus einer fremden Rezept-Datei.
const istWebAdresse = (url) => /^https?:\/\//i.test(url || "");
const domainVon = (url) => { try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return ""; } };

// ---------- Router ----------
async function route() {
  const teile = location.hash.replace(/^#\/?/, "").split("/");
  document.body.classList.toggle("im-kochmodus", teile[0] === "kochen");
  window.scrollTo(0, 0);
  app.onclick = null; app.onchange = null; app.onsubmit = null; app.oninput = null;
  try {
    await einstellungen();
    if (["", "rezept", "bearbeiten", "neu", "entwurf", "fremd", "kochbuch"].includes(teile[0])) await kochbuecherLaden();
    // Nicht beim Kochen dazwischenplatzen; dann kommt die Info auf der nächsten Seite
    if (teile[0] !== "kochen") kostenInfoZeigen().catch(() => {});
    if (teile[0] === "kochbuch" && teile[1]) return await zeigeListe(+teile[1]);
    if (teile[0] === "plan") return await zeigeWochenplan(teile[1]);
    if (teile[0] === "rezept" && teile[1]) return await zeigeRezept(+teile[1]);
    if (teile[0] === "kochen" && teile[1]) return await zeigeKochmodus(+teile[1], teile[2] !== undefined ? +teile[2] : undefined);
    if (teile[0] === "bearbeiten" && teile[1]) return zeigeEditor(await api(`rezepte/${teile[1]}`));
    if (teile[0] === "neu") return zeigeEditor(null);
    if (teile[0] === "import") return zeigeImport();
    if (teile[0] === "einstellungen") return await zeigeEinstellungen();
    if (teile[0] === "profil") return await zeigeProfil();
    if (teile[0] === "gewuerze") return await zeigeGewuerze();
    if (teile[0] === "heute") return await zeigeHeute();
    if (teile[0] === "lebensmittel") return await zeigeLebensmittel(teile[1] ? decodeURIComponent(teile[1]) : "");
    if (teile[0] === "papierkorb") return await zeigePapierkorb();
    if (teile[0] === "hilfe") return zeigeHilfe(teile[1] || "");
    if (teile[0] === "fremd") return await zeigeFremdVorschau(KOCHBUECHER);
    if (teile[0] === "neu" && teile[1] === "mischung") return zeigeEditor({ titel: "", beschreibung: "", notizen: "", grund_portionen: 1, portionen_einheit: "Glas", art: "mischung", tags: [], kochbuch_ids: [], zutaten: [], schritte: [], originale: [], bild: null, quelle_url: null });
    if (teile[0] === "datei" && teile[1]) {
      // Doppelklick auf eine .granny-Datei (Windows): vom Startprogramm vorgemerkt
      const d = await api(`import/vorgemerkt/${teile[1]}`);
      return dateiAlsEntwurf(d);
    }
    if (teile[0] === "entwurf") return zeigeEditor(JSON.parse(sessionStorage.getItem("entwurf") || "null"), true);
    return await zeigeListe();
  } catch (e) {
    app.innerHTML = `<a class="zurueck" href="#/">‹ Alle Rezepte</a><p class="fehler">${esc(e.message)}</p>`;
  }
}
window.addEventListener("hashchange", route);

// ---------- Leiste laufender Timer (außerhalb des Kochmodus) ----------
const leiste = document.getElementById("timerleiste");
timerAbonnieren((liste) => {
  const sichtbar = liste.filter((t) => t.status !== "abgelaufen" || !t.quittiert);
  if (location.hash.startsWith("#/kochen") || !sichtbar.length) { leiste.innerHTML = ""; leiste.hidden = true; return; }
  leiste.hidden = false;
  leiste.innerHTML = sichtbar.map((t) => `
    <span class="k-chip ${t.status}">
      ${t.status === "abgelaufen" ? "⏰" : t.status === "pausiert" ? "⏸" : "⏱"} ${esc(t.name)}
      <b>${t.status === "abgelaufen" ? "fertig" : dauerText(t.rest)}</b>
      <button class="mini" data-tid="${t.id}" data-ta="${t.status === "abgelaufen" ? "quittieren" : "stopp"}" aria-label="${t.status === "abgelaufen" ? "OK" : "Timer stoppen"}">✕</button>
    </span>`).join("");
});
leiste.addEventListener("click", (ev) => {
  const b = ev.target.closest("button[data-tid]");
  if (b) timerAktion(+b.dataset.tid, b.dataset.ta).catch((e) => hinweis(e.message));
});

// ---------- Startseite und Kochbuch: Suche, Filter, Kochbücher (Stufe 4/5, neu geordnet in 2.5) ----------
/** Zurück dorthin, wo man das Rezept geöffnet hat: Startseite oder Kochbuch. */
function zurueckZurListe() {
  const k = KOCHBUECHER.find((x) => x.id === +sessionStorage.getItem("offenes-kochbuch"));
  return k ? `<a class="zurueck" href="#/kochbuch/${k.id}">‹ ${esc(k.name)}</a>` : '<a class="zurueck" href="#/">‹ Alle Rezepte</a>';
}

/** Startseite; mit buchId die Rezepte eines Kochbuchs. */
async function zeigeListe(buchId = null) {
  const buch = buchId === null ? null : KOCHBUECHER.find((k) => k.id === buchId);
  if (buchId !== null && !buch) { location.hash = "#/"; return; }
  sessionStorage.setItem("offenes-kochbuch", buch ? buch.id : "");
  app.innerHTML = '<p class="laedt">Lade Rezepte …</p>';
  const [rezepte, migration, e, papierkorb] = await Promise.all([
    api("rezepte").then((l) => (buch ? l.filter((r) => imKochbuch(r, buch, KOCHBUECHER)) : l)),
    api("migration").catch(() => ({})), einstellungen(), api("papierkorb").catch(() => [])]);
  const merkName = `rezeptfilter:${buch ? buch.id : ""}`;
  const filter = JSON.parse(sessionStorage.getItem(merkName) || "{}");
  const z = { q: filter.q || "", kochbuch: filter.kochbuch ?? null, tags: new Set(filter.tags), extra: new Set(filter.extra),
    sort: filter.sort || "name", offen: false, verwalten: false, nachBuch: e.startseite_kochbuecher };
  const profilAktiv = rezepte.some((r) => r.analyse?.profil?.ampel);
  // [Schlüssel, Beschriftung, Symbol, Prüfung] – angeboten wird nur, was es bei den Rezepten gibt
  const EXTRA = [
    ...(profilAktiv ? [["profil", "Passt zu meinem Profil", "profil", (r) => r.analyse?.profil?.ampel === "gruen" && !r.analyse.profil.mag_nicht.length]] : []),
    ["High Protein", "Viel Eiweiß (High Protein)", "hantel", (r) => r.analyse?.auto_tags.includes("High Protein")],
    ["Low Carb", "Wenig Kohlenhydrate (Low Carb)", "aehre", (r) => r.analyse?.auto_tags.includes("Low Carb")],
    ["unter 500 kcal", "Unter 500 kcal", "flamme", (r) => r.analyse?.auto_tags.includes("unter 500 kcal")],
    ["mischung", "Rubs & Gewürzmischungen", "streuer", (r) => r.art === "mischung"],
    ["pruefen", "Zutaten prüfen", "pruefen", (r) => r.zutaten.some((x) => x.pruefen)],
  ].filter(([k, , , f]) => k === "profil" || rezepte.some(f));
  const alleTags = [...new Set(rezepte.flatMap((r) => r.tags))].sort((a, b) => a.localeCompare(b, "de"));
  // Gemerkte Filter, die es inzwischen nicht mehr gibt, würden sonst unsichtbar alles ausblenden
  for (const k of z.extra) if (!EXTRA.some(([x]) => x === k)) z.extra.delete(k);
  for (const t of z.tags) if (!alleTags.includes(t)) z.tags.delete(t);
  const suchtext = (r) => [r.titel, r.beschreibung, ...r.tags, ...r.zutaten.map((x) => x.name)].join(" ").toLowerCase();
  const mitBuchFilter = () => !buch && !z.nachBuch && KOCHBUECHER.length > 1;
  const buchFilter = () => (mitBuchFilter() && KOCHBUECHER.find((k) => k.id === z.kochbuch)) || null;
  const anzahlFilter = () => z.extra.size + z.tags.size + (buchFilter() ? 1 : 0);
  const buecherZeigen = () => !buch && z.nachBuch && !z.q.trim() && !anzahlFilter();

  function treffer() {
    const woerter = z.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const extra = EXTRA.filter(([k]) => z.extra.has(k)), kb = buchFilter();
    let liste = rezepte.filter((r) => (!kb || imKochbuch(r, kb, KOCHBUECHER))
      && [...z.tags].every((t) => r.tags.includes(t)) && woerter.every((w) => suchtext(r).includes(w)) && extra.every(([, , , f]) => f(r)));
    if (z.sort === "neu") liste = [...liste].sort((a, b) => b.erstellt.localeCompare(a.erstellt));
    return liste;
  }

  function buchKacheln() {
    return KOCHBUECHER.map((k) => {
      const drin = rezepte.filter((r) => imKochbuch(r, k, KOCHBUECHER));
      const bilder = drin.filter((r) => r.bild).slice(0, 4);
      return `
      <a class="kachel buch" href="#/kochbuch/${k.id}">
        <div class="buch-bilder n${bilder.length}">${bilder.map((r) => `<img src="${esc(r.bild)}" alt="" loading="lazy" referrerpolicy="no-referrer">`).join("") || ICON.buch}</div>
        <div class="inhalt"><h2>${esc(k.name)}</h2><p>${drin.length} ${drin.length === 1 ? "Rezept" : "Rezepte"}</p></div>
      </a>`;
    }).join("");
  }

  function kacheln() {
    if (buecherZeigen()) return buchKacheln();
    const liste = treffer();
    if (!liste.length) return `<p class="leer">${rezepte.length ? "Nichts gefunden." : "In diesem Kochbuch ist noch kein Rezept. Beim Bearbeiten eines Rezepts kannst du es unter „Einordnen“ hier ankreuzen."}</p>`;
    return liste.map((r) => `
      <a class="kachel" href="#/rezept/${r.id}">
        ${r.bild ? `<img src="${esc(r.bild)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : '<div class="kachel-leer"></div>'}
        <div class="inhalt">
          <h2>${ampelPunkt(r.analyse?.profil?.ampel)}${esc(r.titel)}${r.art === "mischung" ? ' <span class="art-marke">Rub</span>' : ""}</h2>
          <p>Für ${esc(einheitText(r.grund_portionen, r.portionen_einheit))} · ${r.schritte.length} Schritte${r.analyse?.portion?.kcal && r.analyse.abdeckung.zuverlaessig && r.art !== "mischung" ? ` · ${Math.round(r.analyse.portion.kcal)} kcal` : ""}</p>
          ${r.tags.length ? `<p class="tags">${r.tags.map((t) => `<span>#${esc(t)}</span>`).join(" ")}</p>` : ""}
        </div>
      </a>`).join("");
  }

  function merken() {
    sessionStorage.setItem(merkName, JSON.stringify({ q: z.q, kochbuch: z.kochbuch, tags: [...z.tags], extra: [...z.extra], sort: z.sort }));
  }

  const chip = (a, wert, an, symbol, text) => `<button type="button" data-a="${a}" data-w="${esc(wert)}" aria-pressed="${an}" class="${an ? "aktiv" : ""}">${ICON[symbol]}<span>${esc(text)}</span></button>`;

  function filterKasten() {
    return `<div class="block filter-kasten" id="filter-kasten">
        ${EXTRA.length ? `<h2>Eigenschaften</h2><div class="filter-chips">${EXTRA.map(([k, n, s]) => chip("extra", k, z.extra.has(k), s, n)).join("")}</div>` : ""}
        ${mitBuchFilter() ? `<h2>Kochbuch</h2><div class="filter-chips">${KOCHBUECHER.map((k) => chip("kb", k.id, z.kochbuch === k.id, "buch", k.name)).join("")}</div>` : ""}
        ${alleTags.length ? `<h2>Schlagwörter</h2><div class="filter-chips">${alleTags.map((t) => chip("tag", t, z.tags.has(t), "schlagwort", t)).join("")}</div>` : ""}
        ${EXTRA.length || mitBuchFilter() || alleTags.length ? "" : '<p class="feldhinweis">Noch gibt es nichts zu filtern. Schlagwörter vergibst du beim Bearbeiten eines Rezepts.</p>'}
        <div class="knopfzeile"><button type="button" class="haupt klein" data-a="filter">Fertig</button>${anzahlFilter() ? '<button type="button" class="klein" data-a="filter-leer">Alle Filter löschen</button>' : ""}</div>
      </div>`;
  }

  /** Bei geschlossenem Filter: was gerade eingestellt ist, einzeln zum Wegtippen. */
  function aktiveFilter() {
    if (z.offen || !anzahlFilter()) return "";
    const weg = (a, wert, symbol, text) => `<button type="button" class="aktiv" data-a="${a}" data-w="${esc(wert)}" aria-label="Filter ${esc(text)} entfernen">${ICON[symbol]}<span>${esc(text)}</span>${ICON.x}</button>`;
    const kb = buchFilter();
    return `<div class="filter-chips">${EXTRA.filter(([k]) => z.extra.has(k)).map(([k, n, s]) => weg("extra", k, s, n)).join("")}${kb ? weg("kb", kb.id, "buch", kb.name) : ""}${[...z.tags].map((t) => weg("tag", t, "schlagwort", t)).join("")}</div>`;
  }

  function filterLeiste() {
    if (!rezepte.length && buch) return "";
    const n = anzahlFilter();
    return `
      <div class="filter">
        <input class="suche" id="suche" type="search" placeholder="${buch ? "In diesem Kochbuch suchen" : "Alle Rezepte durchsuchen: Titel, Zutat, Schlagwort"}" aria-label="${buch ? "In diesem Kochbuch suchen" : "Alle Rezepte durchsuchen"}" value="${esc(z.q)}">
        <button type="button" data-a="filter" class="filter-knopf ${n ? "aktiv" : ""}" aria-expanded="${z.offen}" aria-controls="filter-kasten">${ICON.filter}<span>Filter${n ? ` (${n})` : ""}</span></button>
        <select id="sort" aria-label="Sortierung"><option value="name">A–Z</option><option value="neu" ${z.sort === "neu" ? "selected" : ""}>Neueste zuerst</option></select>
      </div>
      ${z.offen ? filterKasten() : aktiveFilter()}
      ${buch ? "" : `<div class="buch-zeile">
        <label class="check"><input type="checkbox" id="nach-buch" ${z.nachBuch ? "checked" : ""}> Kochbücher anzeigen</label>
        <button type="button" data-a="verwalten" class="textknopf" aria-expanded="${z.verwalten}">Kochbücher bearbeiten</button>
      </div>`}
      ${z.verwalten ? `<div class="block kb-verwalten">
        <h2>Kochbücher</h2>
        ${KOCHBUECHER.map((k) => `<div class="zeile"><input data-kb="${k.id}" value="${esc(k.name)}" maxlength="80" aria-label="Name des Kochbuchs">${k.standard ? '<span class="feldhinweis">immer da</span>' : `<button type="button" data-a="kb-weg" data-id="${k.id}" class="gefahr klein">Löschen</button>`}</div>`).join("")}
        <div class="zeile"><input id="kb-neu" maxlength="80" placeholder="Neues Kochbuch, z. B. Omas Rezepte" aria-label="Name des neuen Kochbuchs"><button type="button" data-a="kb-neu" class="haupt klein">Anlegen</button></div>
        <p class="feldhinweis">Zum Umbenennen einfach den Namen ändern. In „${esc(KOCHBUECHER.find((k) => k.standard)?.name)}“ liegen alle Rezepte, die in keinem anderen Kochbuch sind. Beim Bearbeiten eines Rezepts wählst du unter „Einordnen“ ein oder mehrere Kochbücher. Löschst du ein Kochbuch, bleiben die Rezepte erhalten.</p>
        <button type="button" data-a="verwalten" class="klein">Fertig</button>
      </div>` : ""}`;
  }

  function migrationsHinweis() {
    const b = migration?.bericht;
    if (!b || migration.gesehen) return "";
    return `<div class="block migration">
      <h2>Update auf Version 2.0</h2>
      <p>Deine ${b.rezepte} Rezepte wurden auf die neue Zutaten-Datenbank umgestellt – dadurch gibt es jetzt Kalorien, Nährwerte, die Profil-Ampel und eine Einkaufsliste nach Abteilungen.
      ${b.zu_pruefen ? `<b>${b.zu_pruefen} Zutaten</b> konnte die App nicht sicher zuordnen. Bitte kurz prüfen (im Editor gelb markiert):` : "Alle Zutaten wurden sicher zugeordnet."}</p>
      ${b.rezepte_pruefen.length ? `<ul>${b.rezepte_pruefen.slice(0, 12).map((x) => `<li><a href="#/bearbeiten/${x.id}">${esc(x.titel)}</a> <span class="feldhinweis">${x.anzahl} ${x.anzahl === 1 ? "Zutat" : "Zutaten"}</span></li>`).join("")}${b.rezepte_pruefen.length > 12 ? `<li>… und ${b.rezepte_pruefen.length - 12} weitere (Filter „Zutaten prüfen“)</li>` : ""}</ul>` : ""}
      ${b.sicherung ? `<p class="feldhinweis">Vor der Umstellung wurde automatisch eine Sicherung angelegt: <a href="api/sicherungen/${esc(b.sicherung)}" download>${esc(b.sicherung)}</a></p>` : ""}
      <div class="knopfzeile"><button class="haupt klein" data-a="migration-ok">Verstanden</button><a class="knopf klein" href="#/hilfe/neu-in-2">Was ist neu?</a></div>
    </div>`;
  }


  function kopf() {
    if (buch) return `
      <a class="zurueck" href="#/">‹ Startseite</a>
      <div class="kopf"><h1>${esc(buch.name)}</h1><div class="aktionen">${hilfeKnopf("kochbuecher")}</div></div>`;
    return `
      <div class="kopf">
        <h1>Granny's Kitchen Box</h1>
        <div class="aktionen">
          ${hilfeKnopf()}
          <a class="knopf symbol" href="#/einstellungen" title="Einstellungen" aria-label="Einstellungen">${ICON.zahnrad}</a>
          <a class="knopf" href="#/heute">Was koche ich heute?</a>
          <a class="knopf" href="#/plan">Wochenplan</a>
          <a class="knopf" href="#/import">Importieren</a>
          <a class="knopf haupt" href="#/neu">+ Neues Rezept</a>
        </div>
      </div>
      <nav class="unternav"><a href="#/profil">Mein Profil${e.profil && (e.profil.allergien.length || e.profil.gluten || e.profil.laktose || e.profil.histamin || e.profil.mag_nicht.length || e.profil.ziel_kcal) ? " ✓" : ""}</a><a href="#/gewuerze">Gewürzschrank & Rubs</a><a href="#/lebensmittel">Lebensmittel</a><a href="#/papierkorb">${ICON.papierkorb}Papierkorb${papierkorb.length ? ` (${papierkorb.length})` : ""}</a></nav>
      ${migrationsHinweis()}`;
  }

  function zeichnen() {
    app.innerHTML = `
      ${kopf()}
      ${rezepte.length || buch || KOCHBUECHER.length > 1 ? "" : '<p class="leer">Noch keine Rezepte. Leg eins an oder importiere es aus einem Link oder Foto.</p>'}
      ${filterLeiste()}
      <div class="liste" id="liste">${rezepte.length || buch || buecherZeigen() ? kacheln() : ""}</div>`;
  }
  const listeNeu = () => { merken(); document.getElementById("liste").innerHTML = kacheln(); };

  app.oninput = (ev) => { if (ev.target.id === "suche") { z.q = ev.target.value; listeNeu(); } };
  app.onchange = async (ev) => {
    if (ev.target.id === "sort") { z.sort = ev.target.value; listeNeu(); }
    if (ev.target.id === "nach-buch") {
      z.nachBuch = ev.target.checked;
      zeichnen();
      document.getElementById("nach-buch").focus();
      try { await api("einstellungen", { method: "PUT", body: { startseite_kochbuecher: z.nachBuch } }); await einstellungen(true); }
      catch (err) { hinweis(err.message); }
    }
    if (ev.target.dataset.kb) {
      const k = KOCHBUECHER.find((x) => x.id === +ev.target.dataset.kb), name = ev.target.value.trim();
      if (!name) { ev.target.value = k.name; return hinweis("Ein Kochbuch braucht einen Namen"); }
      try {
        await api(`kochbuecher/${k.id}`, { method: "PUT", body: { name, beschreibung: k.beschreibung } });
        await kochbuecherLaden();
        hinweis("Umbenannt");
        // nur die Kacheln: Ein Neuzeichnen würde den Klick auf „Anlegen“ oder „Fertig“ verschlucken
        if (document.getElementById("liste")) document.getElementById("liste").innerHTML = kacheln();
      } catch (err) { ev.target.value = k.name; hinweis(err.message); }
    }
  };
  app.onclick = async (ev) => {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    const w = b.dataset.w;
    const umschalten = (menge) => { if (!menge.delete(w)) menge.add(w); };
    try {
      switch (b.dataset.a) {
        case "filter": z.offen = !z.offen; break;
        case "filter-leer": z.extra.clear(); z.tags.clear(); z.kochbuch = null; break;
        case "kb": z.kochbuch = z.kochbuch === +w ? null : +w; break;
        case "tag": umschalten(z.tags); break;
        case "extra": umschalten(z.extra); break;
        case "migration-ok": await api("migration/gesehen", { method: "POST" }); migration.gesehen = true; break;
        case "verwalten": z.verwalten = !z.verwalten; break;
        case "kb-neu": {
          const name = document.getElementById("kb-neu").value.trim();
          if (!name) return;
          await api("kochbuecher", { method: "POST", body: { name } });
          await kochbuecherLaden();
          break;
        }
        case "kb-weg": {
          if (b.dataset.sicher !== "1") { b.dataset.sicher = "1"; b.textContent = "Wirklich löschen?"; return; }
          const id = +b.dataset.id;
          await api(`kochbuecher/${id}`, { method: "DELETE" });
          for (const r of rezepte) r.kochbuch_ids = r.kochbuch_ids.filter((i) => i !== id);
          if (z.kochbuch === id) z.kochbuch = null;
          await kochbuecherLaden();
          break;
        }
        default: return;
      }
    } catch (err) { return hinweis(err.message); }
    merken();
    zeichnen();
    // Tastatur: nach dem Neuzeichnen auf demselben Knopf bleiben
    [...app.querySelectorAll(`button[data-a="${b.dataset.a}"]`)].find((x) => x.dataset.w === w)?.focus({ preventScroll: true });
  };
  zeichnen();
}

// ---------- Rezept-Übersicht (Abschnitt 4.1, Vorbild Bild 4) ----------
async function zeigeRezept(id) {
  const [r, statistik, sitzungen, e] = await Promise.all([api(`rezepte/${id}`), api(`rezepte/${id}/statistik`), api(`rezepte/${id}/sitzungen`), einstellungen()]);
  const original = r.variante_von ? await api(`rezepte/${r.variante_von}`).catch(() => null) : null;
  let wuerzen = null; // Würztipps und Gewürzersatz (lädt nach)
  api(`rezepte/${id}/gewuerze`).then((w) => { wuerzen = w; const el = document.getElementById("wuerzen"); if (el) el.outerHTML = wuerzBlock(); }).catch(() => {});
  const zustand = {
    portionen: r.zuletzt_gewaehlte_portionen || r.grund_portionen,
    system: localStorage.getItem("einheiten") || "metrisch",
    abgehakt: new Set(),
  };
  const laufend = localStorage.getItem(`kochsitzung:${r.id}`);

  function statistikZeile() {
    if (!statistik.anzahl) return "";
    const anders = statistik.portionen.length === 1 && statistik.portionen[0] !== zustand.portionen
      ? ` · gemessen bei ${zahlDe(statistik.portionen[0])} ${esc(r.portionen_einheit)}` : "";
    return `<div class="statistik">
        <span>Bei dir: <b>ø ${dauerKurz(statistik.durchschnitt)}</b> (${statistik.anzahl}× gekocht)${anders}</span>
        <span class="feldhinweis">aktiv ${dauerKurz(statistik.aktiv_durchschnitt)} · Warten ${dauerKurz(statistik.warte_durchschnitt)} · zuletzt ${dauerKurz(statistik.zuletzt)} · schnellste ${dauerKurz(statistik.schnellste)} · langsamste ${dauerKurz(statistik.langsamste)}</span>
      </div>`;
  }

  function zeichnen() {
    const faktor = zustand.portionen / r.grund_portionen;
    const anders = zustand.portionen !== r.grund_portionen;
    const domain = r.quelle_url ? domainVon(r.quelle_url) : "";
    const warten = wartezeit(r);
    const bildNachweis = r.bild ? (istEigenesBild(r) ? "Foto: eigenes Bild" : bildDomain(r) ? `Bild: ${bildDomain(r)}` : "") : "";
    app.innerHTML = `
      ${zurueckZurListe()}
      ${laufend ? `<a class="weiterkochen" href="#/kochen/${r.id}">Du kochst das gerade – zurück zum Kochmodus ›</a>` : ""}
      <article class="karte druck-rezept">
        ${r.bild ? `<div class="titelbild"><img src="${esc(r.bild)}" alt="${esc(r.titel)}" referrerpolicy="no-referrer">${bildNachweis && !istEigenesBild(r) ? `<div class="domain">${esc(bildNachweis.replace(/^Bild: |^Foto: /, ""))}</div>` : ""}</div>` : ""}
        <div class="koerper">
          <h1>${esc(r.titel)}</h1>
          ${r.beschreibung ? `<p class="beschreibung">${esc(r.beschreibung)}</p>` : ""}
          <div class="infozeile">Für ${esc(einheitText(zustand.portionen, r.portionen_einheit))} · ${r.schritte.length} Schritte${warten ? ` · Rezept: ca. ${dauerKurz(warten)} Wartezeit` : ""}${anders ? ` <span class="nur-druck">(Grundrezept: ${esc(einheitText(r.grund_portionen, r.portionen_einheit))})</span>` : ""}</div>
          ${statistikZeile()}
          ${original ? `<p class="feldhinweis variante">Variante von <a href="#/rezept/${original.id}">${esc(original.titel)}</a></p>` : ""}
          ${ampelBlock(r.analyse)}
          ${KOCHBUECHER.length || r.tags.length ? `<div class="einordnung nicht-drucken">${KOCHBUECHER.filter((k) => imKochbuch(r, k, KOCHBUECHER)).map((k) => `<a class="kb" href="#/kochbuch/${k.id}">${esc(k.name)}</a>`).join("")}${r.tags.map((t) => `<span>#${esc(t)}</span>`).join("")}</div>` : ""}
          ${zustand.planen ? `<form class="plan-form nicht-drucken" id="planen">
              <div class="zeile"><input type="date" name="datum" required value="${new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10)}">
              <select name="mahlzeit"><option>Frühstück</option><option>Mittagessen</option><option selected>Abendessen</option></select>
              <span class="feldhinweis">für ${zahlDe(zustand.portionen)} ${esc(r.portionen_einheit)}</span></div>
              <div class="zeile"><button class="haupt klein">In den Wochenplan</button><button type="button" class="klein" data-a="planen">Abbrechen</button></div>
            </form>` : ""}

          <div class="aktionszeile">
            <div>
              <div class="regler">
                <button data-a="minus" aria-label="Weniger" ${zustand.portionen <= 1 ? "disabled" : ""}>−</button>
                <span class="zahl">${zahlDe(zustand.portionen)}</span>
                <button data-a="plus" aria-label="Mehr">+</button>
                <span>${esc(r.portionen_einheit)}</span>
              </div>
              ${anders ? `<div class="regler-info">Grundrezept: ${esc(einheitText(r.grund_portionen, r.portionen_einheit))}<button data-a="reset">zurücksetzen</button></div>` : ""}
            </div>
            <div class="rechts">
              <div class="umschalter" role="group" aria-label="Einheiten">
                <button data-sys="metrisch" class="${zustand.system === "metrisch" ? "aktiv" : ""}">metrisch</button>
                <button data-sys="us" class="${zustand.system === "us" ? "aktiv" : ""}">US</button>
              </div>
              <a class="knopf symbol" href="#/bearbeiten/${r.id}" title="Bearbeiten" aria-label="Bearbeiten">${ICON.stift}</a>
              <button class="symbol" data-a="teilen" title="Teilen" aria-label="Teilen">${ICON.teilen}</button>
              <button class="symbol" data-a="drucken" title="Drucken" aria-label="Drucken">${ICON.drucken}</button>
              <button class="symbol" data-a="kopieren" title="Als Text kopieren" aria-label="Als Text kopieren">${ICON.kopieren}</button>
              <button class="klein" data-a="einkaufen">${ICON.korb} Einkaufen</button>
              <button class="klein" data-a="planen">Planen</button>
              ${r.art !== "mischung" ? '<button class="klein" data-a="mealprep" title="Mehrere Portionen vorkochen und auf Tage verteilen">Meal-Prep</button>' : ""}
              <a class="knopf haupt klein" href="#/kochen/${r.id}">Mit dem Kochen beginnen</a>
            </div>
          </div>

          <div class="druck-spalten">
            <section>
              <h2 class="abschnitt">Zutaten</h2>
              <ul class="zutaten">
                ${r.zutaten.map((z) => {
                  const t = zutatText(z, faktor, zustand.system);
                  const klassen = [/optional/i.test(z.name) ? "optional" : "", zustand.abgehakt.has(z.id) ? "abgehakt" : ""].join(" ");
                  return `<li class="${klassen}"><label><input type="checkbox" data-z="${esc(z.id)}" ${zustand.abgehakt.has(z.id) ? "checked" : ""}><span>${t.menge ? `<b>${esc(t.menge)}</b> ` : ""}${esc(t.name)}${zutatMarke(r.analyse, z.name)}</span></label>${z.rezept_id ? ` <a class="rub-link nicht-drucken" href="#/rezept/${z.rezept_id}">Mischung ansehen ›</a>` : ""}</li>`;
                }).join("")}
              </ul>
            </section>
            <section>
              <h2 class="abschnitt">Schritte</h2>
              <ol class="schritte">
                ${r.schritte.map((s, i) => `
                  <li>
                    <span class="nr">${i + 1}</span>
                    <div><span class="titel">${esc(s.titel)}:</span> ${textAufloesen(s.text, r.zutaten, faktor, zustand.system)}${
                      s.timer_sekunden ? ` <button class="chip" data-a="timer" data-i="${i}" title="Timer ${esc(dauerWort(s.timer_sekunden))} starten">▶ ${dauerText(s.timer_sekunden)}</button>` : ""}</div>
                  </li>`).join("")}
              </ol>
            </section>
          </div>

          ${naehrwertBlock(r, r.analyse, zustand.portionen, e)}
          ${wuerzBlock()}
          ${r.notizen ? `<section class="notizen"><h3>Notizen</h3><p>${esc(r.notizen)}</p></section>` : ""}
          ${r.originale?.length ? `<section class="originale nicht-drucken"><h3>Original</h3><div>${r.originale.map((n) => n.endsWith(".pdf")
            ? `<a class="knopf klein" href="api/dateien/${esc(n)}" target="_blank" rel="noopener">PDF öffnen</a>`
            : `<a href="api/dateien/${esc(n)}" target="_blank" rel="noopener"><img src="api/dateien/${esc(n)}" alt="Originalfoto"></a>`).join("")}</div></section>` : ""}
          <div class="quelle"><a class="nicht-drucken" href="api/rezepte/${r.id}/export" download>Rezept-Datei speichern</a>${r.quelle_url ? `Quelle: ${istWebAdresse(r.quelle_url) ? `<a href="${esc(r.quelle_url)}" target="_blank" rel="noopener">${esc(domain)}</a>` : esc(r.quelle_url)}` : ""}${bildNachweis && r.quelle_url && !istEigenesBild(r) && bildDomain(r) === domain ? "" : bildNachweis ? `<span class="nur-druck">${esc(bildNachweis)}</span>` : ""}</div>
        </div>
      </article>
      ${sitzungen.length ? `
        <details class="verlauf nicht-drucken"><summary>Gekocht: ${sitzungen.length}×</summary>
          <ul>${sitzungen.map((s) => `<li>
            <span>${new Date(s.start * 1000).toLocaleDateString("de-DE")} · ${zahlDe(s.portionen)} ${esc(r.portionen_einheit)} · <b>${dauerKurz(s.auswertung?.gesamt_sekunden)}</b>
            ${s.bewertung ? ` · ${"★".repeat(s.bewertung)}` : ""}${s.notiz ? ` · „${esc(s.notiz)}“` : ""}</span>
            <button class="klein" data-a="sitzung-weg" data-sid="${s.id}">löschen</button></li>`).join("")}</ul>
        </details>` : ""}`;
  }

  function wuerzBlock() {
    if (!wuerzen) return '<div id="wuerzen"></div>';
    const w = wuerzen;
    const teile = [];
    if (w.mischung) {
      teile.push(`<p>${w.mischung.mischbar ? "✓ Diese Mischung kannst du aus deinem Gewürzschrank mischen." : `Für diese Mischung fehlt dir: <b>${esc(w.mischung.fehlt.join(", "))}</b>`} <a href="#/gewuerze">Gewürzschrank</a></p>`);
    }
    if (w.empfehlung) {
      teile.push(`<p><b>Passt gut zu ${esc(w.empfehlung.gruppe_name)}:</b> ${w.empfehlung.gewuerze.map((g) => `<span class="gewuerz-chip ${g.im_rezept ? "drin" : ""} ${g.im_schrank ? "da" : ""}" title="${g.im_rezept ? "schon im Rezept" : g.im_schrank ? "hast du im Schrank" : ""}">${esc(g.name)}${g.im_rezept ? " ✓" : ""}</span>`).join(" ")}</p>`);
    }
    for (const x of w.ersatz) {
      teile.push(`<p class="gewuerz-ersatz">Statt ${esc(x.ersetzt.join(", "))} kannst du ${x.menge_tl ? `ca. <b>${zahlDe(x.menge_tl)} TL</b> ` : ""}<a href="#/rezept/${x.mischung_id}">${esc(x.mischung)}</a> nehmen${x.weiterhin.length ? ` – zusätzlich weiter: ${esc(x.weiterhin.join(", "))}` : ""}${x.zusaetzlich.length ? `. Bringt außerdem ${esc(x.zusaetzlich.join(", "))} mit` : ""}.</p>`);
    }
    for (const m of w.selbst_mischen) {
      if (m.im_schrank) continue;
      teile.push(`<p class="gewuerz-ersatz">„${esc(m.mischung)}“ nicht da? Selbst mischen (für die Grundmenge): ${m.gewuerze.map((g) => `${g.menge_tl ? zahlDe(g.menge_tl) + " TL " : ""}${esc(g.name)}${g.im_schrank ? "" : " (fehlt)"}`).join(", ")}.</p>`);
    }
    if (!teile.length) return '<div id="wuerzen"></div>';
    return `<section class="wuerzen nicht-drucken" id="wuerzen"><h2 class="abschnitt">Würzen</h2>${teile.join("")}</section>`;
  }

  function alsText() {
    const faktor = zustand.portionen / r.grund_portionen;
    const div = document.createElement("div");
    const zeilen = [r.titel, `Für ${einheitText(zustand.portionen, r.portionen_einheit)}`, "", "Zutaten:"];
    r.zutaten.forEach((z) => { const t = zutatText(z, faktor, zustand.system); zeilen.push(`- ${t.menge ? t.menge + " " : ""}${t.name}`); });
    zeilen.push("", "Schritte:");
    r.schritte.forEach((s, i) => { div.innerHTML = textAufloesen(s.text, r.zutaten, faktor, zustand.system); zeilen.push(`${i + 1}. ${s.titel}: ${div.textContent}`); });
    if (r.notizen) zeilen.push("", r.notizen);
    if (r.quelle_url) zeilen.push("", `Quelle: ${r.quelle_url}`);
    return zeilen.join("\n");
  }

  const merken = () => api(`rezepte/${r.id}/portionen-merken?portionen=${zustand.portionen}`, { method: "POST" }).catch(() => {});

  app.onclick = async (ev) => {
    const cb = ev.target.closest("input[data-z]");
    if (cb) { cb.checked ? zustand.abgehakt.add(cb.dataset.z) : zustand.abgehakt.delete(cb.dataset.z); cb.closest("li").classList.toggle("abgehakt", cb.checked); return; }
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.sys) { zustand.system = b.dataset.sys; localStorage.setItem("einheiten", zustand.system); return zeichnen(); }
    switch (b.dataset.a) {
      case "minus": zustand.portionen = Math.max(1, Math.ceil(zustand.portionen) - 1); break;
      case "plus": zustand.portionen = Math.floor(zustand.portionen) + 1; break;
      case "reset": zustand.portionen = r.grund_portionen; break;
      case "drucken": return window.print();
      case "kopieren":
        await kopierenOderZeigen(r.titel, alsText(), "Rezept kopiert");
        return;
      case "teilen":
        rezeptTeilenFenster(r, alsText());
        return;
        return;
      case "planen": zustand.planen = !zustand.planen; return zeichnen();
      case "einkaufen":
        return oeffneEinkauf(r, (p) => { zustand.portionen = p; r.zuletzt_gewaehlte_portionen = p; zeichnen(); });
      case "ersatz": return oeffneErsatz(r);
      case "mealprep": return oeffneMealPrep(r, zustand.portionen);
      case "ziel-portion": zustand.portionen = +b.dataset.p; break;
      case "timer": {
        const s = r.schritte[+b.dataset.i];
        try { await timerStarten({ name: s.titel, sekunden: s.timer_sekunden, rezept_id: r.id, schritt_id: s.id }); hinweis(`Timer „${s.titel}“ läuft`); }
        catch (e) { hinweis(e.message); }
        return;
      }
      case "sitzung-weg":
        await api(`sitzungen/${b.dataset.sid}`, { method: "DELETE" });
        return zeigeRezept(r.id);
      default: return;
    }
    zeichnen();
    merken();
  };
  app.onsubmit = async (ev) => {
    if (ev.target.id !== "planen") return;
    ev.preventDefault();
    const f = ev.target;
    try {
      await api("plan", { method: "POST", body: { datum: f.datum.value, mahlzeit: f.mahlzeit.value, rezept_id: r.id, portionen: zustand.portionen } });
      zustand.planen = false;
      zeichnen();
      hinweis(`Eingeplant: ${new Date(f.datum.value + "T12:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" })}`);
    } catch (err) { hinweis(err.message); }
  };
  zeichnen();
}

// ---------- Import (Link und KI, Abschnitt 4.0 „Beim Import“) ----------
function zeigeImport() {
  const dateien = [];
  app.innerHTML = `
    <a class="zurueck" href="#/">‹ Alle Rezepte</a>
    <div class="kopf"><h1>Importieren</h1><div class="aktionen">${hilfeKnopf("import")}</div></div>
    <div id="ki-lampe"></div>
    <div class="import-raster">
      <form id="ki" class="block">
        <h2>Foto, Handschrift oder PDF</h2>
        <p class="feldhinweis">Omas Rezeptkarte, eine Kochbuchseite, eine HelloFresh-Karte oder ein Screenshot. Mehrere Bilder gehören zu einem Rezept (z. B. Vorder- und Rückseite).</p>
        <label class="datei-wahl knopf">Fotos oder PDF wählen
          <input id="dateien" type="file" accept="image/*,application/pdf" multiple hidden>
        </label>
        <div id="vorschau" class="vorschau-bilder"></div>
        <label>Hinweis an die KI (optional) <input name="wunsch" placeholder="z. B. nimm die Spalte für 2 Personen"></label>
        <label class="check"><input type="checkbox" name="mischung"> Das ist eine Gewürzmischung / ein Rub (auch Etikett oder Zutatenliste einer Packung)</label>
        <div class="knopfzeile"><button class="haupt" id="ki-los" disabled>Mit KI auslesen</button>
          <button type="button" id="ocr-los" disabled hidden>Ohne KI lesen (Texterkennung)</button></div>
        <p class="feldhinweis" id="ocr-hinweis" hidden>Ohne KI: Die Texterkennung liest <b>gedruckten</b> Text (Kochbuchseite, Ausdruck, PDF) und sucht darin Zutaten und Zubereitung. Handschrift kann sie kaum lesen – dafür braucht es die KI. Das Ergebnis bitte immer prüfen.</p>
        <div id="lokale-ki-status"></div>
        <p id="ki-status"></p>
      </form>
      <div class="block import-rest">
        <h2>Link, Rezept-Datei oder andere App</h2>
        <form id="link">
          <label>Link zum Rezept <input name="url" type="url" required placeholder="https://…"></label>
          <p class="feldhinweis">Geht mit den meisten Rezeptseiten und mit <b>YouTube-Videos</b>.</p>
          <p class="feldhinweis" id="yt-hinweis" hidden></p>
          <label class="check" id="yt-ki" hidden><input type="checkbox" name="ki" checked> YouTube: auch das Gesprochene mit KI auslesen (sonst nur die Videobeschreibung)</label>
          <div><button class="haupt">Rezept laden</button></div>
          <p id="link-status"></p>
        </form>
        <div class="oder"><span>oder</span></div>
        <label class="knopf datei-wahl">Datei wählen<input type="file" id="importdatei" accept=".granny,.json,.zip,.csv,.html,.htm,.paprikarecipes,.paprikarecipe,application/json,application/zip,text/csv,application/octet-stream" hidden></label>
        <p class="feldhinweis">Geteilte Rezept-Datei (<b>.granny</b>) oder Export aus <b>Mealie</b>, <b>Paprika</b>, <b>Tandoor</b>, <b>Nextcloud Cookbook</b>, <b>Copy Me That</b> oder <b>Plan to Eat</b>. Die App erkennt selbst, was es ist. <a href="#/hilfe/fremd">So bekommst du die Export-Datei</a></p>
        <p id="datei-status"></p>
      </div>
    </div>
    <p class="ohne-ki" id="ohne-ki" hidden></p>`;
  kiLampe(document.getElementById("ki-lampe"), document.getElementById("ohne-ki"));

  const vorschau = () => {
    document.getElementById("vorschau").innerHTML = dateien.map((d, i) => `
      <figure>${d.type === "application/pdf" ? '<div class="pdf">PDF</div>' : `<img src="${URL.createObjectURL(d)}" alt="">`}
        <figcaption>${esc(d.name)}</figcaption><button type="button" class="mini" data-weg="${i}" aria-label="Entfernen">✕</button></figure>`).join("");
    document.getElementById("ki-los").disabled = !dateien.length;
    document.getElementById("ocr-los").disabled = !dateien.length;
  };
  // Ein Knopf für alle Dateien: eigene Rezept-Datei direkt öffnen, alles andere
  // (auch JSON aus Mealie) erkennt der Server.
  document.getElementById("importdatei").onchange = async (ev) => {
    const datei = ev.target.files[0];
    ev.target.value = "";
    if (!datei) return;
    const status = document.getElementById("datei-status");
    status.className = "laedt"; status.textContent = "Lese die Datei …";
    try {
      if (/\.(granny|json)$/i.test(datei.name)) {
        let d = null;
        try { d = JSON.parse(await datei.text()); } catch { /* unten gemeldet */ }
        if (istRezeptDatei(d)) return dateiAlsEntwurf(d);
        if (!d || /\.granny$/i.test(datei.name)) throw new Error("Das ist keine gültige Rezept-Datei.");
      }
      const form = new FormData();
      form.append("datei", datei, datei.name);
      const erg = await api("import/fremd", { method: "POST", body: form });
      sessionStorage.setItem("fremdimport", JSON.stringify(erg));
      location.hash = "#/fremd";
    } catch (e) { status.className = "fehler"; status.textContent = e.message; }
  };
  document.getElementById("dateien").onchange = (ev) => { dateien.push(...ev.target.files); ev.target.value = ""; vorschau(); };
  document.getElementById("vorschau").onclick = (ev) => { const b = ev.target.closest("[data-weg]"); if (b) { dateien.splice(+b.dataset.weg, 1); vorschau(); } };

  // Foto/PDF auslesen – mit KI oder per Texterkennung, beides mit Fortschrittsanzeige (2.2)
  const dateiImport = async (pfad, mitKi) => {
    const status = document.getElementById("ki-status");
    const knoepfe = [document.getElementById("ki-los"), document.getElementById("ocr-los")];
    knoepfe.forEach((k) => { k.disabled = true; });
    const f = document.getElementById("ki");
    const fs = fortschrittStarten(status, dateien.length > 1 ? "Dateien werden hochgeladen" : "Datei wird hochgeladen");
    const form = new FormData();
    dateien.forEach((d) => form.append("dateien", d, d.name));
    if (mitKi) {
      form.append("wunsch", f.wunsch.value);
      form.append("mischung", f.mischung.checked ? "true" : "false");
    }
    form.append("vorgang", fs.vorgang);
    try {
      const entwurf = await api(pfad, { method: "POST", body: form });
      fs.stopp();
      sessionStorage.setItem("entwurf", JSON.stringify(entwurf));
      location.hash = "#/entwurf";
    } catch (e) {
      fs.stopp();
      status.className = "fehler";
      status.innerHTML = `${esc(e.message)}${/Einstellungen|API-Key|KI-Dienst/.test(e.message) ? ' <a href="#/einstellungen">Zu den Einstellungen</a>' : ""}`;
      knoepfe.forEach((k) => { k.disabled = !dateien.length; });
    }
  };
  document.getElementById("ki").onsubmit = (ev) => { ev.preventDefault(); dateiImport("import/ki", true); };
  document.getElementById("ocr-los").onclick = () => dateiImport("import/texterkennung", false);
  appInfo(true).then((info) => {
    if (!document.getElementById("ocr-los")) return; // Seite schon verlassen
    // Texterkennung anbieten, wenn installiert – ohne KI auch für PDFs mit echtem Text
    const zeigen = info.texterkennung || !info.ki;
    document.getElementById("ocr-los").hidden = !zeigen;
    document.getElementById("ocr-hinweis").hidden = !zeigen;
  });
  lokaleKiAnzeigen(document.getElementById("lokale-ki-status"));

  // YouTube (2.1): ohne KI nur die Beschreibung, mit KI auch das Gesprochene
  const linkForm = document.getElementById("link");
  appInfo().then((info) => {
    const ytHinweis = document.getElementById("yt-hinweis");
    const ytKi = document.getElementById("yt-ki");
    const pruefen = () => {
      const yt = istYoutube(linkForm.url.value);
      ytKi.hidden = !(yt && info.ki);
      ytHinweis.hidden = !(yt && !info.ki);
      ytHinweis.innerHTML = 'YouTube ohne KI: Übernommen wird nur ein Rezept, das in der Videobeschreibung steht. Mit einem KI-Dienst (<a href="#/einstellungen">Einstellungen</a>) liest die App auch das Gesprochene aus.';
    };
    linkForm.url.addEventListener("input", pruefen);
    pruefen();
  });

  document.getElementById("link").onsubmit = async (ev) => {
    ev.preventDefault();
    const status = document.getElementById("link-status");
    const knopf = ev.target.querySelector("button");
    knopf.disabled = true;
    const youtube = istYoutube(ev.target.url.value);
    const fs = youtube ? fortschrittStarten(status, "Link wird geprüft") : null;
    if (!youtube) { status.className = "laedt"; status.textContent = "Lade und lese das Rezept aus …"; }
    try {
      const body = { url: ev.target.url.value };
      if (youtube) { body.ki = ev.target.ki.checked && !document.getElementById("yt-ki").hidden; body.vorgang = fs.vorgang; }
      const entwurf = await api("import/link", { method: "POST", body });
      fs?.stopp();
      sessionStorage.setItem("entwurf", JSON.stringify(entwurf));
      location.hash = "#/entwurf";
    } catch (e) {
      fs?.stopp();
      status.className = "fehler";
      status.textContent = e.message;
      knopf.disabled = false;
    }
  };
}

function istYoutube(url) {
  return /^(https?:\/\/)?((www|m|music)\.)?(youtube\.com|youtube-nocookie\.com|youtu\.be)\//i.test((url || "").trim());
}

function istRezeptDatei(d) {
  return !!d && typeof d.titel === "string" && Array.isArray(d.zutaten) && Array.isArray(d.schritte);
}

/** Rezept-Dateien kommen von anderen: nur bekannte Felder mit passendem Typ
 *  übernehmen (keine id, kein HTML in Zahlenfeldern, keine Verweise auf eigene Dateien). */
function rezeptDateiLesen(d) {
  const text = (x) => (typeof x === "string" ? x : typeof x === "number" ? String(x) : "");
  const zahl = (x) => { const n = typeof x === "string" ? Number(x.trim().replace(",", ".") || NaN) : x; return typeof n === "number" && isFinite(n) && n >= 0 ? n : null; };
  const objekte = (liste) => liste.filter((x) => x && typeof x === "object");
  // Fehlende, ungültige oder doppelte IDs durch die nächste freie ersetzen – sonst überschreiben sich Zeilen im Editor.
  const eindeutig = (liste, gueltig, neueId) => {
    const ids = liste.map((x) => text(x.id)), vergeben = new Set(ids.filter((id) => gueltig.test(id))), gesehen = new Set();
    return ids.map((id) => {
      if (!gueltig.test(id) || gesehen.has(id)) { let n = 1; while (vergeben.has(neueId(n))) n++; id = neueId(n); vergeben.add(id); }
      gesehen.add(id);
      return id;
    });
  };
  const zutaten = objekte(d.zutaten), schritte = objekte(d.schritte);
  const zutatIds = eindeutig(zutaten, /^\d{4}$/, (n) => String(n).padStart(4, "0"));
  const schrittIds = eindeutig(schritte, /./, (n) => `s${n}`);
  const gp = zahl(d.grund_portionen);
  const entwurf = {
    titel: d.titel, beschreibung: text(d.beschreibung), notizen: text(d.notizen),
    grund_portionen: gp >= 1 ? Math.round(gp) : null, portionen_einheit: text(d.portionen_einheit) || "Personen",
    quelle_url: text(d.quelle_url) || null, bild: null, bild_quelle: null, tags: (Array.isArray(d.tags) ? d.tags : []).map(text).filter(Boolean),
    kochbuch_ids: [], originale: [], art: d.art === "mischung" ? "mischung" : "gericht",
    zutaten: zutaten.map((z, i) => ({
      id: zutatIds[i],
      menge: zahl(z.menge), einheit: text(z.einheit) || null, name: text(z.name),
      ...(typeof z.lebensmittel === "string" ? { lebensmittel: z.lebensmittel } : {}),
    })),
    schritte: schritte.map((s, i) => ({
      id: schrittIds[i], titel: text(s.titel), text: text(s.text),
      timer_sekunden: zahl(s.timer_sekunden) >= 1 ? Math.round(zahl(s.timer_sekunden)) : null,
    })),
  };
  if (text(d.bild_daten).startsWith("data:image/")) entwurf.bild = d.bild_daten;
  else if (istWebAdresse(text(d.bild))) entwurf.bild = d.bild;
  if (entwurf.bild) entwurf.bild_quelle = text(d.bild_quelle) || null;
  return entwurf;
}

/** Inhalt einer .granny-Datei als Entwurf in den Editor (mit Bestätigung der Portionen). */
function dateiAlsEntwurf(d) {
  if (!istRezeptDatei(d)) {
    hinweis("Das ist keine gültige Rezept-Datei.");
    location.hash = "#/import";
    return;
  }
  const entwurf = rezeptDateiLesen(d);
  try { sessionStorage.setItem("entwurf", JSON.stringify(entwurf)); }
  catch { delete entwurf.bild; sessionStorage.setItem("entwurf", JSON.stringify(entwurf)); hinweis("Foto zu groß – Rezept ohne Foto übernommen"); }
  if (location.hash === "#/entwurf") route(); else location.hash = "#/entwurf";
}

// ---------- Editor ----------
async function zeigeEditor(vorlage, ausImport = false) {
  if (ausImport && !vorlage) { location.hash = "#/import"; return; }
  const [LM, alleRezepte, e] = await Promise.all([lebensmittelDaten(), api("rezepte").catch(() => []), einstellungen()]);
  const mischungen = alleRezepte.filter((x) => x.art === "mischung" && x.id !== vorlage?.id);
  // Name und andere Namen (z. B. „Coca-Cola“ → Cola) für das Lebensmittel-Feld
  const lmNachName = new Map();
  const lmMerken = (x) => { for (const n of [...x.synonyme, x.name]) lmNachName.set(n.toLowerCase(), x.schluessel); };
  LM.liste.forEach(lmMerken);
  const OHNE = "– ohne Zuordnung –";
  const lmAnzeige = (z) => z.rezept_id ? `Mischung: ${mischungen.find((m) => m.id === z.rezept_id)?.titel || z.rezept_id}`
    : z.lebensmittel === "" ? OHNE : z.lebensmittel ? (LM.nach[z.lebensmittel]?.name || z.lebensmittel) : "";
  const p = e.profil || {};
  const profilAktiv = p.allergien?.length || p.allergien_eigene?.length || p.gluten || p.laktose || p.histamin || p.ausloeser?.length || p.mag_nicht?.length;
  let profilCheck = null; // Ersatz-Hinweis beim Import
  let nwVorschau = "";
  const neu = !vorlage || !vorlage.id;
  const r = structuredClone(vorlage || {
    titel: "", beschreibung: "", notizen: "", grund_portionen: null, portionen_einheit: "Personen",
    bild: null, quelle_url: null, tags: [], kochbuch_ids: [], zutaten: [], schritte: [], originale: [], art: "gericht",
  });
  r.art = r.art || "gericht";
  r.originale = r.originale || [];
  if (!r.zutaten.length && !ausImport) r.zutaten.push({ id: "0001", menge: null, einheit: null, name: "" });
  if (!r.schritte.length && !ausImport) r.schritte.push({ id: "s1", titel: "", text: "" });
  const erkannt = ausImport ? r.grund_portionen : null;
  let bestaetigt = !ausImport;

  const naechsteZutatId = () => String(Math.max(0, ...r.zutaten.map((z) => +z.id || 0)) + 1).padStart(4, "0");
  const naechsteSchrittId = () => `s${Math.max(0, ...r.schritte.map((s) => +String(s.id).replace(/\D/g, "") || 0)) + 1}`;
  const einheitenAuswahl = (aktuell) => PORTIONS_EINHEITEN.map((e) => `<option ${e === aktuell ? "selected" : ""}>${e}</option>`).join("");

  function portionenBlock() {
    if (!neu) {
      return `
        <div class="block portionen-block">
          <div class="frage">Grundrezept: für ${esc(einheitText(r.grund_portionen, r.portionen_einheit))}</div>
          <div class="grund-aktionen">
            <button type="button" data-a="korrigieren">Grundportionen korrigieren</button>
            <button type="button" data-a="umrechnen">Rezept auf neue Grundmenge umrechnen</button>
          </div>
          <label>Bezeichnung <select name="portionen_einheit">${einheitenAuswahl(r.portionen_einheit)}</select></label>
        </div>`;
    }
    let banner = "";
    if (ausImport) {
      banner = erkannt
        ? `<div class="erkannt">Erkannt: <b>für ${esc(einheitText(erkannt, r.portionen_einheit))}</b>${r.portionen_quelle ? ` (${esc(r.portionen_quelle)})` : ""} – stimmt das?</div>`
        : `<div class="erkannt fehlt">Keine Portionsangabe gefunden${r.portionen_quelle ? ` (${esc(r.portionen_quelle)})` : ""}. Bitte eintragen, für wie viele Personen die Mengen gedacht sind.</div>`;
    }
    return `
      <div class="block portionen-block">
        <div class="frage">Für wie viele ${esc(r.portionen_einheit)} ist dieses Rezept?</div>
        ${banner}
        <div class="portionen-zeile">
          <button type="button" data-a="p-minus" aria-label="Weniger">−</button>
          <input name="grund_portionen" type="number" min="1" step="1" inputmode="numeric" required aria-label="Grundportionen"
                 value="${esc(r.grund_portionen ?? "")}" class="${r.grund_portionen ? "" : "pflicht-fehlt"}">
          <button type="button" data-a="p-plus" aria-label="Mehr">+</button>
          <select name="portionen_einheit" aria-label="Bezeichnung">${einheitenAuswahl(r.portionen_einheit)}</select>
        </div>
        <p class="feldhinweis">Gib die Mengen der Zutaten genau für diese Anzahl ein.</p>
        ${ausImport ? `<label class="check"><input type="checkbox" name="bestaetigt" ${bestaetigt ? "checked" : ""}> Ja, die Mengen sind für diese Anzahl.</label>` : ""}
      </div>`;
  }

  function zutatZeile(z) {
    return `
      <div class="zeile-zutat" data-zid="${esc(z.id)}">
        <span class="id">{${esc(z.id)}}</span>
        <input data-f="menge" type="text" inputmode="decimal" placeholder="Menge" aria-label="Menge" value="${esc(z.menge ?? "")}">
        <select data-f="einheit" aria-label="Einheit">${EINHEITEN.map((e) => `<option value="${e}" ${e === (z.einheit || "") ? "selected" : ""}>${e || "Stück"}</option>`).join("")}</select>
        <input class="name" data-f="name" placeholder="Name, z. B. Zwiebel, fein gerieben" aria-label="Name" value="${esc(z.name)}">
        <button type="button" class="symbol" data-a="z-weg" title="Zutat entfernen" aria-label="Zutat entfernen">✕</button>
        <div class="lm-zeile">
          <span class="feldhinweis">Lebensmittel</span>
          <input class="lm ${z.pruefen ? "pruefen" : ""}" data-f="lm" list="lm-liste" value="${esc(lmAnzeige(z))}" placeholder="wird automatisch zugeordnet" aria-label="Lebensmittel für Nährwerte und Allergene">
          ${z.pruefen ? `<button type="button" class="klein" data-a="lm-ok" title="Zuordnung stimmt">${z.lebensmittel ? "✓ stimmt" : "✓ ohne Zuordnung"}</button>` : ""}
        </div>
      </div>`;
  }

  function schrittBlock(s, i) {
    return `
      <div class="schritt-edit" data-sid="${esc(s.id)}">
        <div class="oben">
          <input data-f="titel" placeholder="Kurzer Titel, z. B. Köfte-Masse" aria-label="Schritttitel" value="${esc(s.titel)}">
          <input data-f="timer" type="number" min="0" step="1" placeholder="Timer (Min.)" aria-label="Timer in Minuten" value="${s.timer_sekunden ? Math.round(s.timer_sekunden / 60) : ""}" title="Timer in Minuten (leer = kein Timer)">
          <div>
            <button type="button" class="symbol" data-a="s-hoch" title="Nach oben" aria-label="Nach oben" ${i === 0 ? "disabled" : ""}>↑</button>
            <button type="button" class="symbol" data-a="s-weg" title="Schritt entfernen" aria-label="Schritt entfernen">✕</button>
          </div>
        </div>
        <textarea data-f="text" aria-label="Anleitung" placeholder="Anleitung. Mengen über „Menge einfügen“ einsetzen.">${esc(s.text)}</textarea>
        <details class="einfuegen-box"><summary>Menge einer Zutat einfügen</summary><div class="einfuegen">${r.zutaten.filter((z) => z.name).map((z) => `<button type="button" data-a="einfuegen" data-zid="${esc(z.id)}">+ ${esc(z.name.split(",")[0])}</button>`).join("")}</div></details>
        <div class="vorschau-text">${textAufloesen(s.text, r.zutaten, 1, "metrisch")}</div>
      </div>`;
  }

  function bildBlock() {
    const domain = r.quelle_url ? domainVon(r.quelle_url) : "";
    return `
      <div class="block">
        <h2>Bild</h2>
        ${r.bild_vorschlag ? `<label class="check vorschaubild-wahl"><input type="checkbox" data-a="vorschaubild" ${r.bild === r.bild_vorschlag ? "checked" : ""}>
          <span>Vorschaubild des Videos als Rezeptfoto übernehmen<br><span class="feldhinweis">Das Bild gehört dem Kanal. Es wird mit Quellenangabe gezeigt und beim Teilen als Rezept-Datei weggelassen.</span></span></label>
          ${r.bild === r.bild_vorschlag ? "" : `<img class="bild-vorschau vorschlag" src="${esc(r.bild_vorschlag)}" alt="Vorschaubild des Videos" referrerpolicy="no-referrer">`}` : ""}
        ${r.bild ? `<img class="bild-vorschau" src="${esc(r.bild)}" alt="" referrerpolicy="no-referrer">
          <p class="feldhinweis">${istEigenesBild(r) ? "Eigenes Foto" : `Bild aus dem Netz${bildDomain(r) ? ` (${esc(bildDomain(r))})` : ""} – wird mit Quellenangabe gezeigt und gedruckt.`}</p>` : '<p class="feldhinweis">Noch kein Bild. Ein Foto vom fertigen Gericht macht auch den Ausdruck schöner.</p>'}
        <div class="grund-aktionen">
          <label class="knopf datei-wahl">${r.bild ? "Anderes Foto wählen" : "Foto wählen"}<input type="file" accept="image/*" data-a="bild" hidden></label>
          ${r.bild ? '<button type="button" data-a="bild-weg">Bild entfernen</button>' : ""}
        </div>
        <details><summary class="feldhinweis">Bild-Adresse aus dem Netz eintragen</summary>
          <label>Adresse <input name="bild_url" value="${istEigenesBild(r) ? "" : esc(r.bild_quelle || r.bild || "")}" placeholder="https://… (nur Bilder, die du verwenden darfst)"></label></details>
      </div>`;
  }

  function einlesen() {
    const f = document.getElementById("f");
    if (!f) return;
    r.titel = f.titel.value.trim();
    r.beschreibung = f.beschreibung.value.trim();
    r.notizen = f.notizen.value.trim();
    r.quelle_url = f.quelle_url.value.trim() || null;
    r.kochbuch_ids = [...f.querySelectorAll("input[name=kochbuch]:checked")].map((x) => +x.value);
    r.tags = [...new Set(f.tags.value.split(",").map((t) => t.trim().replace(/^#/, "")).filter(Boolean))];
    const bildUrl = f.bild_url.value.trim();
    if (bildUrl && bildUrl !== r.bild_quelle && bildUrl !== r.bild) { r.bild = bildUrl; r.bild_quelle = null; }
    else if (!bildUrl && !istEigenesBild(r)) { r.bild = null; r.bild_quelle = null; }
    r.portionen_einheit = f.portionen_einheit.value;
    r.art = f.art.value;
    if (f.grund_portionen) r.grund_portionen = f.grund_portionen.value ? parseInt(f.grund_portionen.value, 10) : null;
    if (f.bestaetigt) bestaetigt = f.bestaetigt.checked;
    f.querySelectorAll(".zeile-zutat").forEach((row) => {
      const z = r.zutaten.find((x) => x.id === row.dataset.zid);
      const m = row.querySelector('[data-f="menge"]').value.trim().replace(",", ".");
      z.menge = m === "" || isNaN(Number(m)) ? null : Number(m);
      z.einheit = row.querySelector('[data-f="einheit"]').value || null;
      z.name = row.querySelector('[data-f="name"]').value.trim();
      const lmFeld = row.querySelector('[data-f="lm"]');
      const wert = lmFeld.value.trim();
      if (lmFeld.dataset.geaendert === "1") {
        z.pruefen = false;
        lmFeld.dataset.geaendert = "";
        if (wert.startsWith("Mischung: ")) {
          const m = mischungen.find((x) => x.titel === wert.slice(10));
          z.rezept_id = m ? m.id : null; z.lebensmittel = null;
        } else if (wert === OHNE) { z.lebensmittel = ""; z.rezept_id = null; }
        else if (!wert) { z.lebensmittel = null; z.rezept_id = null; }
        else { z.rezept_id = null; z.lebensmittel = lmNachName.get(wert.toLowerCase()) ?? null; z.pruefen = !lmNachName.has(wert.toLowerCase()); }
      }
    });
    f.querySelectorAll(".schritt-edit").forEach((row) => {
      const s = r.schritte.find((x) => x.id === row.dataset.sid);
      s.titel = row.querySelector('[data-f="titel"]').value.trim();
      s.text = row.querySelector('[data-f="text"]').value;
      const t = parseInt(row.querySelector('[data-f="timer"]').value, 10);
      s.timer_sekunden = t > 0 ? t * 60 : null;
    });
  }

  function zeichnen(fehler = "") {
    const unbekannt = [];
    const ids = new Set(r.zutaten.map((z) => z.id));
    r.schritte.forEach((s) => (s.text.match(/\{(\d{4})\}/g) || []).forEach((p) => { if (!ids.has(p.slice(1, 5))) unbekannt.push(`„${s.titel || "ohne Titel"}“: ${p}`); }));
    app.innerHTML = `
      <a class="zurueck" href="${neu ? "#/" : `#/rezept/${r.id}`}">‹ ${neu ? "Abbrechen" : "Zurück zum Rezept"}</a>
      <div class="kopf"><h1>${ausImport ? "Import prüfen" : neu ? "Neues Rezept" : "Rezept bearbeiten"}</h1></div>
      ${r.ki_dienst ? `<p class="feldhinweis">Ausgelesen mit ${esc(r.ki_dienst)}. Bitte alles kurz prüfen.</p>` : ""}
      ${r.import_hinweise?.length ? `<div class="erkannt import-hinweise">${r.import_hinweise.map((h) => `<p>${esc(h)}</p>`).join("")}</div>` : ""}
      ${r.unsicher?.length ? `<div class="unsicher"><b>Bitte prüfen – hier war sich die KI nicht sicher:</b><ul>${r.unsicher.map((u) => `<li><b>${esc(u.stelle)}:</b> ${esc(u.hinweis)}</li>`).join("")}</ul></div>` : ""}
      ${r.originale.length ? `<div class="originale"><span class="feldhinweis">Original:</span> ${r.originale.map((n) => n.endsWith(".pdf")
        ? `<a class="knopf klein" href="api/dateien/${esc(n)}" target="_blank" rel="noopener">PDF</a>`
        : `<a href="api/dateien/${esc(n)}" target="_blank" rel="noopener"><img src="api/dateien/${esc(n)}" alt="Originalfoto"></a>`).join("")}</div>` : ""}
      <form id="f" novalidate>
      ${profilCheck ? `<div class="erkannt profil-check">${profilCheck}</div>` : ""}
      ${r._variante ? `<p class="erkannt">Nach dem Speichern wird zusätzlich die Variante „${esc(r._variante.titel)}“ angelegt.</p>` : ""}
        <label>Titel <input name="titel" required value="${esc(r.titel)}" placeholder="z. B. İzmir Köfte"></label>
        ${portionenBlock()}
        <label>Beschreibung (ein Satz) <input name="beschreibung" value="${esc(r.beschreibung)}"></label>

        <div class="block">
          <h2>Zutaten</h2>
          ${r.zutaten.map(zutatZeile).join("")}
          <div><button type="button" data-a="z-neu">+ Zutat</button> <button type="button" data-a="nw">Nährwerte berechnen</button></div>
          <p class="feldhinweis">Stückzutaten ohne Einheit, Zählwort in den Namen („2 | Knoblauchzehen, gepresst“). Zusatzinfos nach Komma.
            Das <b>Lebensmittel</b> bestimmt Nährwerte, Allergene und die Abteilung im Einkauf. <span class="pruefen-text">Gelb</span> = bitte prüfen. Fehlt eins? Tipp den Namen einfach ins Feld, dann kannst du es gleich anlegen.</p>
          <div id="nw-vorschau">${nwVorschau}</div>
          <datalist id="lm-liste"><option value="${OHNE}">${LM.liste.map((x) => `<option value="${esc(x.name)}">`).join("")}${mischungen.map((m) => `<option value="Mischung: ${esc(m.titel)}">`).join("")}</datalist>
        </div>

        <div class="block">
          <h2>Schritte</h2>
          ${r.schritte.map(schrittBlock).join("")}
          <div><button type="button" data-a="s-neu">+ Schritt</button></div>
        </div>

        <label>Notizen <textarea name="notizen" rows="3">${esc(r.notizen)}</textarea></label>
        ${bildBlock()}
        <div class="block">
          <h2>Einordnen</h2>
          <div class="checkliste">${KOCHBUECHER.map((k) => `<label class="check"><input type="checkbox" name="kochbuch" value="${k.id}" ${(r.kochbuch_ids || []).includes(k.id) ? "checked" : ""}> ${esc(k.name)}</label>`).join("")}</div>
          <p class="feldhinweis">Ohne Haken kommt das Rezept in „${esc(KOCHBUECHER.find((k) => k.standard)?.name || "Meine Rezepte")}“. Weitere Kochbücher legst du auf der Startseite an.</p>
          <label>Tags (durch Komma getrennt) <input name="tags" value="${esc((r.tags || []).join(", "))}" placeholder="z. B. schnell, vegetarisch, Oma"></label>
          <label>Art <select name="art"><option value="gericht" ${r.art !== "mischung" ? "selected" : ""}>Gericht</option><option value="mischung" ${r.art === "mischung" ? "selected" : ""}>Gewürzmischung / Rub</option></select></label>
          <p class="feldhinweis">Mischungen erscheinen im Gewürzschrank und lassen sich in anderen Rezepten als Zutat verlinken (Feld „Lebensmittel“: „Mischung: …“).</p>
        </div>
        <label>Quelle (optional) <input name="quelle_url" value="${esc(r.quelle_url || "")}"></label>

        ${unbekannt.length ? `<p class="warnungen">Platzhalter ohne passende Zutat: ${esc(unbekannt.join(", "))}</p>` : ""}
        ${fehler ? `<p class="warnungen">${esc(fehler).replace(/\n/g, "<br>")}</p>` : ""}
        <div class="leiste">
          ${!neu ? '<button type="button" class="gefahr" data-a="loeschen">Löschen</button>' : ""}
          <button class="haupt">Speichern</button>
        </div>
      </form>
      <dialog id="dlg"></dialog>`;

    const f = document.getElementById("f");
    f.onclick = klick;
    f.onsubmit = speichern;
    f.addEventListener("input", (ev) => {
      if (ev.target.name === "grund_portionen") ev.target.classList.toggle("pflicht-fehlt", !(+ev.target.value >= 1));
      if (ev.target.dataset.f === "text") {
        einlesen();
        const s = r.schritte.find((x) => x.id === ev.target.closest(".schritt-edit").dataset.sid);
        ev.target.closest(".schritt-edit").querySelector(".vorschau-text").innerHTML = textAufloesen(s.text, r.zutaten, 1, "metrisch");
      }
    });
    f.addEventListener("change", async (ev) => {
      if (ev.target.dataset.f === "lm") {
        ev.target.dataset.geaendert = "1";
        const wert = ev.target.value.trim();
        einlesen();
        const z = r.zutaten.find((x) => x.id === ev.target.closest(".zeile-zutat").dataset.zid);
        if (z && wert && !z.lebensmittel && !z.rezept_id && z.lebensmittel !== "") {
          // unbekannter Name: erst die automatische Zuordnung fragen, sonst direkt anlegen (2.0.2)
          try { const t = await api("lebensmittel/zuordnen", { method: "POST", body: { name: wert } }); if (t.schluessel) { z.lebensmittel = t.schluessel; z.pruefen = !t.sicher; } } catch { /* egal */ }
          if (!z.lebensmittel) {
            const neuLm = await lebensmittelAnlegen(wert);
            if (neuLm) {
              LM.liste.push(neuLm); LM.nach[neuLm.schluessel] = neuLm; lmMerken(neuLm);
              z.lebensmittel = neuLm.schluessel; z.pruefen = false;
            }
          }
        }
        zeichnen();
        return;
      }
      if (ev.target.dataset.f === "name") {
        // neuer Name → Zuordnung neu versuchen, wenn noch nicht bestätigt
        const z = r.zutaten.find((x) => x.id === ev.target.closest(".zeile-zutat").dataset.zid);
        einlesen();
        if (z && (z.pruefen || !z.lebensmittel) && !z.rezept_id && z.name) {
          try { const t = await api("lebensmittel/zuordnen", { method: "POST", body: { name: z.name } }); z.lebensmittel = t.schluessel; z.pruefen = !t.sicher; } catch { /* egal */ }
        }
        zeichnen();
      }
      if (ev.target.dataset.a === "vorschaubild") {
        einlesen();
        if (ev.target.checked) { r.bild = r.bild_vorschlag; r.bild_quelle = r.bild_vorschlag_quelle; }
        else if (r.bild === r.bild_vorschlag) { r.bild = null; r.bild_quelle = null; }
        zeichnen();
      }
      if (ev.target.dataset.a === "bild" && ev.target.files[0]) {
        einlesen();
        const form = new FormData();
        form.append("datei", ev.target.files[0]);
        try {
          const d = await api("dateien", { method: "POST", body: form });
          r.bild = d.url; r.bild_quelle = null;
          zeichnen();
          hinweis("Foto hochgeladen – Speichern nicht vergessen");
        } catch (e) { hinweis(e.message); }
      }
    });
  }

  async function klick(ev) {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    einlesen();
    const zrow = b.closest(".zeile-zutat"), srow = b.closest(".schritt-edit");
    switch (b.dataset.a) {
      case "p-minus": r.grund_portionen = Math.max(1, (r.grund_portionen || 2) - 1); break;
      case "p-plus": r.grund_portionen = (r.grund_portionen || 0) + 1; break;
      case "z-neu": r.zutaten.push({ id: naechsteZutatId(), menge: null, einheit: null, name: "" }); break;
      case "z-weg": r.zutaten = r.zutaten.filter((z) => z.id !== zrow.dataset.zid); break;
      case "lm-ok": { const z = r.zutaten.find((x) => x.id === zrow.dataset.zid); z.pruefen = false; if (!z.lebensmittel) z.lebensmittel = ""; break; }
      case "nw": {
        try {
          const a = (await api("analyse", { method: "POST", body: { ...r, zutaten: r.zutaten.filter((z) => z.name) } })).analyse;
          nwVorschau = `<p class="nw-kurz">≈ <b>${Math.round(a.portion.kcal)} kcal</b> pro Portion · Eiweiß ${Math.round(a.portion.eiweiss)} g · Kohlenhydrate ${Math.round(a.portion.kh)} g · Fett ${Math.round(a.portion.fett)} g ${nutriBadge(a.nutri_score, true)}
            ${a.abdeckung.fehlend.length ? `<br><span class="feldhinweis">Nicht berechnet: ${esc(a.abdeckung.fehlend.join(", "))}</span>` : ""}</p>${ampelBlock(a, false)}`;
        } catch (err) { nwVorschau = `<p class="fehler">${esc(err.message)}</p>`; }
        break;
      }
      case "profil-ersatz":
        return oeffneErsatz(r, { beiEntwurf: (auswahl, variante, titel) => {
          if (variante) { r._variante = { auswahl, titel }; hinweis("Die Variante wird nach dem Speichern zusätzlich angelegt"); }
          else {
            for (const a of auswahl) {
              const z = r.zutaten.find((x) => x.id === a.zutat_id);
              if (!z) continue;
              z.name = a.ersatz; z.lebensmittel = a.lebensmittel ?? null; z.pruefen = false;
              if (z.menge != null && a.faktor && a.faktor !== 1) z.menge = Math.round(z.menge * a.faktor * 100) / 100;
              if (a.einheit) z.einheit = a.einheit;
            }
            profilCheck = null;
            hinweis("Im Entwurf ersetzt");
          }
          zeichnen();
        } });
      case "s-neu": r.schritte.push({ id: naechsteSchrittId(), titel: "", text: "" }); break;
      case "s-weg": r.schritte = r.schritte.filter((s) => s.id !== srow.dataset.sid); break;
      case "s-hoch": {
        const i = r.schritte.findIndex((s) => s.id === srow.dataset.sid);
        [r.schritte[i - 1], r.schritte[i]] = [r.schritte[i], r.schritte[i - 1]];
        break;
      }
      case "einfuegen": {
        const ta = srow.querySelector("textarea");
        const pos = ta.selectionStart ?? ta.value.length;
        const s = r.schritte.find((x) => x.id === srow.dataset.sid);
        s.text = ta.value.slice(0, pos) + `{${b.dataset.zid}}` + ta.value.slice(ta.selectionEnd ?? pos);
        break;
      }
      case "bild-weg": r.bild = null; r.bild_quelle = null; document.getElementById("f").bild_url.value = ""; break;
      case "korrigieren": return grundDialog(false);
      case "umrechnen": return grundDialog(true);
      case "loeschen": return loeschDialog();
      default: return;
    }
    zeichnen();
  }

  function loeschDialog() {
    const dlg = document.getElementById("dlg");
    dlg.innerHTML = `<h2>Rezept löschen?</h2><p>„${esc(r.titel)}“ kommt in den Papierkorb. Dort kannst du es 30 Tage lang zurückholen, danach wird es endgültig gelöscht.</p>
      <div class="knoepfe"><button type="button" id="abbr">Abbrechen</button><button type="button" class="haupt gefahr-hell" id="ok">Löschen</button></div>`;
    dlg.querySelector("#abbr").onclick = () => dlg.close();
    dlg.querySelector("#ok").onclick = async () => {
      try { await api(`rezepte/${r.id}`, { method: "DELETE" }); }
      catch (err) { dlg.close(); return hinweis(err.message); }
      dlg.close();
      hinweis("Rezept liegt jetzt im Papierkorb");
      location.hash = "#/";
    };
    dlg.showModal();
  }

  // Abschnitt 4.0, „Nachträglich ändern“: zwei klar getrennte Aktionen
  function grundDialog(mengen) {
    const dlg = document.getElementById("dlg");
    dlg.innerHTML = `
      <h2>${mengen ? "Auf neue Grundmenge umrechnen" : "Grundportionen korrigieren"}</h2>
      <p class="feldhinweis">${mengen
        ? "Die Zahl <b>und alle gespeicherten Mengen</b> werden umgerechnet – z. B. ein Familienrezept dauerhaft von 4 auf 6 Personen."
        : "Nur die Zahl ändert sich, die Zutatenmengen bleiben, wie sie sind. Für den Fall, dass die Angabe beim Anlegen falsch war."}</p>
      <div class="portionen-zeile" style="margin:12px 0">
        <input id="neuP" type="number" min="1" step="1" value="${r.grund_portionen}" aria-label="Neue Grundportionen"> <span>${esc(r.portionen_einheit)}</span>
      </div>
      <div class="beispiele" id="bsp">Bisher: für ${esc(einheitText(r.grund_portionen, r.portionen_einheit))}</div>
      <div class="knoepfe"><button type="button" id="abbr">Abbrechen</button><button type="button" class="haupt" id="ok">Übernehmen</button></div>`;
    const feld = dlg.querySelector("#neuP"), bsp = dlg.querySelector("#bsp");
    const vorschau = async () => {
      const n = parseInt(feld.value, 10);
      if (!(n >= 1)) { bsp.textContent = "Bitte eine ganze Zahl ab 1 eingeben."; return; }
      let text = `${esc(einheitText(r.grund_portionen, r.portionen_einheit))} → ${esc(einheitText(n, r.portionen_einheit))}`;
      if (mengen) {
        const v = await api(`rezepte/${r.id}/grundportionen?vorschau=1`, { method: "POST", body: { neue_portionen: n, mengen_umrechnen: true } });
        text += "<br>" + v.beispiele.map(esc).join("<br>");
      } else {
        text += "<br>Mengen bleiben unverändert.";
      }
      bsp.innerHTML = text;
    };
    feld.oninput = vorschau;
    dlg.querySelector("#abbr").onclick = () => dlg.close();
    dlg.querySelector("#ok").onclick = async () => {
      const n = parseInt(feld.value, 10);
      if (!(n >= 1)) return;
      const neuR = await api(`rezepte/${r.id}/grundportionen`, { method: "POST", body: { neue_portionen: n, mengen_umrechnen: mengen } });
      dlg.close();
      hinweis(mengen ? "Rezept umgerechnet" : "Grundportionen korrigiert");
      zeigeEditor(neuR);
    };
    dlg.showModal();
    vorschau();
  }

  async function speichern(ev) {
    ev.preventDefault();
    einlesen();
    if (!r.titel) return zeichnen("Bitte einen Titel eingeben.");
    if (!(r.grund_portionen >= 1)) return zeichnen(`Bitte angeben, für wie viele ${r.portionen_einheit} das Rezept gedacht ist.`);
    if (ausImport && !bestaetigt) return zeichnen(`Bitte bestätige, dass die Mengen für ${einheitText(r.grund_portionen, r.portionen_einheit)} gedacht sind.`);
    const daten = {
      ...r,
      portionen_bestaetigt: true,
      zutaten: r.zutaten.filter((z) => z.name),
      schritte: r.schritte.filter((s) => s.titel || s.text).map((s, i) => ({ ...s, titel: s.titel || `Schritt ${i + 1}` })),
    };
    for (const k of ["portionen_quelle", "quelle_domain", "unsicher", "ki_dienst", "ki_versuche", "_variante", "analyse", "warnungen", "quelle_app", "import_hinweise", "bild_vorschlag", "bild_vorschlag_quelle"]) delete daten[k];
    try {
      const gespeichert = neu
        ? await api("rezepte", { method: "POST", body: daten })
        : await api(`rezepte/${r.id}`, { method: "PUT", body: daten });
      sessionStorage.removeItem("entwurf");
      if (r._variante) {
        try { await api("ersatz/anwenden", { method: "POST", body: { rezept_id: gespeichert.id, auswahl: r._variante.auswahl, als_variante: true, titel: r._variante.titel } }); }
        catch (err) { hinweis(`Variante nicht angelegt: ${err.message}`); }
      }
      hinweis("Gespeichert");
      location.hash = `#/rezept/${gespeichert.id}`;
    } catch (e) {
      zeichnen(e.message);
    }
  }

  zeichnen();
  // Beim Import: passt das Rezept zum Profil? (Ersatz anbieten)
  if (ausImport && profilAktiv && r.zutaten.length) {
    api("ersatz", { method: "POST", body: { rezept: r } }).then((v) => {
      const n = v.vorschlaege.length + v.ohne_vorschlag.length;
      if (!n) return;
      profilCheck = `<b>${n} ${n === 1 ? "Zutat passt" : "Zutaten passen"} nicht zu deinem Profil</b> (${esc([...v.vorschlaege, ...v.ohne_vorschlag].map((x) => x.zutat).join(", "))}).
        <button type="button" class="klein" data-a="profil-ersatz">Ersatz ansehen</button> <span class="feldhinweis">Du kannst das Original behalten, ersetzen oder zusätzlich eine Variante speichern.</span>`;
      einlesen();
      zeichnen();
    }).catch(() => {});
  }
}

// ---------- PWA ----------
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
timerAbfragen();
route();
