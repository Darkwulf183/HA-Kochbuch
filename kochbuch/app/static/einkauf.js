// Einkaufsfenster (CLAUDE.md 4.2): schnell für mehr oder weniger Personen umrechnen.
import { esc, zahlDe, zutatText, einkaufRunden } from "./mengen.js";
import { api, hinweis, einstellungen, appInfo, ohneHA, druckeEinkaufsliste, teilen, lebensmittelDaten, nachAbteilung, hilfeKnopf } from "./hilfen.js";

const GRUPPEN = [
  ["erwachsen", "Erwachsene"], ["1-3", "Kinder 1–3 J."], ["4-6", "Kinder 4–6 J."],
  ["7-9", "Kinder 7–9 J."], ["10-12", "Kinder 10–12 J."], ["13+", "Jugendliche 13+"],
];
const KURZ = { "1-3": "1–3", "4-6": "4–6", "7-9": "7–9", "10-12": "10–12", "13+": "13+" };

const kern = (name) => name.split(/[,(]/)[0].trim().toLowerCase();

export function istGrundvorrat(name, grundvorrat) {
  const k = kern(name);
  return grundvorrat.some((g) => {
    const x = g.trim().toLowerCase();
    return x && (k === x || k.startsWith(x + " ") || k.endsWith(" " + x));
  });
}

export async function oeffneEinkauf(r, beiAenderung) {
  const [e, info, LM] = await Promise.all([einstellungen(true), appInfo(), lebensmittelDaten().catch(() => null)]);
  // 2.0: Abteilung im Laden aus der Lebensmittel-Datenbank (Einkaufsliste sortiert)
  const abteilung = (x) => (x.lebensmittel && LM?.nach[x.lebensmittel]?.abteilung) || "sonstiges";
  const sortiert = e.einkauf_nach_abteilung !== false && LM;
  const ohne = ohneHA(info);
  const z = {
    modus: "personen",
    portionen: r.zuletzt_gewaehlte_portionen || r.grund_portionen,
    gruppen: { erwachsen: 2, "1-3": 0, "4-6": 0, "7-9": 0, "10-12": 0, "13+": 0 },
    aufrunden: e.einkauf_aufrunden,
    liste: e.einkauf_zielliste,
    listen: null,
    listenFehler: "",
    auswahl: new Set(r.zutaten.filter((x) => !istGrundvorrat(x.name, e.grundvorrat)).map((x) => x.id)),
    profilName: null,
  };
  const grundvorrat = new Set(r.zutaten.filter((x) => istGrundvorrat(x.name, e.grundvorrat)).map((x) => x.id));

  const huelle = document.createElement("div");
  huelle.className = "sheet-huelle";
  huelle.innerHTML = '<div class="sheet" role="dialog" aria-modal="true" aria-label="Einkaufen"></div>';
  document.body.appendChild(huelle);
  const sheet = huelle.firstChild;
  requestAnimationFrame(() => huelle.classList.add("offen"));

  if (ohne) z.listen = [];
  else api("ha/entitaeten?praefix=todo.").then((l) => { z.listen = l; if (!z.liste && l.length) z.liste = l[0].entity_id; zeichnen(); })
    .catch((err) => { z.listen = []; z.listenFehler = err.message; zeichnen(); });

  const gruppenSumme = () => Object.entries(z.gruppen).reduce((s, [g, n]) => s + n * (e.altersfaktoren[g] ?? 1), 0);
  const portionen = () => (z.modus === "gruppen" ? gruppenSumme() : z.portionen);
  const faktor = () => portionen() / r.grund_portionen;

  function zeile(x) {
    const an = z.auswahl.has(x.id);
    let menge, exakt = "";
    if (z.aufrunden) {
      const g = einkaufRunden(x, faktor(), "metrisch");
      menge = g.menge === null ? "" : `${zahlDe(g.menge)}${g.einheit ? " " + g.einheit : ""}`;
      if (g.exakt !== undefined && g.exakt !== g.menge) exakt = `${zahlDe(g.exakt)}${g.einheit ? " " + g.einheit : ""} für das Rezept`;
    } else {
      menge = zutatText(x, faktor(), "metrisch").menge;
    }
    return `<label class="e-zeile ${an ? "" : "aus"} ${grundvorrat.has(x.id) ? "vorrat" : ""}">
        <input type="checkbox" data-id="${esc(x.id)}" ${an ? "checked" : ""}>
        <span>${menge ? `<b>${esc(menge)}</b> ` : ""}${esc(x.name)}${exakt ? `<small>${esc(exakt)}</small>` : ""}${grundvorrat.has(x.id) ? "<small>Grundvorrat</small>" : ""}</span>
      </label>`;
  }

  function erklaerung() {
    const erw = z.gruppen.erwachsen, kinder = GRUPPEN.slice(1).filter(([g]) => z.gruppen[g] > 0);
    const anzahlKinder = kinder.reduce((s, [g]) => s + z.gruppen[g], 0);
    let t = `${erw} Erwachsene`;
    if (anzahlKinder) t += ` + ${anzahlKinder} ${anzahlKinder === 1 ? "Kind" : "Kinder"} (${kinder.map(([g]) => KURZ[g]).join(" und ")} J.)`;
    return t;
  }

  function profilHinweis() {
    const alt = e.haushalt_profile.find((p) => p.letzte_pruefung && Date.now() - Date.parse(p.letzte_pruefung) > 365 * 864e5);
    return alt ? `<p class="erkannt">Profil „${esc(alt.name)}“: Passt die Altersgruppe noch? <button class="klein" data-a="profil-ok" data-name="${esc(alt.name)}">Ja, passt</button></p>` : "";
  }

  function zeichnen() {
    const n = z.auswahl.size;
    const p = portionen();
    sheet.innerHTML = `
      <div class="sheet-griff"></div>
      <div class="sheet-kopf">
        <div><h2>${esc(r.titel)}</h2><span class="feldhinweis">Grundrezept: ${zahlDe(r.grund_portionen)} ${esc(r.portionen_einheit)}</span></div>
        <div class="aktionen">${hilfeKnopf("einkauf")}<button class="rund" data-a="zu" aria-label="Schließen">✕</button></div>
      </div>
      ${r.portionen_einheit === "Personen" || r.portionen_einheit === "Portionen" ? `
      <div class="umschalter breit" role="group">
        <button data-a="modus" data-m="personen" class="${z.modus === "personen" ? "aktiv" : ""}">${esc(r.portionen_einheit)}</button>
        <button data-a="modus" data-m="gruppen" class="${z.modus === "gruppen" ? "aktiv" : ""}">Erwachsene + Kinder</button>
      </div>` : ""}
      ${z.modus === "personen" ? `
        <div class="schnellwahl">${[1, 2, 4, 6, 8, 10].map((x) => `<button data-a="schnell" data-n="${x}" class="${x === z.portionen ? "aktiv" : ""}">${x}</button>`).join("")}</div>
        <div class="regler gross"><button data-a="minus" ${z.portionen <= 1 ? "disabled" : ""}>−</button><span class="zahl">${zahlDe(z.portionen)}</span><button data-a="plus">+</button><span>${esc(r.portionen_einheit)}</span></div>
      ` : `
        ${e.haushalt_profile.length ? `<div class="schnellwahl">${e.haushalt_profile.map((pr) => `<button data-a="profil" data-name="${esc(pr.name)}">${esc(pr.name)}</button>`).join("")}</div>` : ""}
        ${profilHinweis()}
        <div class="gruppen">${GRUPPEN.map(([g, name]) => `
          <div class="gruppe"><span>${name}</span><span class="feldhinweis">× ${zahlDe(e.altersfaktoren[g] ?? 1)}</span>
            <div class="regler"><button data-a="g-minus" data-g="${g}" ${z.gruppen[g] <= 0 ? "disabled" : ""}>−</button><span class="zahl">${z.gruppen[g]}</span><button data-a="g-plus" data-g="${g}">+</button></div></div>`).join("")}
        </div>
        <div class="gruppen-summe"><b>≈ ${zahlDe(Math.round(p * 2) / 2)} Portionen</b><span class="feldhinweis">${esc(erklaerung())}</span></div>
        ${z.profilName === null ? `<button class="klein" data-a="profil-neu">Als Haushalt speichern</button>` : `
          <div class="profil-neu"><input id="profilname" placeholder="z. B. Familie" value="${esc(z.profilName)}"><button class="klein haupt" data-a="profil-speichern">Speichern</button></div>`}
        <p class="feldhinweis">Die Faktoren sind Richtwerte nach dem ungefähren Energiebedarf, keine Ernährungsempfehlung. Anpassen in den Einstellungen.</p>
      `}
      <label class="check"><input type="checkbox" data-a="aufrunden" ${z.aufrunden ? "checked" : ""}> Einkaufsgerecht aufrunden</label>
      <div class="e-liste">${sortiert
        ? nachAbteilung(r.zutaten.map((x) => ({ ...x, abteilung: abteilung(x) })), LM.info).map(([name, l]) => `<h3 class="abteilung">${esc(name)}</h3>${l.map(zeile).join("")}`).join("")
        : r.zutaten.map(zeile).join("")}</div>
      <div class="sheet-fuss">
        ${ohne ? "" : z.listen === null ? '<p class="laedt">Lade Einkaufslisten aus Home Assistant …</p>'
          : z.listen.length ? `<label>Einkaufsliste <select id="liste">${z.listen.map((l) => `<option value="${esc(l.entity_id)}" ${l.entity_id === z.liste ? "selected" : ""}>${esc(l.name)}</option>`).join("")}</select></label>`
          : `<p class="feldhinweis">${esc(z.listenFehler || "Keine To-do-Liste in Home Assistant gefunden.")} Teilen geht trotzdem.</p>`}
        ${ohne ? "" : `<button class="haupt breit" data-a="senden" ${!n || !z.listen?.length ? "disabled" : ""}>${n} ${n === 1 ? "Zutat" : "Zutaten"} auf die Einkaufsliste</button>`}
        <div class="knopfzeile zwei"><button class="${ohne ? "haupt" : ""}" data-a="drucken" ${!n ? "disabled" : ""}>${ohne ? `${n} ${n === 1 ? "Zutat" : "Zutaten"} drucken` : "Drucken"}</button>
          <button data-a="teilen" ${!n ? "disabled" : ""}>${ohne ? "Kopieren / teilen" : "Als Text teilen"}</button></div>
      </div>`;
  }

  function ausgewaehlt() {
    return r.zutaten.filter((x) => z.auswahl.has(x.id)).map((x) => {
      let menge;
      if (z.aufrunden) { const g = einkaufRunden(x, faktor(), "metrisch"); menge = g.menge === null ? "" : `${zahlDe(g.menge)}${g.einheit ? " " + g.einheit : ""}`; }
      else menge = zutatText(x, faktor(), "metrisch").menge;
      return { menge, name: x.name, abteilung: abteilung(x) };
    });
  }

  function eintraege() {
    const p = portionen();
    const beschreibung = `für ${r.titel}, ${zahlDe(Math.round(p * 2) / 2)} ${r.portionen_einheit}`;
    return ausgewaehlt().map(({ menge, name }) => ({ text: `${menge ? menge + " " : ""}${name}`, beschreibung }));
  }

  function schliessen() {
    huelle.classList.remove("offen");
    setTimeout(() => huelle.remove(), 250);
    document.removeEventListener("keydown", esc_);
    window.removeEventListener("hashchange", schliessen);
  }
  const esc_ = (ev) => { if (ev.key === "Escape") schliessen(); };
  document.addEventListener("keydown", esc_);
  window.addEventListener("hashchange", schliessen);

  huelle.addEventListener("click", async (ev) => {
    if (ev.target === huelle) return schliessen();
    const cb = ev.target.closest("input[type=checkbox][data-id]");
    if (cb) { cb.checked ? z.auswahl.add(cb.dataset.id) : z.auswahl.delete(cb.dataset.id); return zeichnen(); }
    const b = ev.target.closest("[data-a]");
    if (!b) return;
    switch (b.dataset.a) {
      case "zu": return schliessen();
      case "modus": z.modus = b.dataset.m; break;
      case "schnell": z.portionen = +b.dataset.n; break;
      case "minus": z.portionen = Math.max(1, Math.ceil(z.portionen) - 1); break;
      case "plus": z.portionen = Math.floor(z.portionen) + 1; break;
      case "g-minus": z.gruppen[b.dataset.g] = Math.max(0, z.gruppen[b.dataset.g] - 1); break;
      case "g-plus": z.gruppen[b.dataset.g] += 1; break;
      case "aufrunden": z.aufrunden = b.checked; break;
      case "profil": { const pr = e.haushalt_profile.find((x) => x.name === b.dataset.name); if (pr) z.gruppen = { ...z.gruppen, ...pr.gruppen }; break; }
      case "profil-neu": z.profilName = ""; break;
      case "profil-speichern": {
        const name = document.getElementById("profilname").value.trim();
        if (!name) return;
        const profile = e.haushalt_profile.filter((x) => x.name !== name);
        profile.push({ name, gruppen: { ...z.gruppen }, letzte_pruefung: new Date().toISOString() });
        Object.assign(e, await api("einstellungen", { method: "PUT", body: { haushalt_profile: profile } }));
        z.profilName = null;
        hinweis(`Haushalt „${name}“ gespeichert`);
        break;
      }
      case "profil-ok": {
        const profile = e.haushalt_profile.map((x) => (x.name === b.dataset.name ? { ...x, letzte_pruefung: new Date().toISOString() } : x));
        Object.assign(e, await api("einstellungen", { method: "PUT", body: { haushalt_profile: profile } }));
        break;
      }
      case "senden": {
        z.liste = document.getElementById("liste")?.value || z.liste;
        b.disabled = true;
        try {
          const erg = await api("einkauf", { method: "POST", body: { liste: z.liste, eintraege: eintraege(), rezept_id: r.id, portionen: portionen() } });
          hinweis(`${erg.anzahl} Zutaten auf die Einkaufsliste gesetzt`);
          beiAenderung?.(portionen());
          return schliessen();
        } catch (err) { hinweis(err.message); b.disabled = false; return; }
      }
      case "drucken": {
        api(`rezepte/${r.id}/portionen-merken?portionen=${portionen()}`, { method: "POST" }).catch(() => {});
        beiAenderung?.(portionen());
        const p = portionen();
        druckeEinkaufsliste({ titel: r.titel, unterzeile: `${zahlDe(Math.round(p * 2) / 2)} ${r.portionen_einheit}`,
          zeilen: ausgewaehlt(), abteilungen: sortiert ? LM.info : null });
        return;
      }
      case "teilen": {
        const text = `Einkauf für ${r.titel} (${zahlDe(Math.round(portionen() * 2) / 2)} ${r.portionen_einheit}):\n` + eintraege().map((x) => `- ${x.text}`).join("\n");
        api(`rezepte/${r.id}/portionen-merken?portionen=${portionen()}`, { method: "POST" }).catch(() => {});
        beiAenderung?.(portionen());
        await teilen("Einkaufsliste", text);
        return;
      }
      default: return;
    }
    zeichnen();
  });
  huelle.addEventListener("input", (ev) => { if (ev.target.id === "profilname") z.profilName = ev.target.value; });
  zeichnen();
}
