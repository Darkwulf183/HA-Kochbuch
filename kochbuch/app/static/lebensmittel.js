// Release 2.0: Lebensmittel-Datenbank ansehen, eigene anlegen, Grundwerte anpassen (CLAUDE.md 4.10).
import { esc, zahlDe } from "./mengen.js";
import { api, hinweis, lebensmittelDaten, hilfeKnopf, appInfo, sheetOeffnen } from "./hilfen.js";

const app = document.getElementById("app");
const NAEHR = [["kcal", "kcal"], ["eiweiss", "Eiweiß g"], ["kh", "Kohlenhydrate g"], ["zucker", "Zucker g"], ["fett", "Fett g"], ["ges_fett", "ges. Fett g"], ["ballaststoffe", "Ballaststoffe g"], ["salz", "Salz g"]];
const HIST = ["verträglich", "kleine Mengen", "meiden"];

export async function zeigeLebensmittel(start = "") {
  let LM = await lebensmittelDaten(true);
  const info = await appInfo();
  let suche = start;
  let bearbeiten = null; // Lebensmittel-Objekt im Formular

  function liste() {
    const q = suche.trim().toLowerCase();
    const treffer = LM.liste.filter((x) => !q || (x.name + " " + x.synonyme.join(" ")).toLowerCase().includes(q));
    return `<table class="lm-tabelle"><thead><tr><th>Lebensmittel</th><th>Abteilung</th><th>kcal</th><th>Eiweiß</th><th>KH</th><th>Fett</th><th>Allergene</th><th></th></tr></thead><tbody>
      ${treffer.slice(0, 150).map((x) => `<tr class="${x.eigen ? "eigen" : ""}"><td><b>${esc(x.name)}</b>${x.synonyme.length ? `<small>${esc(x.synonyme.slice(0, 4).join(", "))}${x.synonyme.length > 4 ? " …" : ""}</small>` : ""}</td>
        <td>${esc(LM.info.abteilungen[x.abteilung] || x.abteilung)}</td><td>${Math.round(x.naehrwerte.kcal || 0)}</td><td>${zahlDe(x.naehrwerte.eiweiss || 0, false)}</td><td>${zahlDe(x.naehrwerte.kh || 0, false)}</td><td>${zahlDe(x.naehrwerte.fett || 0, false)}</td>
        <td>${esc(x.allergene.map((a) => LM.info.allergene[a]).join(", "))}</td>
        <td><button class="klein" data-a="edit" data-k="${esc(x.schluessel)}">${x.eigen ? "Bearbeiten" : "Anpassen"}</button></td></tr>`).join("")}
      </tbody></table>${treffer.length > 150 ? `<p class="feldhinweis">… ${treffer.length - 150} weitere, bitte Suche verfeinern.</p>` : ""}`;
  }

  const formular = () => formularHtml(bearbeiten, LM, info);

  function zeichnen() {
    app.innerHTML = `
      <a class="zurueck" href="#/">‹ Alle Rezepte</a>
      <div class="kopf"><h1>Lebensmittel</h1><div class="aktionen">${hilfeKnopf("lebensmittel")}<button class="haupt" data-a="neu">+ Neues Lebensmittel</button></div></div>
      <p class="feldhinweis">Grundlage für Nährwerte, Allergene, Histamin-Einstufung und die Abteilungen im Einkauf. Die mitgelieferten Werte sind gerundete Durchschnittswerte (eigene Zusammenstellung, keine Herstellerangaben). Geänderte und eigene Einträge sind markiert und bleiben bei Updates erhalten.</p>
      ${bearbeiten ? formular() : ""}
      <input type="search" id="lm-suche" placeholder="Suchen …" value="${esc(suche)}">
      <div id="lm-liste">${liste()}</div>`;
  }

  const einlesen = () => formularLesen(document.getElementById("lmf"), bearbeiten);

  app.oninput = (ev) => { if (ev.target.id === "lm-suche") { suche = ev.target.value; document.getElementById("lm-liste").innerHTML = liste(); } };
  app.onclick = async (ev) => {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    switch (b.dataset.a) {
      case "neu": bearbeiten = leer(suche); break;
      case "edit": bearbeiten = structuredClone(LM.nach[b.dataset.k]); break;
      case "abbrechen": bearbeiten = null; break;
      case "weg":
        await api(`lebensmittel/${bearbeiten.schluessel}`, { method: "DELETE" });
        LM = await lebensmittelDaten(true); bearbeiten = null; hinweis("Erledigt"); break;
      case "ki": {
        einlesen();
        const s = document.getElementById("ki-status");
        s.textContent = "Frage die KI …";
        try { const t = await kiSchaetzen(bearbeiten); zeichnen(); document.getElementById("ki-status").textContent = t; } catch (e) { s.textContent = e.message; }
        return;
      }
      default: return;
    }
    zeichnen();
    if (bearbeiten) window.scrollTo(0, 0);
  };
  app.onsubmit = async (ev) => {
    ev.preventDefault();
    einlesen();
    try {
      await api("lebensmittel", { method: "PUT", body: bearbeiten });
      LM = await lebensmittelDaten(true);
      bearbeiten = null;
      hinweis("Gespeichert – Rezepte nutzen die Werte sofort");
      zeichnen();
    } catch (e) { hinweis(e.message); }
  };
  zeichnen();
}

function formularHtml(x, LM, info) {
  return `<form id="lmf" class="block">
    <h2>${x.schluessel ? `${esc(x.name)} ${x.eigen ? "bearbeiten" : "anpassen"}` : "Neues Lebensmittel"}</h2>
    <label>Name <input name="name" required value="${esc(x.name)}"></label>
    ${info.ki && !x.schluessel ? '<div><button type="button" class="klein" data-a="ki">Werte von der KI schätzen lassen</button> <span id="ki-status" class="feldhinweis"></span></div>' : ""}
    <label>Andere Namen (durch Komma, damit die Zuordnung klappt) <input name="synonyme" value="${esc(x.synonyme.join(", "))}"></label>
    <div class="zeile"><label>Abteilung <select name="abteilung">${Object.entries(LM.info.abteilungen).map(([k, n]) => `<option value="${k}" ${k === x.abteilung ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label>
      <label>Hauptzutat-Gruppe <select name="gruppe"><option value="">–</option>${Object.entries(LM.info.gruppen).map(([k, n]) => `<option value="${k}" ${k === x.gruppe ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label></div>
    <h3>Nährwerte je 100 g</h3>
    <div class="faktoren">${NAEHR.map(([k, n]) => `<label>${n}<input type="number" step="0.1" min="0" name="nw_${k}" value="${x.naehrwerte[k] ?? 0}"></label>`).join("")}</div>
    <div class="faktoren">
      <label>Gewicht pro Stück (g)<input type="number" step="1" min="0" name="stueck_g" value="${x.stueck_g ?? ""}" placeholder="z. B. 80 für eine Zwiebel"></label>
      <label>Dichte (g pro ml)<input type="number" step="0.05" min="0.05" max="3" name="dichte" value="${x.dichte}"></label>
    </div>
    <h3>Allergene</h3>
    <div class="checkliste spalten">${Object.entries(LM.info.allergene).map(([k, n]) => `<label class="check"><input type="checkbox" name="allergen" value="${k}" ${x.allergene.includes(k) ? "checked" : ""}> ${esc(n)}</label>`).join("")}</div>
    <div class="zeile">
      <label>Histamin <select name="histamin">${HIST.map((t, i) => `<option value="${i}" ${x.histamin === i ? "selected" : ""}>${t}</option>`).join("")}</select></label>
      <label class="check"><input type="checkbox" name="m_G" ${x.merkmale.includes("G") ? "checked" : ""}> Gewürz / Kraut</label>
      <label class="check"><input type="checkbox" name="m_O" ${x.merkmale.includes("O") ? "checked" : ""}> Obst, Gemüse, Hülsenfrucht</label>
      <label class="check"><input type="checkbox" name="m_L" ${x.merkmale.includes("L") ? "checked" : ""}> enthält Laktose</label>
    </div>
    <div class="knopfzeile">
      <button class="haupt">Speichern</button><button type="button" data-a="abbrechen">Abbrechen</button>
      ${x.eigen && x.schluessel ? `<button type="button" class="gefahr" data-a="weg">${x.schluessel.startsWith("eigen_") ? "Löschen" : "Auf Standardwerte zurücksetzen"}</button>` : ""}
    </div>
  </form>`;
}

function formularLesen(f, x) {
  x.name = f.name.value.trim();
  x.synonyme = f.synonyme.value.split(",").map((s) => s.trim()).filter(Boolean);
  x.abteilung = f.abteilung.value; x.gruppe = f.gruppe.value;
  x.naehrwerte = Object.fromEntries(NAEHR.map(([k]) => [k, parseFloat(f[`nw_${k}`].value) || 0]));
  x.stueck_g = f.stueck_g.value ? +f.stueck_g.value : null;
  x.dichte = +f.dichte.value || 1;
  x.allergene = [...f.querySelectorAll("input[name=allergen]:checked")].map((i) => i.value);
  x.histamin = +f.histamin.value;
  x.merkmale = ["G", "O", "L"].filter((m) => f[`m_${m}`].checked).join("");
}

const leer = (name) => ({ schluessel: "", name, synonyme: [], abteilung: "sonstiges", naehrwerte: {}, allergene: [], histamin: 0, stueck_g: null, dichte: 1, merkmale: "", gruppe: "", eigen: true });

/** KI-Schätzung in ein Lebensmittel-Objekt übernehmen → Statustext. */
async function kiSchaetzen(x) {
  const v = await api("ki/lebensmittel", { method: "POST", body: { name: x.name } });
  Object.assign(x, { abteilung: v.abteilung, naehrwerte: v.naehrwerte, allergene: v.allergene, histamin: v.histamin, stueck_g: v.stueck_g, dichte: v.dichte, merkmale: v.merkmale });
  return `Geschätzt von ${v.ki_dienst || "der KI"} – bitte prüfen und speichern.${v.hinweis ? " " + v.hinweis : ""}`;
}

/** Fenster „Neues Lebensmittel“ direkt aus dem Rezept-Editor (2.0.2).
 *  → gespeichertes Lebensmittel oder null (abgebrochen). Nichts wird ohne „Speichern“ angelegt. */
export async function lebensmittelAnlegen(name) {
  const LM = await lebensmittelDaten();
  const info = await appInfo();
  const x = leer(name);
  const { sheet, schliessen, huelle } = sheetOeffnen("Neues Lebensmittel");
  return new Promise((fertig) => {
    let ergebnis = null;
    const zeichnen = (status = "") => {
      sheet.innerHTML = `<div class="sheet-kopf"><div><h2>„${esc(x.name)}“ gibt es noch nicht</h2>
        <span class="feldhinweis">Leg es hier an, dann zählen Nährwerte und Allergene mit. ${info.ki ? "Die KI füllt die Werte aus – bitte kurz prüfen, dann speichern." : "Werte findest du z. B. auf der Verpackung (je 100 g bzw. 100 ml)."}</span></div>
        <button type="button" class="symbol" data-a="zu" aria-label="Schließen">✕</button></div>
        ${formularHtml(x, LM, info)}`;
      if (status) sheet.querySelector("#ki-status").textContent = status;
      sheet.querySelector("#lmf h2").remove();
    };
    const schaetzen = async () => {
      formularLesen(sheet.querySelector("#lmf"), x);
      sheet.querySelector("#ki-status").textContent = "Die KI schätzt die Nährwerte …";
      try { zeichnen(await kiSchaetzen(x)); } catch (e) { sheet.querySelector("#ki-status").textContent = e.message; }
    };
    zeichnen();
    if (info.ki) schaetzen(); // gleich ausfüllen lassen – gespeichert wird erst nach Prüfung
    sheet.onclick = async (ev) => {
      const b = ev.target.closest("button[data-a]");
      if (!b) return;
      if (b.dataset.a === "abbrechen") schliessen();
      if (b.dataset.a === "ki") await schaetzen();
    };
    sheet.onsubmit = async (ev) => {
      ev.preventDefault();
      formularLesen(sheet.querySelector("#lmf"), x);
      try {
        ergebnis = await api("lebensmittel", { method: "PUT", body: x });
        await lebensmittelDaten(true);
        hinweis(ergebnis.nachzugeordnet ? `Gespeichert – auch ${ergebnis.nachzugeordnet} Zutat(en) in anderen Rezepten zugeordnet` : "Lebensmittel gespeichert");
        schliessen();
      } catch (e) { hinweis(e.message); }
    };
    new MutationObserver((_, o) => { if (!huelle.isConnected) { o.disconnect(); fertig(ergebnis); } }).observe(document.body, { childList: true });
  });
}
