// Release 2.0: Lebensmittel-Datenbank ansehen, eigene anlegen, Grundwerte anpassen (CLAUDE.md 4.10).
import { esc, zahlDe } from "./mengen.js";
import { api, hinweis, lebensmittelDaten, hilfeKnopf, appInfo } from "./hilfen.js";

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

  function formular() {
    const x = bearbeiten;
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
        ${x.eigen ? `<button type="button" class="gefahr" data-a="weg">${x.schluessel.startsWith("eigen_") ? "Löschen" : "Auf Standardwerte zurücksetzen"}</button>` : ""}
      </div>
    </form>`;
  }

  function zeichnen() {
    app.innerHTML = `
      <a class="zurueck" href="#/">‹ Alle Rezepte</a>
      <div class="kopf"><h1>Lebensmittel</h1><div class="aktionen">${hilfeKnopf("lebensmittel")}<button class="haupt" data-a="neu">+ Neues Lebensmittel</button></div></div>
      <p class="feldhinweis">Grundlage für Nährwerte, Allergene, Histamin-Einstufung und die Abteilungen im Einkauf. Die mitgelieferten Werte sind gerundete Durchschnittswerte (eigene Zusammenstellung, keine Herstellerangaben). Geänderte und eigene Einträge sind markiert und bleiben bei Updates erhalten.</p>
      ${bearbeiten ? formular() : ""}
      <input type="search" id="lm-suche" placeholder="Suchen …" value="${esc(suche)}">
      <div id="lm-liste">${liste()}</div>`;
  }

  function einlesen() {
    const f = document.getElementById("lmf");
    const x = bearbeiten;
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

  app.oninput = (ev) => { if (ev.target.id === "lm-suche") { suche = ev.target.value; document.getElementById("lm-liste").innerHTML = liste(); } };
  app.onclick = async (ev) => {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    switch (b.dataset.a) {
      case "neu": bearbeiten = { schluessel: "", name: suche, synonyme: [], abteilung: "sonstiges", naehrwerte: {}, allergene: [], histamin: 0, stueck_g: null, dichte: 1, merkmale: "", gruppe: "", eigen: true }; break;
      case "edit": bearbeiten = structuredClone(LM.nach[b.dataset.k]); break;
      case "abbrechen": bearbeiten = null; break;
      case "weg":
        await api(`lebensmittel/${bearbeiten.schluessel}`, { method: "DELETE" });
        LM = await lebensmittelDaten(true); bearbeiten = null; hinweis("Erledigt"); break;
      case "ki": {
        einlesen();
        const s = document.getElementById("ki-status");
        s.textContent = "Frage die KI …";
        try {
          const v = await api("ki/lebensmittel", { method: "POST", body: { name: bearbeiten.name } });
          Object.assign(bearbeiten, { abteilung: v.abteilung, naehrwerte: v.naehrwerte, allergene: v.allergene, histamin: v.histamin, stueck_g: v.stueck_g, dichte: v.dichte, merkmale: v.merkmale });
          zeichnen();
          document.getElementById("ki-status").textContent = `Geschätzt von ${v.ki_dienst || "der KI"} – bitte prüfen und speichern.${v.hinweis ? " " + v.hinweis : ""}`;
        } catch (e) { s.textContent = e.message; }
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
