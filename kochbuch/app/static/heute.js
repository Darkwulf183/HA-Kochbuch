// Release 2.0: „Was koche ich heute?“ (CLAUDE.md 4.13).
import { esc } from "./mengen.js";
import { api, hinweis, hilfeKnopf, appInfo } from "./hilfen.js";
import { ampelPunkt } from "./naehrwerte.js";

const app = document.getElementById("app");

export async function zeigeHeute() {
  const info = await appInfo(true);
  const gemerkt = JSON.parse(sessionStorage.getItem("heute") || "{}");
  const z = { vorraete: gemerkt.vorraete || "", minuten: gemerkt.minuten || "", hinweis: gemerkt.hinweis || "", ergebnis: null, laedt: false, fehler: "" };

  const karte = (k, begruendung = "") => `
    <a class="vorschlag" href="#/rezept/${k.id}">
      ${k.bild ? `<img src="${esc(k.bild)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : '<div class="kachel-leer"></div>'}
      <div><h3>${ampelPunkt(k.ampel)}${esc(k.titel)}</h3>
        <p class="feldhinweis">ca. ${k.dauer_min} min${k.kcal ? ` · ${k.kcal} kcal/Portion` : ""}${k.mag_nicht.length ? ` · ♡ ${esc(k.mag_nicht.join(", "))}` : ""}</p>
        ${begruendung ? `<p>${esc(begruendung)}</p>` : k.gruende.length ? `<p class="feldhinweis">${esc(k.gruende.join(" · "))}</p>` : ""}</div>
    </a>`;

  function ergebnis() {
    const e = z.ergebnis;
    if (z.laedt) return `<p class="laedt">${info.ki ? "Die KI sucht passende Rezepte aus …" : "Suche passende Rezepte …"}</p>`;
    if (z.fehler) return `<p class="fehler">${esc(z.fehler)}</p>`;
    if (!e) return "";
    const teile = [];
    if (e.ki?.vorschlaege.length) {
      teile.push(`<h2>Vorschläge</h2>${e.ki.kommentar ? `<p>${esc(e.ki.kommentar)}</p>` : ""}<div class="vorschlaege">${e.ki.vorschlaege.map((k) => karte(k, k.begruendung)).join("")}</div>
        <p class="feldhinweis">Ausgewählt von ${esc(e.ki.dienst || "der KI")}.</p>`);
    } else if (e.lokal.length) {
      teile.push(`<h2>Vorschläge</h2><div class="vorschlaege">${e.lokal.slice(0, 3).map((k) => karte(k)).join("")}</div>`);
    }
    if (!e.lokal.length) teile.push('<p>Keins deiner Rezepte passt zu diesen Angaben.</p>');
    if (e.ki?.passt_nichts) teile.push('<p>Die KI findet in deinen Rezepten nichts Passendes.</p>');
    if (e.ki_fehler) teile.push(`<p class="feldhinweis">KI nicht erreichbar (${esc(e.ki_fehler)}) – hier die Auswahl der App.</p>`);
    if (e.lokal.length > 3) teile.push(`<details><summary>Weitere passende Rezepte</summary><div class="vorschlaege">${e.lokal.slice(3).map((k) => karte(k)).join("")}</div></details>`);
    if (e.wetter) teile.push(`<p class="feldhinweis">Wetter laut Home Assistant: ${esc(e.wetter)}</p>`);
    teile.push(info.ki ? '<div class="block"><p>Lust auf etwas Neues?</p><button class="haupt" data-a="neu">Neues Rezept vorschlagen</button> <span class="feldhinweis">Du siehst es erst als Vorschau und speicherst es nur, wenn es dir gefällt.</span></div>'
      : '<p class="feldhinweis">Mit einem KI-Dienst (Einstellungen) begründet die App ihre Auswahl und kann auch neue Rezepte vorschlagen.</p>');
    return teile.join("");
  }

  function zeichnen() {
    app.innerHTML = `
      <a class="zurueck" href="#/">‹ Alle Rezepte</a>
      <div class="kopf"><h1>Was koche ich heute?</h1><div class="aktionen">${hilfeKnopf("heute")}</div></div>
      <form id="hf" class="block">
        <label>Was ist noch da? <textarea name="vorraete" rows="2" placeholder="z. B. Hackfleisch, Kartoffeln, Paprika">${esc(z.vorraete)}</textarea></label>
        ${info.ki ? '<label class="knopf datei-wahl klein">Kühlschrank fotografieren<input type="file" accept="image/*" id="vorrat-foto" multiple hidden></label>' : ""}
        <div class="zeile">
          <label>Zeit <select name="minuten">${[["", "egal"], ["20", "20 Minuten"], ["30", "30 Minuten"], ["45", "45 Minuten"], ["60", "1 Stunde"], ["90", "1½ Stunden"], ["120", "2 Stunden"]]
            .map(([v, t]) => `<option value="${v}" ${String(z.minuten) === v ? "selected" : ""}>${t}</option>`).join("")}</select></label>
          <label>Wunsch (optional) <input name="hinweis" value="${esc(z.hinweis)}" placeholder="z. B. etwas Leichtes, vegetarisch"></label>
        </div>
        <button class="haupt">Vorschläge zeigen</button>
        <p class="feldhinweis">Berücksichtigt dein Profil (Allergien fliegen raus), wie lange du ein Rezept nicht gekocht hast, deine Vorräte, die Zeit und dein Kalorienziel.</p>
      </form>
      <div id="ergebnis">${ergebnis()}</div>`;
  }

  function einlesen() {
    const f = document.getElementById("hf");
    z.vorraete = f.vorraete.value; z.minuten = f.minuten.value; z.hinweis = f.hinweis.value;
    sessionStorage.setItem("heute", JSON.stringify({ vorraete: z.vorraete, minuten: z.minuten, hinweis: z.hinweis }));
  }
  const body = () => ({ vorraete: z.vorraete, minuten: z.minuten ? +z.minuten : null, hinweis: z.hinweis, ki: true });

  app.onsubmit = async (ev) => {
    ev.preventDefault();
    einlesen();
    z.laedt = true; z.fehler = ""; zeichnen();
    try { z.ergebnis = await api("vorschlaege", { method: "POST", body: body() }); }
    catch (e) { z.fehler = e.message; }
    z.laedt = false;
    zeichnen();
  };
  app.onchange = async (ev) => {
    if (ev.target.id !== "vorrat-foto" || !ev.target.files.length) return;
    einlesen();
    const form = new FormData();
    [...ev.target.files].forEach((f) => form.append("dateien", f, f.name));
    hinweis("Die KI schaut sich das Foto an …");
    try {
      const r = await api("ki/vorraete", { method: "POST", body: form });
      z.vorraete = [z.vorraete.trim(), r.lebensmittel.join(", ")].filter(Boolean).join(", ");
      zeichnen();
      hinweis(`${r.lebensmittel.length} Lebensmittel erkannt – bitte kurz prüfen`);
    } catch (e) { hinweis(e.message); }
  };
  app.onclick = async (ev) => {
    const b = ev.target.closest("button[data-a=neu]");
    if (!b) return;
    einlesen();
    b.disabled = true; b.textContent = "Die KI denkt sich etwas aus …";
    try {
      const entwurf = await api("vorschlaege/neu", { method: "POST", body: body() });
      sessionStorage.setItem("entwurf", JSON.stringify(entwurf));
      location.hash = "#/entwurf";
    } catch (e) { hinweis(e.message); b.disabled = false; b.textContent = "Neues Rezept vorschlagen"; }
  };
  zeichnen();
}
