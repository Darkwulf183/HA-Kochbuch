// HA-Kochbuch – Frontend (Ausbaustufe 1). Einfacher Hash-Router, kein Build-Schritt.
import { esc, zutatText, textAufloesen, dauerText, dauerWort, zahlDe } from "./mengen.js";

const app = document.getElementById("app");
const EINHEITEN = ["", "g", "kg", "ml", "l", "TL", "EL", "Tasse", "fl oz", "oz", "lb", "Prise"];
const PORTIONS_EINHEITEN = ["Personen", "Portionen", "Stück", "Blech", "Glas", "Laib"];

// ---------- Hilfen ----------
async function api(pfad, optionen = {}) {
  const r = await fetch(`api/${pfad}`, {
    headers: { "Content-Type": "application/json" },
    ...optionen,
    body: optionen.body ? JSON.stringify(optionen.body) : undefined,
  });
  if (r.status === 204) return null;
  const daten = await r.json().catch(() => ({}));
  if (!r.ok) {
    const d = daten.detail;
    throw new Error(Array.isArray(d) ? d.join("\n") : d || `Fehler ${r.status}`);
  }
  return daten;
}

function hinweis(text) {
  const el = document.getElementById("hinweis");
  el.textContent = text;
  el.classList.add("sichtbar");
  clearTimeout(hinweis.t);
  hinweis.t = setTimeout(() => el.classList.remove("sichtbar"), 2800);
}

const ICON = {
  stift: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
  teilen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="m16 6-4-4-4 4"/><path d="M12 2v13"/></svg>',
  drucken: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v8H6z"/></svg>',
  kopieren: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
};

const einheitText = (n, einheit) => `${zahlDe(n)} ${einheit}`;
const wartezeit = (r) => r.schritte.reduce((s, x) => s + (x.timer_sekunden || 0), 0);

// ---------- Router ----------
async function route() {
  const teile = location.hash.replace(/^#\/?/, "").split("/");
  window.scrollTo(0, 0);
  try {
    if (teile[0] === "rezept" && teile[1]) return await zeigeRezept(+teile[1]);
    if (teile[0] === "bearbeiten" && teile[1]) return await zeigeEditor(await api(`rezepte/${teile[1]}`));
    if (teile[0] === "neu") return zeigeEditor(null);
    if (teile[0] === "import") return zeigeImport();
    if (teile[0] === "entwurf") return zeigeEditor(JSON.parse(sessionStorage.getItem("entwurf") || "null"), true);
    return await zeigeListe();
  } catch (e) {
    app.innerHTML = `<a class="zurueck" href="#/">‹ Alle Rezepte</a><p class="fehler">${esc(e.message)}</p>`;
  }
}
window.addEventListener("hashchange", route);

// ---------- Liste ----------
async function zeigeListe() {
  app.innerHTML = '<p class="laedt">Lade Rezepte …</p>';
  const rezepte = await api("rezepte");
  app.innerHTML = `
    <div class="kopf">
      <h1>Kochbuch</h1>
      <div class="aktionen">
        <a class="knopf" href="#/import">Aus Link importieren</a>
        <a class="knopf haupt" href="#/neu">+ Neues Rezept</a>
      </div>
    </div>
    ${rezepte.length ? "" : '<p class="leer">Noch keine Rezepte. Leg eins an oder importiere es aus einem Link.</p>'}
    <div class="liste">
      ${rezepte.map((r) => `
        <a class="kachel" href="#/rezept/${r.id}">
          ${r.bild ? `<img src="${esc(r.bild)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : ""}
          <div class="inhalt">
            <h2>${esc(r.titel)}</h2>
            <p>Für ${esc(einheitText(r.grund_portionen, r.portionen_einheit))} · ${r.schritte.length} Schritte</p>
          </div>
        </a>`).join("")}
    </div>`;
}

// ---------- Rezept-Übersicht (Abschnitt 4.1, Vorbild Bild 4) ----------
async function zeigeRezept(id) {
  const r = await api(`rezepte/${id}`);
  const zustand = {
    portionen: r.zuletzt_gewaehlte_portionen || r.grund_portionen,
    system: localStorage.getItem("einheiten") || "metrisch",
  };

  function zeichnen() {
    const faktor = zustand.portionen / r.grund_portionen;
    const anders = zustand.portionen !== r.grund_portionen;
    const domain = r.quelle_url ? new URL(r.quelle_url).hostname.replace(/^www\./, "") : "";
    const warten = wartezeit(r);
    app.innerHTML = `
      <a class="zurueck" href="#/">‹ Alle Rezepte</a>
      <article class="karte">
        ${r.bild ? `<div class="titelbild"><img src="${esc(r.bild)}" alt="" referrerpolicy="no-referrer">${domain ? `<div class="domain">${esc(domain)}</div>` : ""}</div>` : ""}
        <div class="koerper">
          <h1>${esc(r.titel)}</h1>
          ${r.beschreibung ? `<p class="beschreibung">${esc(r.beschreibung)}</p>` : ""}
          <div class="infozeile">Für ${esc(einheitText(r.grund_portionen, r.portionen_einheit))} · ${r.schritte.length} Schritte${warten ? ` · ${dauerWort(warten)} Wartezeit` : ""}</div>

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
              <a class="knopf symbol" href="#/bearbeiten/${r.id}" title="Bearbeiten">${ICON.stift}</a>
              <button class="symbol" data-a="teilen" title="Teilen">${ICON.teilen}</button>
              <button class="symbol" data-a="drucken" title="Drucken">${ICON.drucken}</button>
              <button class="symbol" data-a="kopieren" title="Als Text kopieren">${ICON.kopieren}</button>
              <button class="haupt klein" data-a="kochen">Mit dem Kochen beginnen</button>
            </div>
          </div>

          <h2 class="abschnitt">Zutaten</h2>
          <ul class="zutaten">
            ${r.zutaten.map((z) => {
              const t = zutatText(z, faktor, zustand.system);
              const opt = /optional/i.test(z.name) ? ' class="optional"' : "";
              return `<li${opt}>${t.menge ? `<b>${esc(t.menge)}</b> ` : ""}${esc(t.name)}</li>`;
            }).join("")}
          </ul>

          <h2 class="abschnitt">Schritte</h2>
          <ol class="schritte">
            ${r.schritte.map((s, i) => `
              <li>
                <span class="nr">${i + 1}</span>
                <div><span class="titel">${esc(s.titel)}:</span> ${textAufloesen(s.text, r.zutaten, faktor, zustand.system)}${
                  s.timer_sekunden ? ` <span class="chip" title="${esc(dauerWort(s.timer_sekunden))}">▶ ${dauerText(s.timer_sekunden)}</span>` : ""}</div>
              </li>`).join("")}
          </ol>

          ${r.notizen ? `<section class="notizen"><h3>Notizen</h3><p>${esc(r.notizen)}</p></section>` : ""}
          ${r.quelle_url ? `<div class="quelle">Quelle: <a href="${esc(r.quelle_url)}" target="_blank" rel="noopener">${esc(domain)}</a></div>` : ""}
        </div>
      </article>`;
  }

  function alsText() {
    const faktor = zustand.portionen / r.grund_portionen;
    const div = document.createElement("div");
    const zeilen = [r.titel, `Für ${einheitText(zustand.portionen, r.portionen_einheit)}`, "", "Zutaten:"];
    r.zutaten.forEach((z) => { const t = zutatText(z, faktor, zustand.system); zeilen.push(`- ${t.menge ? t.menge + " " : ""}${t.name}`); });
    zeilen.push("", "Schritte:");
    r.schritte.forEach((s, i) => { div.innerHTML = textAufloesen(s.text, r.zutaten, faktor, zustand.system); zeilen.push(`${i + 1}. ${s.titel}: ${div.textContent}`); });
    if (r.notizen) zeilen.push("", r.notizen);
    return zeilen.join("\n");
  }

  app.onclick = async (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.sys) { zustand.system = b.dataset.sys; localStorage.setItem("einheiten", zustand.system); return zeichnen(); }
    switch (b.dataset.a) {
      case "minus": zustand.portionen = Math.max(1, Math.ceil(zustand.portionen) - 1); break;
      case "plus": zustand.portionen = Math.floor(zustand.portionen) + 1; break;
      case "reset": zustand.portionen = r.grund_portionen; break;
      case "drucken": return window.print();
      case "kopieren":
        await navigator.clipboard.writeText(alsText()).then(() => hinweis("Rezept kopiert"), () => hinweis("Kopieren nicht möglich"));
        return;
      case "teilen":
        if (navigator.share) return navigator.share({ title: r.titel, text: alsText() }).catch(() => {});
        await navigator.clipboard.writeText(alsText()).then(() => hinweis("Teilen nicht verfügbar – Text kopiert"));
        return;
      case "kochen": return hinweis("Der Kochmodus kommt in Ausbaustufe 2.");
      default: return;
    }
    zeichnen();
    // gewählte Portionen merken (für Kochmodus/Einkauf, Abschnitt 4.2)
    api(`rezepte/${r.id}/portionen-merken?portionen=${zustand.portionen}`, { method: "POST" }).catch(() => {});
  };
  zeichnen();
}

// ---------- Import (Abschnitt 4.0, „Beim Import“) ----------
function zeigeImport() {
  app.onclick = null;
  app.innerHTML = `
    <a class="zurueck" href="#/">‹ Alle Rezepte</a>
    <div class="kopf"><h1>Aus Link importieren</h1></div>
    <form id="f">
      <label>Link zum Rezept
        <input name="url" type="url" required placeholder="https://…" autofocus>
      </label>
      <p class="feldhinweis">Funktioniert mit allen Seiten, die ihre Rezepte strukturiert anbieten (schema.org/Recipe) – das sind die meisten Rezeptseiten. Vor dem Speichern prüfst du alles im Editor.</p>
      <div><button class="haupt">Rezept laden</button></div>
      <p id="status"></p>
    </form>`;
  document.getElementById("f").onsubmit = async (ev) => {
    ev.preventDefault();
    const status = document.getElementById("status");
    const knopf = ev.target.querySelector("button");
    knopf.disabled = true;
    status.className = "laedt";
    status.textContent = "Lade und lese das Rezept aus …";
    try {
      const entwurf = await api("import/link", { method: "POST", body: { url: ev.target.url.value } });
      sessionStorage.setItem("entwurf", JSON.stringify(entwurf));
      location.hash = "#/entwurf";
    } catch (e) {
      status.className = "fehler";
      status.textContent = e.message;
      knopf.disabled = false;
    }
  };
}

// ---------- Editor ----------
function zeigeEditor(vorlage, ausImport = false) {
  app.onclick = null;
  const neu = !vorlage || !vorlage.id;
  const r = structuredClone(vorlage || {
    titel: "", beschreibung: "", notizen: "", grund_portionen: null, portionen_einheit: "Personen",
    bild: null, quelle_url: null, tags: [], zutaten: [], schritte: [],
  });
  if (!r.zutaten.length && !ausImport) r.zutaten.push({ id: "0001", menge: null, einheit: null, name: "" });
  if (!r.schritte.length && !ausImport) r.schritte.push({ id: "s1", titel: "", text: "" });
  const erkannt = ausImport ? r.grund_portionen : null;
  let bestaetigt = !ausImport;

  const naechsteZutatId = () => String(Math.max(0, ...r.zutaten.map((z) => +z.id || 0)) + 1).padStart(4, "0");
  const naechsteSchrittId = () => `s${Math.max(0, ...r.schritte.map((s) => +String(s.id).replace(/\D/g, "") || 0)) + 1}`;

  function portionenBlock() {
    if (!neu) {
      return `
        <div class="block portionen-block">
          <div class="frage">Grundrezept: für ${esc(einheitText(r.grund_portionen, r.portionen_einheit))}</div>
          <div class="grund-aktionen">
            <button type="button" data-a="korrigieren">Grundportionen korrigieren</button>
            <button type="button" data-a="umrechnen">Rezept auf neue Grundmenge umrechnen</button>
          </div>
          <label>Bezeichnung
            <select name="portionen_einheit">${PORTIONS_EINHEITEN.map((e) => `<option ${e === r.portionen_einheit ? "selected" : ""}>${e}</option>`).join("")}</select>
          </label>
        </div>`;
    }
    let banner = "";
    if (ausImport) {
      banner = erkannt
        ? `<div class="erkannt">Erkannt: <b>für ${esc(einheitText(erkannt, r.portionen_einheit))}</b>${r.portionen_quelle ? ` (Quelle: „${esc(r.portionen_quelle)}“)` : ""} – stimmt das?</div>`
        : `<div class="erkannt fehlt">Keine Portionsangabe gefunden. Bitte eintragen, für wie viele Personen die Mengen gedacht sind.</div>`;
    }
    return `
      <div class="block portionen-block">
        <div class="frage">Für wie viele ${esc(r.portionen_einheit)} ist dieses Rezept?</div>
        ${banner}
        <div class="portionen-zeile">
          <button type="button" data-a="p-minus" aria-label="Weniger">−</button>
          <input name="grund_portionen" type="number" min="1" step="1" inputmode="numeric" required
                 value="${r.grund_portionen ?? ""}" class="${r.grund_portionen ? "" : "pflicht-fehlt"}">
          <button type="button" data-a="p-plus" aria-label="Mehr">+</button>
          <select name="portionen_einheit">${PORTIONS_EINHEITEN.map((e) => `<option ${e === r.portionen_einheit ? "selected" : ""}>${e}</option>`).join("")}</select>
        </div>
        <p class="feldhinweis">Gib die Mengen der Zutaten genau für diese Anzahl ein.</p>
        ${ausImport ? `<label class="check"><input type="checkbox" name="bestaetigt" ${bestaetigt ? "checked" : ""}> Ja, die Mengen sind für diese Anzahl.</label>` : ""}
      </div>`;
  }

  function zutatZeile(z) {
    return `
      <div class="zeile-zutat" data-zid="${esc(z.id)}">
        <span class="id">{${esc(z.id)}}</span>
        <input data-f="menge" type="text" inputmode="decimal" placeholder="Menge" value="${z.menge ?? ""}">
        <select data-f="einheit">${EINHEITEN.map((e) => `<option value="${e}" ${e === (z.einheit || "") ? "selected" : ""}>${e || "Stück"}</option>`).join("")}</select>
        <input class="name" data-f="name" placeholder="Name, z. B. Zwiebel, fein gerieben" value="${esc(z.name)}">
        <button type="button" class="symbol" data-a="z-weg" title="Zutat entfernen">✕</button>
      </div>`;
  }

  function schrittBlock(s, i) {
    return `
      <div class="schritt-edit" data-sid="${esc(s.id)}">
        <div class="oben">
          <input data-f="titel" placeholder="Kurzer Titel, z. B. Köfte-Masse" value="${esc(s.titel)}">
          <input data-f="timer" type="number" min="0" step="1" placeholder="Timer (Min.)" value="${s.timer_sekunden ? Math.round(s.timer_sekunden / 60) : ""}" title="Timer in Minuten (leer = kein Timer)">
          <div>
            <button type="button" class="symbol" data-a="s-hoch" title="Nach oben" ${i === 0 ? "disabled" : ""}>↑</button>
            <button type="button" class="symbol" data-a="s-weg" title="Schritt entfernen">✕</button>
          </div>
        </div>
        <textarea data-f="text" placeholder="Anleitung. Mengen über die Knöpfe unten einfügen.">${esc(s.text)}</textarea>
        <details class="einfuegen-box"><summary>Menge einer Zutat einfügen</summary><div class="einfuegen">${r.zutaten.filter((z) => z.name).map((z) => `<button type="button" data-a="einfuegen" data-zid="${esc(z.id)}">+ ${esc(z.name.split(",")[0])}</button>`).join("")}</div></details>
        <div class="vorschau-text">${textAufloesen(s.text, r.zutaten, 1, "metrisch")}</div>
      </div>`;
  }

  // Formularwerte → r übernehmen (vor jedem Neuzeichnen)
  function einlesen() {
    const f = document.getElementById("f");
    if (!f) return;
    r.titel = f.titel.value.trim();
    r.beschreibung = f.beschreibung.value.trim();
    r.notizen = f.notizen.value.trim();
    r.bild = f.bild.value.trim() || null;
    r.quelle_url = f.quelle_url.value.trim() || null;
    r.portionen_einheit = f.portionen_einheit.value;
    if (f.grund_portionen) r.grund_portionen = f.grund_portionen.value ? parseInt(f.grund_portionen.value, 10) : null;
    if (f.bestaetigt) bestaetigt = f.bestaetigt.checked;
    f.querySelectorAll("[data-zid].zeile-zutat").forEach((row) => {
      const z = r.zutaten.find((x) => x.id === row.dataset.zid);
      const m = row.querySelector('[data-f="menge"]').value.trim().replace(",", ".");
      z.menge = m === "" ? null : Number(m);
      z.einheit = row.querySelector('[data-f="einheit"]').value || null;
      z.name = row.querySelector('[data-f="name"]').value.trim();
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
      <form id="f" novalidate>
        <label>Titel <input name="titel" required value="${esc(r.titel)}" placeholder="z. B. İzmir Köfte"></label>
        ${portionenBlock()}
        <label>Beschreibung (ein Satz) <input name="beschreibung" value="${esc(r.beschreibung)}"></label>

        <div class="block">
          <h2>Zutaten</h2>
          ${r.zutaten.map(zutatZeile).join("")}
          <div><button type="button" data-a="z-neu">+ Zutat</button></div>
          <p class="feldhinweis">Stückzutaten ohne Einheit, Zählwort in den Namen („2 | Knoblauchzehen, gepresst“). Zusatzinfos nach Komma.</p>
        </div>

        <div class="block">
          <h2>Schritte</h2>
          ${r.schritte.map(schrittBlock).join("")}
          <div><button type="button" data-a="s-neu">+ Schritt</button></div>
        </div>

        <label>Notizen <textarea name="notizen" rows="3">${esc(r.notizen)}</textarea></label>
        <label>Bild-Adresse (optional, nur eigene Fotos oder Bild der Quelle) <input name="bild" value="${esc(r.bild || "")}"></label>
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
    f.addEventListener("change", (ev) => { if (ev.target.dataset.f === "name") { einlesen(); zeichnen(); } });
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
      case "korrigieren": return grundDialog(false);
      case "umrechnen": return grundDialog(true);
      case "loeschen":
        if (!confirm(`„${r.titel}“ wirklich löschen?`)) return;
        await api(`rezepte/${r.id}`, { method: "DELETE" });
        hinweis("Rezept gelöscht");
        location.hash = "#/";
        return;
      default: return;
    }
    zeichnen();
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
        <input id="neuP" type="number" min="1" step="1" value="${r.grund_portionen}"> <span>${esc(r.portionen_einheit)}</span>
      </div>
      <div class="beispiele" id="bsp">Bisher: für ${esc(einheitText(r.grund_portionen, r.portionen_einheit))}</div>
      <div class="knoepfe"><button type="button" id="abbr">Abbrechen</button><button type="button" class="haupt" id="ok">Übernehmen</button></div>`;
    const feld = dlg.querySelector("#neuP"), bsp = dlg.querySelector("#bsp");
    const vorschau = async () => {
      const n = parseInt(feld.value, 10);
      if (!(n >= 1)) { bsp.textContent = "Bitte eine ganze Zahl ab 1 eingeben."; return; }
      let text = `${einheitText(r.grund_portionen, r.portionen_einheit)} → ${einheitText(n, r.portionen_einheit)}`;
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
    delete daten.portionen_quelle; delete daten.quelle_domain;
    try {
      const gespeichert = neu
        ? await api("rezepte", { method: "POST", body: daten })
        : await api(`rezepte/${r.id}`, { method: "PUT", body: daten });
      sessionStorage.removeItem("entwurf");
      hinweis("Gespeichert");
      location.hash = `#/rezept/${gespeichert.id}`;
    } catch (e) {
      zeichnen(e.message);
    }
  }

  if (ausImport && !vorlage) { location.hash = "#/import"; return; }
  zeichnen();
}

// ---------- PWA ----------
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
route();
