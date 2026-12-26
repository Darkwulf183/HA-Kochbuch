// Stufe 4: Wochenplan und Einkauf für mehrere Rezepte (CLAUDE.md 4.2 „Mehrere Rezepte“, 7).
import { esc, zahlDe, einkaufRunden, runden } from "./mengen.js";
import { api, hinweis, einstellungen, appInfo, ohneHA, druckeEinkaufsliste, teilen, kopierenOderZeigen, lebensmittelDaten, nachAbteilung, hilfeKnopf } from "./hilfen.js";
import { istGrundvorrat } from "./einkauf.js";

const app = document.getElementById("app");
const MAHLZEITEN = ["Frühstück", "Mittagessen", "Abendessen"];
const TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];

const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const montag = (d) => { const x = new Date(d); x.setHours(12, 0, 0, 0); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x; };
const plusTage = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
const datumKurz = (d) => d.toLocaleDateString("de-DE", { day: "numeric", month: "numeric" });

export async function zeigeWochenplan(startIso) {
  const start = montag(startIso ? new Date(startIso + "T12:00") : new Date());
  const ende = plusTage(start, 6);
  const bereich = `von=${iso(start)}&bis=${iso(ende)}`;
  const [eintraege, rezepte, info, e] = await Promise.all([api(`plan?${bereich}`), api("rezepte"), appInfo(), einstellungen()]);
  // 2.0: Tagesbilanz (Kalorien gegen Tagesziel) und Kochstart je Gericht
  let bilanz = { tage: {}, ziel: {} }, kochstart = [];
  async function zusatzLaden() {
    [bilanz, kochstart] = await Promise.all([api(`plan/bilanz?${bereich}`).catch(() => bilanz), api(`plan/kochstart?${bereich}`).catch(() => [])]);
  }
  await zusatzLaden();
  const uhr = (isoZeit) => isoZeit.slice(11, 16);
  const ohne = ohneHA(info);
  const heute = iso(new Date());
  let offenFuer = null; // Datum, für das das Hinzufügen-Formular offen ist

  function zeichnen() {
    const mitRezept = eintraege.filter((e) => e.rezept_id && e.rezept_titel);
    app.innerHTML = `
      <a class="zurueck" href="#/">‹ Alle Rezepte</a>
      <div class="kopf">
        <h1>Wochenplan</h1>
        <div class="aktionen">
          ${hilfeKnopf("wochenplan")}
          <a class="knopf symbol" href="#/plan/${iso(plusTage(start, -7))}" aria-label="Vorige Woche">‹</a>
          <a class="knopf" href="#/plan">Diese Woche</a>
          <a class="knopf symbol" href="#/plan/${iso(plusTage(start, 7))}" aria-label="Nächste Woche">›</a>
        </div>
      </div>
      <p class="feldhinweis">${datumKurz(start)} – ${ende.toLocaleDateString("de-DE")}</p>
      <div class="woche">
        ${TAGE.map((tag, i) => {
          const d = iso(plusTage(start, i));
          const liste = eintraege.filter((e) => e.datum === d).sort((a, b) => MAHLZEITEN.indexOf(a.mahlzeit) - MAHLZEITEN.indexOf(b.mahlzeit));
          const b = bilanz.tage[d];
          const ziel = bilanz.ziel?.kcal;
          const kcal = b && b.mahlzeiten.length ? `<span class="tag-kcal ${ziel && b.kcal > ziel * 1.1 ? "drueber" : ""}" title="pro Person, eine Portion je Mahlzeit">${b.kcal} kcal${ziel ? ` / ${ziel}` : ""}</span>` : "";
          return `<section class="tag ${d === heute ? "heute" : ""}">
            <h2>${tag} <span>${datumKurz(plusTage(start, i))}</span>${kcal}</h2>
            ${liste.map((e) => `
              <div class="plan-eintrag">
                ${e.bild ? `<img src="${esc(e.bild)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : ""}
                <div>
                  <span class="feldhinweis">${esc(e.mahlzeit)}</span>
                  ${e.rezept_titel ? `<a href="#/rezept/${e.rezept_id}">${esc(e.anzeige)}</a>` : `<b>${esc(e.anzeige)}</b>`}
                  ${e.portionen ? `<span class="feldhinweis">für ${zahlDe(e.portionen)} ${esc(e.portionen_einheit || "Personen")}</span>` : ""}
                  ${(() => { const k = kochstart.find((x) => x.plan_id === e.id); return k
                    ? `<span class="feldhinweis kochstart">Essen ${uhr(k.essen)} · anfangen ${uhr(k.start)}${k.eigene_zeit ? "" : " (geschätzt)"}</span>`
                    : `<span class="feldhinweis">${esc(e.essenszeit || "")}</span>`; })()}
                </div>
                <button class="mini" data-a="weg" data-id="${e.id}" aria-label="Aus dem Plan entfernen">✕</button>
              </div>`).join("")}
            ${offenFuer === d ? formular(d) : `<button class="klein" data-a="neu" data-d="${d}">+ Gericht</button>`}
          </section>`;
        }).join("")}
      </div>
      <div class="block">
        <button class="haupt breit" data-a="einkaufen" ${mitRezept.length ? "" : "disabled"}>Für diese Woche einkaufen (${mitRezept.length} ${mitRezept.length === 1 ? "Rezept" : "Rezepte"})</button>
      </div>
      ${ohne ? "" : `<details class="block" id="kalender"><summary>Im Home-Assistant-Kalender anzeigen</summary><div id="kal-info"><p class="laedt">…</p></div></details>`}`;
    document.getElementById("kalender")?.addEventListener("toggle", kalenderInfo);
  }

  function formular(d) {
    return `<form class="plan-form" data-d="${d}">
      <select name="rezept"><option value="">– Rezept wählen –</option>${rezepte.map((r) => `<option value="${r.id}">${esc(r.titel)}</option>`).join("")}<option value="frei">Freier Text …</option></select>
      <input name="titel" placeholder="z. B. Pizza bestellen" hidden>
      <div class="zeile">
        <select name="mahlzeit">${MAHLZEITEN.map((m) => `<option ${m === "Abendessen" ? "selected" : ""}>${m}</option>`).join("")}</select>
        <label class="klein-label">für <input name="portionen" type="number" min="1" step="1" inputmode="numeric" placeholder="–"> Pers.</label>
      </div>
      <div class="zeile"><label class="klein-label">Essen um <input name="uhrzeit" type="time" placeholder="${esc(e.essenszeiten?.Abendessen || "")}"></label>
        <span class="feldhinweis">leer = Standard aus den Einstellungen</span></div>
      <div class="zeile"><button type="submit" class="haupt klein">Eintragen</button><button type="button" class="klein" data-a="abbrechen">Abbrechen</button></div>
    </form>`;
  }

  app.onclick = async (ev) => {
    const b = ev.target.closest("[data-a]");
    if (!b) return;
    if (b.dataset.a === "neu") { offenFuer = b.dataset.d; zeichnen(); app.querySelector(".plan-form select")?.focus(); }
    else if (b.dataset.a === "abbrechen") { offenFuer = null; zeichnen(); }
    else if (b.dataset.a === "weg") {
      await api(`plan/${b.dataset.id}`, { method: "DELETE" });
      eintraege.splice(eintraege.findIndex((e) => e.id === +b.dataset.id), 1);
      await zusatzLaden();
      zeichnen();
    } else if (b.dataset.a === "kopie") {
      kopierenOderZeigen("Kalender-Adresse", b.dataset.url, "Adresse kopiert");
    } else if (b.dataset.a === "einkaufen") {
      oeffneEinkaufMehrere(eintraege.filter((e) => e.rezept_id && e.rezept_titel), `Woche ab ${datumKurz(start)}`);
    }
  };
  app.onchange = (ev) => {
    if (ev.target.name === "rezept") {
      const f = ev.target.form;
      f.titel.hidden = ev.target.value !== "frei";
      const r = rezepte.find((x) => x.id === +ev.target.value);
      if (r && !f.portionen.value) f.portionen.value = r.zuletzt_gewaehlte_portionen || r.grund_portionen;
    }
  };
  app.onsubmit = async (ev) => {
    ev.preventDefault();
    const f = ev.target;
    const frei = f.rezept.value === "frei";
    if (!f.rezept.value || (frei && !f.titel.value.trim())) return hinweis("Bitte ein Rezept wählen oder einen Text eintragen.");
    try {
      const neu = await api("plan", { method: "POST", body: {
        datum: f.dataset.d, mahlzeit: f.mahlzeit.value, rezept_id: frei ? null : +f.rezept.value,
        titel: frei ? f.titel.value.trim() : "", portionen: f.portionen.value ? +f.portionen.value : null,
        uhrzeit: f.uhrzeit.value || null } });
      eintraege.push(neu);
      offenFuer = null;
      await zusatzLaden();
      zeichnen();
    } catch (err) { hinweis(err.message); }
  };
  async function kalenderInfo(ev) {
    if (!ev.target.open) return;
    const k = await api("plan/kalender-adresse");
    document.getElementById("kal-info").innerHTML = `
      <p>Der Wochenplan steht als Kalender-Abo bereit. In Home Assistant:
      <b>Einstellungen → Geräte &amp; Dienste → Integration hinzufügen → „Remote Calendar“</b>, Name „Wochenplan“ und diese Adresse eintragen:</p>
      <p><code class="kopierbar">${esc(k.url || "(Adresse nicht ermittelbar)")}</code> <button class="klein" data-a="kopie" data-url="${esc(k.url)}">Kopieren</button></p>
      <p class="feldhinweis">${k.addon ? "Die Adresse funktioniert innerhalb von Home Assistant (internes Add-on-Netz)." : "Home Assistant muss diesen Rechner unter der Adresse erreichen können."}
      Die Gerichte stehen zur eingestellten Essenszeit im Kalender (änderbar in den Einstellungen oder je Eintrag). Home Assistant holt Änderungen regelmäßig ab.</p>`;
  }
  zeichnen();
}

// ---------- Einkaufsfenster für mehrere Rezepte ----------
// Gleiche Zutat (Name vor Komma/Klammer) mit gleicher Einheit wird zusammengerechnet;
// g/kg und ml/l werden dafür vereinheitlicht. Verschiedene Einheiten = getrennte Zeilen.
const BASIS = { g: ["g", 1], kg: ["g", 1000], ml: ["ml", 1], l: ["ml", 1000] };
const kern = (name) => name.split(/[,(]/)[0].trim();

export async function oeffneEinkaufMehrere(planEintraege, anlass) {
  const [e, LM] = await Promise.all([einstellungen(true), lebensmittelDaten().catch(() => null)]);
  const sortiert = e.einkauf_nach_abteilung !== false && LM;
  // gleiche Rezepte (z. B. zweimal Köfte) zusammenfassen
  const posten = [];
  for (const p of planEintraege) {
    const r = await api(`rezepte/${p.rezept_id}`);
    const portionen = p.portionen || r.zuletzt_gewaehlte_portionen || r.grund_portionen;
    const da = posten.find((x) => x.r.id === r.id);
    if (da) da.portionen += portionen; else posten.push({ r, portionen });
  }
  const ohne = ohneHA(await appInfo());
  const z = { aufrunden: e.einkauf_aufrunden, liste: e.einkauf_zielliste, listen: null, listenFehler: "", ab: new Set(), init: false };

  const huelle = document.createElement("div");
  huelle.className = "sheet-huelle";
  huelle.innerHTML = '<div class="sheet" role="dialog" aria-modal="true" aria-label="Einkaufen"></div>';
  document.body.appendChild(huelle);
  const sheet = huelle.firstChild;
  requestAnimationFrame(() => huelle.classList.add("offen"));
  if (ohne) z.listen = [];
  else api("ha/entitaeten?praefix=todo.").then((l) => { z.listen = l; if (!z.liste && l.length) z.liste = l[0].entity_id; zeichnen(); })
    .catch((err) => { z.listen = []; z.listenFehler = err.message; zeichnen(); });

  function gesamt() {
    const zeilen = new Map();
    for (const { r, portionen } of posten) {
      const f = portionen / r.grund_portionen;
      for (const x of r.zutaten) {
        const [einheit, mal] = BASIS[x.einheit] || [x.einheit || "", 1];
        // 2.0: gleiche Lebensmittel-Zuordnung zählt als gleiche Zutat („Zwiebel“ + „Zwiebeln, gewürfelt“)
        const schluessel = `${x.lebensmittel || kern(x.name).toLowerCase()}|${einheit}`;
        const abteilung = (x.lebensmittel && LM?.nach[x.lebensmittel]?.abteilung) || "sonstiges";
        const zeile = zeilen.get(schluessel) || { schluessel, name: zeilen.has(schluessel) ? "" : x.name, einheit, menge: null, genau: true, rezepte: [], abteilung };
        if (!zeile.name) zeile.name = x.name;
        if (x.menge !== null && x.menge !== undefined) { zeile.menge = (zeile.menge || 0) + x.menge * mal * f; if (Math.abs(f - 1) > 1e-9) zeile.genau = false; }
        if (!zeile.rezepte.includes(r.titel)) zeile.rezepte.push(r.titel);
        if (zeile.rezepte.length > 1) zeile.name = kern(zeile.name); // Zusatz wie „fein gerieben“ passt nicht mehr für alle
        zeilen.set(schluessel, zeile);
      }
    }
    const liste = [...zeilen.values()];
    if (!z.init) { liste.forEach((x) => { if (istGrundvorrat(x.name, e.grundvorrat)) z.ab.add(x.schluessel); }); z.init = true; }
    return liste.map((x) => {
      const pseudo = { menge: x.menge === null || x.genau ? x.menge : runden(x.menge, x.einheit), einheit: x.einheit || undefined };
      const g = z.aufrunden ? einkaufRunden(pseudo, 1, "metrisch") : (() => { const a = einkaufRunden(pseudo, 1, "metrisch"); return { ...a, menge: a.exakt ?? a.menge }; })();
      const menge = g.menge === null || g.menge === undefined ? "" : `${zahlDe(g.menge, false)}${g.einheit ? " " + g.einheit : ""}`;
      const exakt = z.aufrunden && g.exakt !== undefined && g.exakt !== g.menge ? `${zahlDe(g.exakt, false)}${g.einheit ? " " + g.einheit : ""} für die Rezepte` : "";
      return { ...x, text: `${menge ? menge + " " : ""}${x.name}`, mengeText: menge, exakt, vorrat: istGrundvorrat(x.name, e.grundvorrat) };
    });
  }

  function zeichnen() {
    const liste = gesamt();
    const n = liste.filter((x) => !z.ab.has(x.schluessel)).length;
    sheet.innerHTML = `
      <div class="sheet-griff"></div>
      <div class="sheet-kopf"><div><h2>Einkaufen</h2><span class="feldhinweis">${esc(anlass)} · ${posten.length} ${posten.length === 1 ? "Rezept" : "Rezepte"}</span></div>
        <button class="rund" data-a="zu" aria-label="Schließen">✕</button></div>
      <div class="mehrere">${posten.map((p, i) => `
        <div class="gruppe"><span>${esc(p.r.titel)}</span>
          <div class="regler"><button data-a="minus" data-i="${i}" ${p.portionen <= 1 ? "disabled" : ""}>−</button><span class="zahl">${zahlDe(p.portionen)}</span><button data-a="plus" data-i="${i}">+</button><span class="feldhinweis">${esc(p.r.portionen_einheit)}</span></div></div>`).join("")}
      </div>
      <label class="check"><input type="checkbox" data-a="aufrunden" ${z.aufrunden ? "checked" : ""}> Einkaufsgerecht aufrunden</label>
      <div class="e-liste">${(sortiert ? nachAbteilung(liste, LM.info) : [["", liste]]).map(([abt, teil]) => `${abt ? `<h3 class="abteilung">${esc(abt)}</h3>` : ""}${teil.map((x) => `
        <label class="e-zeile ${z.ab.has(x.schluessel) ? "aus" : ""} ${x.vorrat ? "vorrat" : ""}">
          <input type="checkbox" data-k="${esc(x.schluessel)}" ${z.ab.has(x.schluessel) ? "" : "checked"}>
          <span>${x.mengeText ? `<b>${esc(x.mengeText)}</b> ` : ""}${esc(x.name)}
            ${x.exakt ? `<small>${esc(x.exakt)}</small>` : ""}${x.rezepte.length > 1 ? `<small>${esc(x.rezepte.join(" + "))}</small>` : ""}${x.vorrat ? "<small>Grundvorrat</small>" : ""}</span>
        </label>`).join("")}`).join("")}</div>
      <div class="sheet-fuss">
        ${ohne ? "" : z.listen === null ? '<p class="laedt">Lade Einkaufslisten aus Home Assistant …</p>'
          : z.listen.length ? `<label>Einkaufsliste <select id="liste">${z.listen.map((l) => `<option value="${esc(l.entity_id)}" ${l.entity_id === z.liste ? "selected" : ""}>${esc(l.name)}</option>`).join("")}</select></label>
            <p class="feldhinweis">Steht eine Zutat schon auf der Liste, wird die Menge ergänzt.</p>`
          : `<p class="feldhinweis">${esc(z.listenFehler || "Keine To-do-Liste in Home Assistant gefunden.")} Teilen geht trotzdem.</p>`}
        ${ohne ? "" : `<button class="haupt breit" data-a="senden" ${!n || !z.listen?.length ? "disabled" : ""}>${n} ${n === 1 ? "Zutat" : "Zutaten"} auf die Einkaufsliste</button>`}
        <div class="knopfzeile zwei"><button class="${ohne ? "haupt" : ""}" data-a="drucken" ${!n ? "disabled" : ""}>${ohne ? `${n} ${n === 1 ? "Zutat" : "Zutaten"} drucken` : "Drucken"}</button>
          <button data-a="teilen" ${!n ? "disabled" : ""}>${ohne ? "Kopieren / teilen" : "Als Text teilen"}</button></div>
      </div>`;
  }

  const auswahl = () => gesamt().filter((x) => !z.ab.has(x.schluessel));
  const taste = (ev) => { if (ev.key === "Escape") schliessen(); };
  const schliessen = () => {
    huelle.classList.remove("offen"); setTimeout(() => huelle.remove(), 250);
    document.removeEventListener("keydown", taste); window.removeEventListener("hashchange", schliessen);
  };
  document.addEventListener("keydown", taste);
  window.addEventListener("hashchange", schliessen);

  huelle.addEventListener("click", async (ev) => {
    if (ev.target === huelle) return schliessen();
    const cb = ev.target.closest("input[data-k]");
    if (cb) { cb.checked ? z.ab.delete(cb.dataset.k) : z.ab.add(cb.dataset.k); return zeichnen(); }
    const b = ev.target.closest("[data-a]");
    if (!b) return;
    const p = posten[+b.dataset.i];
    switch (b.dataset.a) {
      case "zu": return schliessen();
      case "minus": p.portionen = Math.max(1, Math.ceil(p.portionen) - 1); break;
      case "plus": p.portionen = Math.floor(p.portionen) + 1; break;
      case "aufrunden": z.aufrunden = b.checked; break;
      case "senden": {
        z.liste = document.getElementById("liste")?.value || z.liste;
        b.disabled = true;
        try {
          const beschreibung = `für ${anlass}: ${posten.map((x) => x.r.titel).join(", ")}`;
          const erg = await api("einkauf", { method: "POST", body: {
            liste: z.liste, eintraege: auswahl().map((x) => ({ text: x.text, beschreibung: x.rezepte.length > 1 ? `für ${x.rezepte.join(" + ")}` : beschreibung })),
            rezepte: posten.map((x) => ({ id: x.r.id, portionen: x.portionen })) } });
          hinweis(`${erg.anzahl} neu auf der Einkaufsliste${erg.ergaenzt ? `, ${erg.ergaenzt} ergänzt` : ""}`);
          return schliessen();
        } catch (err) { hinweis(err.message); b.disabled = false; return; }
      }
      case "drucken":
        druckeEinkaufsliste({ titel: anlass, unterzeile: posten.map((x) => `${x.r.titel} (${zahlDe(x.portionen)} ${x.r.portionen_einheit})`).join(", "),
          zeilen: auswahl().map((x) => ({ menge: x.mengeText, name: x.name, abteilung: x.abteilung, hinweis: x.rezepte.length > 1 ? x.rezepte.join(" + ") : "" })),
          abteilungen: sortiert ? LM.info : null });
        return;
      case "teilen": {
        const text = `Einkauf ${anlass} (${posten.map((x) => `${x.r.titel} ${zahlDe(x.portionen)}×`).join(", ")}):\n` + auswahl().map((x) => `- ${x.text}`).join("\n");
        await teilen("Einkaufsliste", text);
        return;
      }
      default: return;
    }
    zeichnen();
  });
  zeichnen();
}
