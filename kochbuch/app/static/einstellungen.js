// Einstellungen: Home Assistant, Timer, Ansage, Push, Licht, Einkauf, Anzeige, KI.
import { api, hinweis, esc, einstellungen, appInfo, ohneHA, hilfeKnopf, lokaleKiAnzeigen, fortschrittStarten, letzteKiAusgabe, textFenster } from "./hilfen.js";
import { themaSetzen } from "./thema.js";
import { ANLEITUNGEN, anleitungHtml } from "./kianbieter.js";

const app = document.getElementById("app");
const GEHEIM = "••••••••";
// Auswahl im Feld „Modell“, wenn Ollama gewählt ist. Speicherangaben wie in lokale_ki.speicher_bedarf.
const OLLAMA_MODELLE = [
  ["qwen3-vl:2b-instruct", "Klein: schnell, macht mehr Fehler (2b, ab 8 GB Arbeitsspeicher)"],
  ["qwen3-vl:4b-instruct", "Mittel: genauer, braucht länger (4b, ab 12 GB)"],
  ["qwen3-vl:8b-instruct", "Groß: am besten mit guter Grafikkarte (8b, ab 16 GB)"],
];

export async function zeigeEinstellungen() {
  app.onclick = null;
  app.innerHTML = '<p class="laedt">Lade Einstellungen …</p>';
  const [e, status, anbieter, info, lokaleKi] = await Promise.all([api("einstellungen"), api("ha/status"), api("ki/anbieter"), appInfo(), api("lokale-ki")]);
  // Windows-Version ohne HA: alles rund um Home Assistant eingeklappt statt Fehlermeldungen
  const ohne = ohneHA(info) && !status.eingerichtet;
  const ha = { tts: [], media: [], licht: [], todo: [], notify: [] };
  if (status.verbunden) {
    const holen = (p) => api(`ha/entitaeten?praefix=${p}`).catch(() => []);
    [ha.tts, ha.media, ha.licht, ha.todo, ha.notify, ha.wetter] = await Promise.all([
      holen("tts."), holen("media_player."), holen("light."), holen("todo."), api("ha/notify-dienste").catch(() => []), holen("weather.")]);
  }

  const auswahl = (name, liste, wert, leer = "– keine –") => `
    <select name="${name}"><option value="">${leer}</option>
      ${liste.map((x) => `<option value="${esc(x.entity_id)}" ${x.entity_id === wert ? "selected" : ""}>${esc(x.name)} (${esc(x.entity_id)})</option>`).join("")}
      ${wert && !liste.some((x) => x.entity_id === wert) ? `<option value="${esc(wert)}" selected>${esc(wert)}</option>` : ""}
    </select>`;
  const schalter = (name, an, text) => `<label class="check"><input type="checkbox" name="${name}" ${an ? "checked" : ""}> ${text}</label>`;
  const kiBlock = (praefix, titel) => {
    const a = e[`${praefix}anbieter`];
    return `
      <div class="block">
        <h2>${titel}</h2>
        <label>Dienst <select name="${praefix}anbieter" data-a="ki-wechsel"><option value="">– keiner –</option>
          ${Object.entries(anbieter).map(([k, v]) => `<option value="${k}" ${k === a ? "selected" : ""}>${esc(v.name)}</option>`).join("")}</select></label>
        <div data-ollama-modell="${praefix}" hidden>
          <label>Modell <select data-a="modell-wahl" data-p="${praefix}">
            ${OLLAMA_MODELLE.map(([m, t]) => `<option value="${m}">${t}</option>`).join("")}
            <option value="eigenes">Eigenes Modell eintragen …</option></select></label>
          <p class="feldhinweis">Für YouTube-Videos ist das mittlere Modell deutlich besser als das kleine.</p>
          <p class="feldhinweis">Ein neu gewähltes Modell muss einmal geladen werden: weiter unten bei „Lokale KI (Ollama)“.</p>
        </div>
        <label data-modell-text="${praefix}"><span>Modell</span> <input name="${praefix}modell" value="${esc(e[`${praefix}modell`])}" placeholder="${esc(anbieter[a]?.modell || "")}"></label>
        <label>API-Key <input name="${praefix}api_key" type="password" autocomplete="off" value="${esc(e[`${praefix}api_key`])}" placeholder="${anbieter[a]?.key === false ? "bei lokalen Modellen meist leer" : ""}"></label>
        <label>Server-Adresse (nur Ollama/eigener Server) <input name="${praefix}basis_url" value="${esc(e[`${praefix}basis_url`])}" placeholder="${esc(anbieter[a]?.url || "Standard des Dienstes")}"></label>
        <details class="anleitung" data-key-anleitung="${praefix}" ${a && ANLEITUNGEN[a] && !ANLEITUNGEN[a].ohneKey && !e[`${praefix}api_key`] ? "open" : ""}><summary></summary><div></div></details>
      </div>`;
  };

  app.innerHTML = `
    <a class="zurueck" href="#/">‹ Alle Rezepte</a>
    <div class="kopf"><h1>Einstellungen</h1><div class="aktionen">${hilfeKnopf("einstellungen")}</div></div>
    ${info.version ? `<p class="feldhinweis" id="app-version">Granny's Kitchen Box, Version ${esc(info.version)}</p>` : ""}
    <nav class="unternav">
      <a class="knopf klein" href="#/profil">Mein Profil (Allergien, Ziele)</a>
      <a class="knopf klein" href="#/gewuerze">Gewürzschrank &amp; Rubs</a>
      <a class="knopf klein" href="#/lebensmittel">Lebensmittel &amp; Nährwerte</a>
    </nav>
    <form id="f" class="einstellungen">
      ${ohne ? `<details class="block ha-optional"><summary>Home Assistant verbinden (optional)</summary>
        <p class="feldhinweis">Ohne Home Assistant läuft alles außer Sprachansage, Push und HA-Einkaufslisten. Timer klingeln hier am Rechner.</p>` : ""}
      <div class="block">
        <h2>Home Assistant</h2>
        <p class="${status.verbunden ? "ok" : "fehler"}">${status.verbunden
          ? `Verbunden mit ${esc(status.ort || "Home Assistant")} (Version ${esc(status.version)})${status.addon ? " – als Add-on, keine Einrichtung nötig" : ""}.`
          : esc(status.fehler || "Nicht verbunden.")}</p>
        ${status.addon ? "" : `
          <label>Adresse <input name="ha_url" value="${esc(e.ha_url)}" placeholder="http://homeassistant.local:8123"></label>
          <label>Langlebiger Zugriffstoken <input name="ha_token" type="password" autocomplete="off" value="${esc(e.ha_token)}"></label>
          <p class="feldhinweis">Token erstellen: in Home Assistant unten links auf dein Profil → Sicherheit → Langlebige Zugriffstoken.</p>`}
        ${(status.meldungen || []).length ? `<p class="warnungen">Letzte Probleme: ${status.meldungen.map(esc).join("<br>")}</p>` : ""}
      </div>

      <div class="block">
        <h2>Timer</h2>
        <p class="feldhinweis">Laufende Timer werden zusätzlich auf diese Timer-Helfer gespiegelt, damit sie auf Dashboards sichtbar sind. Die App zählt selbst weiter, auch ohne Helfer.</p>
        <label>Timer-Helfer (durch Komma getrennt) <input name="timer_entitaeten" value="${esc(e.timer_entitaeten.join(", "))}" placeholder="timer.kochbuch_timer_1, timer.kochbuch_timer_2"></label>
        <div><button type="button" data-a="helfer" ${status.verbunden ? "" : "disabled"}>4 Timer-Helfer automatisch anlegen</button></div>
      </div>

      <div class="block">
        <h2>Bei Ablauf eines Timers</h2>
        ${schalter("tts_aktiv", e.tts_aktiv, "Sprachansage")}
        <label>Sprachdienst ${auswahl("tts_entitaet", ha.tts, e.tts_entitaet)}</label>
        <label>Lautsprecher ${auswahl("tts_media_player", ha.media, e.tts_media_player)}</label>
        <label>Ansagetext <input name="ansage_text" value="${esc(e.ansage_text)}"></label>
        <p class="feldhinweis">{name} wird durch den Schritttitel ersetzt, z. B. „Timer Backen ist abgelaufen.“</p>
        ${schalter("push_aktiv", e.push_aktiv, "Push-Benachrichtigung aufs Handy")}
        <p class="feldhinweis">Handys mit der Home-Assistant-App erscheinen hier als „mobile_app_…“. Anhaken, speichern, „Push testen“.</p>
        <div class="checkliste">${ha.notify.length ? [...ha.notify].sort((a, b) => (b.startsWith("mobile_app_") - a.startsWith("mobile_app_")) || a.localeCompare(b)).map((d) => `<label class="check"><input type="checkbox" name="push_dienste" value="${esc(d)}" ${e.push_dienste.includes(d) ? "checked" : ""}> ${d.startsWith("mobile_app_") ? `📱 ${esc(d.slice(11).replace(/_/g, " "))}` : esc(d)}</label>`).join("")
          : `<label>Benachrichtigungsdienste (durch Komma getrennt) <input name="push_dienste_text" value="${esc(e.push_dienste.join(", "))}" placeholder="mobile_app_mein_iphone"></label>`}</div>
        ${schalter("licht_aktiv", e.licht_aktiv, "Licht blinken lassen")}
        <label>Licht ${auswahl("licht_entitaet", ha.licht, e.licht_entitaet)}</label>
        <p class="feldhinweis">Bei Ablauf blinkt das Licht etwa 10 Sekunden und ist danach wieder wie vorher. Geht mit jeder Lampe, die Home Assistant schalten kann.</p>
        ${schalter("status_sensor", e.status_sensor, "Sensor „Kochen aktiv“ in Home Assistant (sensor.kochbuch_status)")}
        <div class="knopfzeile"><button type="button" data-a="push-test" ${status.verbunden ? "" : "disabled"}>Push testen</button>
          <button type="button" data-a="licht-test" ${status.verbunden ? "" : "disabled"}>Licht testen</button>
          <button type="button" data-a="test" ${status.verbunden ? "" : "disabled"}>Alles testen (Ansage, Push, Licht)</button></div>
      </div>

      <div class="block">
        <h2>Kochstart-Erinnerung</h2>
        <p class="feldhinweis">Für Gerichte im Wochenplan rechnet die App aus, wann du anfangen musst – mit deiner eigenen gemessenen Kochzeit, sonst geschätzt. Die Nachricht geht an die Handys oben (Push).</p>
        ${schalter("kochstart_erinnerung", e.kochstart_erinnerung, "1. Erinnerung „bald anfangen“")}
        <label class="klein-label">so viele Minuten vor dem Kochstart <input type="number" name="kochstart_vorlauf_min" min="0" max="600" step="5" value="${e.kochstart_vorlauf_min}"></label>
        ${schalter("kochstart_letzter_aufruf", e.kochstart_letzter_aufruf, "2. Letzter Aufruf „jetzt anfangen, sonst reicht die Zeit nicht“")}
        ${schalter("kochstart_ansage", e.kochstart_ansage, "Zusätzlich als Sprachansage")}
        <h3>Essenszeiten</h3>
        <div class="faktoren">${["Frühstück", "Mittagessen", "Abendessen"].map((m) => `<label>${m}<input type="time" name="essen_${m}" value="${esc(e.essenszeiten?.[m] || "")}"></label>`).join("")}</div>
        <p class="feldhinweis">Im Wochenplan kannst du für einzelne Tage eine andere Uhrzeit eintragen.</p>
        ${schalter("tagesbilanz_sensor", e.tagesbilanz_sensor, "Sensor „Kalorien heute“ in Home Assistant (sensor.kochbuch_tagesbilanz)")}
        <label>Wetter für „Was koche ich heute?“ ${auswahl("wetter_entitaet", ha.wetter || [], e.wetter_entitaet, "– automatisch –")}</label>
        <div class="knopfzeile"><button type="button" data-a="kochstart-test" ${status.verbunden ? "" : "disabled"}>Kochstart-Nachricht testen</button></div>
      </div>

      ${ohne ? "</details>" : ""}
      <div class="block">
        <h2>Einkaufen</h2>
        ${ohne ? "" : `<label>Standard-Einkaufsliste ${auswahl("einkauf_zielliste", ha.todo, e.einkauf_zielliste, "– zuletzt gewählte –")}</label>`}
        ${schalter("einkauf_aufrunden", e.einkauf_aufrunden, "Einkaufsgerecht aufrunden (2,5 Zwiebeln → 3, 375 g → 400 g)")}
        ${schalter("einkauf_nach_abteilung", e.einkauf_nach_abteilung, "Einkaufsliste nach Abteilungen im Laden sortieren (Obst &amp; Gemüse, Kühlregal …)")}
        <label>Grundvorrat – startet im Einkaufsfenster abgewählt (eine Zutat pro Zeile)
          <textarea name="grundvorrat" rows="6">${esc(e.grundvorrat.join("\n"))}</textarea></label>
        <h3>Faktoren Erwachsene + Kinder</h3>
        <div class="faktoren">${[["erwachsen", "Erwachsene"], ["1-3", "1–3 Jahre"], ["4-6", "4–6 Jahre"], ["7-9", "7–9 Jahre"], ["10-12", "10–12 Jahre"], ["13+", "13+ Jahre"]]
          .map(([k, n]) => `<label>${n}<input type="number" step="0.05" min="0" max="3" name="faktor_${k}" value="${e.altersfaktoren[k] ?? 1}"></label>`).join("")}</div>
        ${e.haushalt_profile.length ? `<p class="feldhinweis">Gespeicherte Haushalte: ${e.haushalt_profile.map((p) => `${esc(p.name)} <button type="button" class="klein" data-a="profil-weg" data-name="${esc(p.name)}">entfernen</button>`).join(" · ")}</p>` : ""}
      </div>

      <div class="block">
        <h2>Anzeige</h2>
        <label>Farbschema <select name="thema">
          <option value="auto" ${e.thema === "auto" ? "selected" : ""}>Automatisch (${status.addon ? "wie Home Assistant" : "wie das System"})</option>
          <option value="hell" ${e.thema === "hell" ? "selected" : ""}>Hell</option>
          <option value="dunkel" ${e.thema === "dunkel" ? "selected" : ""}>Dunkel</option>
        </select></label>
        ${schalter("brueche", e.brueche, "Brüche statt Dezimalzahlen (½ TL statt 0,5 TL)")}
      </div>

      ${kiBlock("ki_", "KI-Import (Fotos, Handschrift, PDF)")}
      ${kiBlock("ki_ersatz_", "Ersatz-Dienst, falls der erste scheitert (optional)")}
      <div><button type="button" data-a="ki-test">KI-Verbindung testen</button> <span id="ki-status" class="feldhinweis"></span></div>
      <div class="block" id="ollama-block" ${[e.ki_anbieter, e.ki_ersatz_anbieter].includes("ollama") || info.modus === "windows" ? "" : "hidden"}>
        <div class="kopf"><h2>Lokale KI (Ollama)</h2>${hilfeKnopf("ollama")}</div>
        <p class="feldhinweis">Ollama läuft auf deinem Rechner bzw. Server – Fotos verlassen dein Heimnetz nicht. Ohne passende Grafikkarte dauert ein Rezeptfoto einige Minuten.${info.modus === "windows" ? "" : ""}</p>
        <details class="anleitung" ${[e.ki_anbieter, e.ki_ersatz_anbieter].includes("ollama") ? "" : "open"}>
          <summary>Anleitung: So richtest du Ollama ein</summary>
          <ol>
            <li>${info.modus === "windows"
              ? "<b>Ollama installieren:</b> am einfachsten mit dem Häkchen „Lokale KI“ im Setup von Granny's Kitchen Box. Danach läuft Ollama im Hintergrund. Öffnet sich dabei ein Ollama-Fenster, kannst du es schließen. Anmelden musst du dich dort nicht."
              : "<b>Ollama installieren</b> und starten, auf einem Rechner oder Server in deinem Heimnetz. Dort muss der Zugriff aus dem Netzwerk erlaubt sein."}</li>
            <li>Oben bei „KI-Import“ unter <b>Dienst</b> „Ollama (lokal)“ auswählen. Bei <b>Modell</b> die Größe wählen, die zum Arbeitsspeicher passt.${info.modus === "windows" ? "" : " Bei <b>Server-Adresse</b> die Adresse des Rechners eintragen, zum Beispiel http://192.168.178.20:11434."}</li>
            <li>Hier <b>„Modell in Ollama laden“</b> anklicken und warten, bis „Lokale KI bereit“ erscheint. Das sind einige GB und dauert je nach Internet 10 bis 60 Minuten.</li>
            <li><b>„Ollama testen“</b> anklicken. Kommt „Verbindung klappt“, ist alles fertig.</li>
            <li>Ganz unten <b>„Speichern“</b> anklicken.</li>
          </ol>
          <p class="feldhinweis">${info.modus === "windows" ? "Mit dem Häkchen „Lokale KI“ im Setup macht die App die Schritte 2 und 3 beim ersten Start von selbst. " : ""}Dieselbe Anleitung mit Bildern: <a href="#/hilfe/ollama">Hilfe → Lokale KI (Ollama)</a></p>
        </details>
        <div class="knopfzeile"><button type="button" data-a="ollama-laden">Modell in Ollama laden</button>
          <button type="button" data-a="ollama-laden" data-p="ki_ersatz_" id="ersatz-laden" hidden>Ersatz-Modell laden</button>
          <button type="button" data-a="ollama-test">Ollama testen</button></div>
        <div id="ollama-status"></div>
        <p class="feldhinweis">„Ollama testen“ prüft nur Ollama, auch wenn oben ein anderer Dienst eingestellt ist: ob es läuft, ob das Modell da ist und ob es ein Beispielbild lesen kann.</p>
        <p class="feldhinweis">„Modell in Ollama laden“ lädt das oben bei Ollama gewählte Modell herunter${lokaleKi.setup_modell ? ` (vom Setup für diesen PC vorgeschlagen: ${esc(lokaleKi.setup_modell)})` : ""} und trägt Ollama als KI-Dienst ein – bzw. als Ersatz-Dienst, wenn schon ein anderer Dienst eingerichtet ist.</p>
        <div id="lokale-ki-einst"></div>
        ${schalter("ki_mitlesen", e.ki_mitlesen, "KI-Ausgabe mitlesen (Fehlersuche)")}
        <p class="feldhinweis">Zeigt beim Import unter den Schritten live, was Ollama gerade schreibt, mit einem Knopf zum Kopieren. Danach unten „Speichern“ anklicken.</p>
        ${letzteKiAusgabe() ? '<div class="knopfzeile"><button type="button" data-a="ki-ausgabe">Letzte KI-Ausgabe zeigen</button></div>' : ""}
      </div>
      <p class="feldhinweis">Der API-Key wird nur auf deinem Server gespeichert. Fotos werden zum Auslesen an den gewählten Dienst geschickt – bei Ollama bleibt alles im Heimnetz.</p>

      <div class="leiste"><button class="haupt">Speichern</button></div>
    </form>
    <div class="block" id="sicherung">
      <h2>Sicherung</h2>
      <p class="feldhinweis">Alle Rezepte mit Fotos, Kochbücher, Wochenplan und deine Kochzeiten in einer Datei. Zugangsdaten (HA-Token, KI-Keys) sind nicht enthalten. Als Add-on ist alles zusätzlich in den Home-Assistant-Backups.</p>
      <div class="knopfzeile">
        <a class="knopf" href="api/sicherung" download>Sicherung herunterladen</a>
        <label class="knopf datei-wahl">Sicherung einspielen<input type="file" accept=".zip,application/zip" id="sicherung-datei" hidden></label>
      </div>
      <p class="feldhinweis">Beim Einspielen wird nur ergänzt: Vorhandenes bleibt, doppelte Rezepte werden übersprungen. Rezepte im Papierkorb sind nicht in der Datei.</p>
      <p id="sicherung-status"></p>
      <details id="auto-sicherungen"><summary>Automatische Sicherungen (vor Updates)</summary><div><p class="laedt">…</p></div></details>
    </div>`;

  document.getElementById("sicherung-datei").onchange = async (ev) => {
    const datei = ev.target.files[0];
    if (!datei) return;
    const status = document.getElementById("sicherung-status");
    status.className = "laedt"; status.textContent = "Spiele Sicherung ein …";
    const form = new FormData();
    form.append("datei", datei);
    try {
      const e = await api("sicherung", { method: "POST", body: form });
      status.className = "ok";
      status.textContent = `Fertig: ${e.rezepte} Rezepte, ${e.kochbuecher} Kochbücher, ${e.plan} Plan-Einträge und ${e.sitzungen} Kochzeiten übernommen${e.uebersprungen ? `, ${e.uebersprungen} schon vorhandene Rezepte übersprungen` : ""}.`;
    } catch (err) { status.className = "fehler"; status.textContent = err.message; }
    ev.target.value = "";
  };

  document.getElementById("auto-sicherungen").ontoggle = async (ev) => {
    if (!ev.target.open) return;
    const liste = await api("sicherungen").catch(() => []);
    ev.target.querySelector("div").innerHTML = liste.length
      ? `<ul class="schlicht">${liste.map((x) => `<li><a href="api/sicherungen/${encodeURIComponent(x.name)}" download>${esc(x.name)}</a> <span class="feldhinweis">${Math.round(x.groesse / 1024)} KB</span></li>`).join("")}</ul>
         <p class="feldhinweis">Diese Sicherungen legt die App selbst an, bevor sie die Datenbank umstellt (z. B. beim Update auf 2.0). Einspielen wie oben.</p>`
      : '<p class="feldhinweis">Noch keine automatische Sicherung vorhanden.</p>';
  };

  const f = document.getElementById("f");

  function sammeln() {
    const d = {};
    const text = (n) => (f[n] ? f[n].value.trim() : undefined);
    for (const n of ["ha_url", "ha_token", "tts_entitaet", "tts_media_player", "ansage_text", "licht_entitaet", "einkauf_zielliste",
      "thema", "wetter_entitaet", "ki_anbieter", "ki_modell", "ki_api_key", "ki_basis_url", "ki_ersatz_anbieter", "ki_ersatz_modell", "ki_ersatz_api_key", "ki_ersatz_basis_url"]) {
      if (f[n]) d[n] = text(n);
    }
    for (const n of ["tts_aktiv", "push_aktiv", "licht_aktiv", "status_sensor", "einkauf_aufrunden", "brueche",
      "kochstart_erinnerung", "kochstart_letzter_aufruf", "kochstart_ansage", "tagesbilanz_sensor", "einkauf_nach_abteilung", "ki_mitlesen"]) d[n] = f[n].checked;
    d.kochstart_vorlauf_min = Math.max(0, parseInt(f.kochstart_vorlauf_min.value, 10) || 0);
    d.essenszeiten = { ...e.essenszeiten };
    for (const m of ["Frühstück", "Mittagessen", "Abendessen"]) if (f[`essen_${m}`].value) d.essenszeiten[m] = f[`essen_${m}`].value;
    d.timer_entitaeten = text("timer_entitaeten").split(/[,\s]+/).filter(Boolean);
    d.push_dienste = f.push_dienste_text ? text("push_dienste_text").split(/[,\s]+/).filter(Boolean)
      : [...f.querySelectorAll("input[name=push_dienste]:checked")].map((x) => x.value);
    d.grundvorrat = f.grundvorrat.value.split("\n").map((x) => x.trim()).filter(Boolean);
    d.altersfaktoren = {};
    for (const k of ["erwachsen", "1-3", "4-6", "7-9", "10-12", "13+"]) d.altersfaktoren[k] = parseFloat(f[`faktor_${k}`].value.replace(",", ".")) || 0;
    return d;
  }

  /** Modell und Adresse der Ollama-Felder; leeres Modell = Server wählt das passende. */
  function ollamaFelder(nur = "") {
    const p = nur || ["ki_", "ki_ersatz_"].find((x) => f[`${x}anbieter`].value === "ollama");
    return p ? { modell: f[`${p}modell`].value.trim(), url: f[`${p}basis_url`].value.trim() } : { modell: "", url: "" };
  }

  /** Bei Ollama Auswahl statt Textfeld zeigen; das Textfeld bleibt der gespeicherte Wert. */
  function modellAnzeigen(p, eigenes = false) {
    const ollama = f[`${p}anbieter`].value === "ollama", feld = f[`${p}modell`];
    if (ollama && !feld.value && !eigenes) feld.value = anbieter.ollama.modell;
    const bekannt = OLLAMA_MODELLE.some(([m]) => m === feld.value);
    f.querySelector(`[data-ollama-modell="${p}"]`).hidden = !ollama;
    f.querySelector(`[data-ollama-modell="${p}"] select`).value = bekannt ? feld.value : "eigenes";
    const text = f.querySelector(`[data-modell-text="${p}"]`);
    text.hidden = ollama && bekannt;
    text.querySelector("span").textContent = ollama ? "Name des eigenen Modells" : "Modell";
    const [a, b] = ["ki_", "ki_ersatz_"].map((x) => ollamaFelder(x));
    document.getElementById("ersatz-laden").hidden = !(f.ki_anbieter.value === "ollama" && f.ki_ersatz_anbieter.value === "ollama"
      && (a.modell !== b.modell || a.url !== b.url));
  }

  /** Anleitung zum API-Key passend zum gewählten Dienst (2.5). */
  function anleitungAnzeigen(p) {
    const dienst = f[`${p}anbieter`].value, el = f.querySelector(`[data-key-anleitung="${p}"]`);
    el.querySelector("summary").textContent = !dienst ? "Welchen Dienst soll ich nehmen?"
      : ANLEITUNGEN[dienst]?.ohneKey ? "Was muss ich hier eintragen?" : `So bekommst du den API-Key bei ${ANLEITUNGEN[dienst]?.name || dienst}`;
    el.querySelector("div").innerHTML = dienst ? anleitungHtml(dienst, true)
      : '<p>Wähle oben einen Dienst aus, dann steht hier Schritt für Schritt, wie du an den API-Key kommst. Was ein API-Key ist und welcher Dienst zu dir passt, liest du in der <a href="#/hilfe/ki">Hilfe zur KI</a>.</p>';
  }

  /** Gespeicherten Dienst mit Modell, Schlüssel (maskiert) und Adresse merken: Beim Hin- und Herwechseln
   *  des Dienstes kommen genau diese wieder, sonst löscht das nächste „Speichern“ den Schlüssel. */
  function kiMerken(neu) {
    for (const p of ["ki_", "ki_ersatz_"]) for (const n of ["anbieter", "modell", "api_key", "basis_url"]) e[`${p}${n}`] = neu[`${p}${n}`];
  }

  /** Nach dem Laden hat der Server Ollama eingetragen – Felder nachziehen, sonst löscht „Speichern“ das wieder. */
  async function ollamaNachziehen() {
    const neu = await api("einstellungen").catch(() => null);
    if (neu) kiMerken(neu);
    for (const p of ["ki_", "ki_ersatz_"]) {
      if (neu?.[`${p}anbieter`] !== "ollama" || !["", "ollama"].includes(f[`${p}anbieter`].value)) continue;
      for (const n of ["anbieter", "modell", "basis_url"]) f[`${p}${n}`].value = neu[`${p}${n}`];
      modellAnzeigen(p);
      anleitungAnzeigen(p);
    }
  }
  const ollamaStand = (gestartet = false) => lokaleKiAnzeigen(document.getElementById("lokale-ki-einst"), true, ollamaNachziehen, gestartet);

  async function speichern(still = false) {
    const neu = await api("einstellungen", { method: "PUT", body: sammeln() });
    kiMerken(neu);
    await einstellungen(true);
    if (!still) hinweis("Einstellungen gespeichert");
    return neu;
  }

  f.onsubmit = async (ev) => {
    ev.preventDefault();
    try {
      const d = sammeln();
      await speichern();
      await appInfo(true);
      // neue Verbindungsdaten → Seite neu laden, damit Listen aus HA erscheinen
      if (!status.addon && (d.ha_url !== e.ha_url || d.ha_token !== GEHEIM)) zeigeEinstellungen();
    } catch (err) { hinweis(err.message); }
  };

  f.onclick = async (ev) => {
    const b = ev.target.closest("button[data-a]");
    if (!b) return;
    b.disabled = true;
    try {
      if (b.dataset.a === "helfer") {
        await speichern(true);
        const neu = await api("ha/timer-helfer", { method: "POST" });
        f.timer_entitaeten.value = neu.timer_entitaeten.join(", ");
        hinweis("Timer-Helfer angelegt");
      } else if (b.dataset.a === "test") {
        await speichern(true);
        const r = await api("ha/test-meldung", { method: "POST" });
        hinweis(r.meldungen.length ? `Problem: ${r.meldungen.join(" ")}` : "Test-Meldung gesendet");
      } else if (b.dataset.a === "push-test") {
        await speichern(true);
        const r = await api("ha/test-meldung?nur=push", { method: "POST" });
        hinweis(r.meldungen.length ? `Problem: ${r.meldungen.join(" ")}` : "Push gesendet – schau aufs Handy");
      } else if (b.dataset.a === "licht-test") {
        await speichern(true);
        hinweis("Das Licht sollte jetzt blinken …");
        const r = await api("ha/test-meldung?nur=licht", { method: "POST" });
        hinweis(r.meldungen.length ? `Problem: ${r.meldungen.join(" ")}` : "Licht-Test fertig");
      } else if (b.dataset.a === "kochstart-test") {
        await speichern(true);
        const r = await api("ha/kochstart-test", { method: "POST" });
        hinweis(`Gesendet: ${r.text}`);
      } else if (b.dataset.a === "ki-test") {
        await speichern(true);
        const s = document.getElementById("ki-status");
        s.textContent = "Teste … (kann bis zu einer Minute dauern)";
        try { s.textContent = (await api("ki/test", { method: "POST" })).meldung; s.className = "ok"; }
        catch (err) { s.textContent = err.message; s.className = "fehler"; }
      } else if (b.dataset.a === "ki-ausgabe") {
        textFenster("Letzte KI-Ausgabe", letzteKiAusgabe());
      } else if (b.dataset.a === "ollama-laden") {
        await speichern(true);
        const s = document.getElementById("ollama-status");
        s.className = ""; s.textContent = "";
        const ziel = ollamaFelder(b.dataset.p);
        if (b.dataset.p) {
          // Leere Felder ersetzt der Server sonst durch die des Haupt-Dienstes (falscher Rechner)
          ziel.modell ||= anbieter.ollama.modell;
          ziel.url ||= anbieter.ollama.url;
        }
        if (!b.dataset.trotzdem) {
          const { hinweis: zuGross } = await api("lokale-ki/hinweis", { method: "POST", body: ziel });
          if (zuGross) {
            s.innerHTML = `<p>${esc(zuGross)}</p><div class="knopfzeile">
              <button type="button" data-a="ollama-laden" data-p="${b.dataset.p || ""}" data-trotzdem="1">Trotzdem laden</button>
              <button type="button" data-a="ollama-doch-nicht">Abbrechen</button></div>`;
            b.disabled = false;
            return;
          }
        }
        await api("lokale-ki/laden", { method: "POST", body: ziel });
        ollamaStand(true);
      } else if (b.dataset.a === "ollama-doch-nicht") {
        document.getElementById("ollama-status").textContent = "";
      } else if (b.dataset.a === "ollama-test") {
        // Ohne Speichern: getestet wird, was gerade in den Feldern steht
        const ziel = ollamaFelder();
        // Eingetragen, aber Modell oder Adresse leer: der Import nimmt dann den Standard, also auch der Test
        // (eine leere Adresse würde der Server sonst durch die zuletzt gespeicherte ersetzen)
        if ([f.ki_anbieter.value, f.ki_ersatz_anbieter.value].includes("ollama")) {
          ziel.modell ||= anbieter.ollama.modell;
          ziel.url ||= anbieter.ollama.url;
        }
        const s = document.getElementById("ollama-status");
        const fs = fortschrittStarten(s, "Test wird gestartet");
        try {
          const r = await api("lokale-ki/test", { method: "POST", body: { ...ziel, vorgang: fs.vorgang } });
          fs.stopp(); s.className = "ok"; s.textContent = r.meldung;
        } catch (err) { fs.stopp(); s.className = "fehler"; s.textContent = err.message; }
      } else if (b.dataset.a === "profil-weg") {
        await api("einstellungen", { method: "PUT", body: { haushalt_profile: e.haushalt_profile.filter((p) => p.name !== b.dataset.name) } });
        return zeigeEinstellungen();
      }
    } catch (err) { hinweis(err.message); }
    b.disabled = false;
  };
  f.onchange = async (ev) => {
    if (ev.target.name === "thema") {
      // sofort umschalten und merken, ohne auf „Speichern“ zu warten
      themaSetzen(ev.target.value);
      try { await api("einstellungen", { method: "PUT", body: { thema: ev.target.value } }); await einstellungen(true); }
      catch (err) { hinweis(err.message); }
      return;
    }
    if (ev.target.dataset.a === "ki-wechsel") {
      const p = ev.target.name.replace("anbieter", "");
      // Modellnamen gehören zum Dienst: nicht vom vorigen übernehmen
      f[`${p}modell`].value = ev.target.value === e[`${p}anbieter`] ? e[`${p}modell`]
        : ev.target.value === "ollama" ? lokaleKi.setup_modell || "" : "";
      // Schlüssel und Adresse ebenso: Ein API-Key darf nie an einen anderen Dienst gehen
      for (const n of ["api_key", "basis_url"]) f[`${p}${n}`].value = ev.target.value === e[`${p}anbieter`] ? e[`${p}${n}`] : "";
      f[`${p}modell`].placeholder = anbieter[ev.target.value]?.modell || "";
      f[`${p}api_key`].placeholder = anbieter[ev.target.value]?.key === false ? "bei lokalen Modellen meist leer" : "";
      f[`${p}basis_url`].placeholder = anbieter[ev.target.value]?.url || "Standard des Dienstes";
      if (ev.target.value === "ollama") document.getElementById("ollama-block").hidden = false;
      modellAnzeigen(p);
      anleitungAnzeigen(p);
      f.querySelector(`[data-key-anleitung="${p}"]`).open = !!ev.target.value && !ANLEITUNGEN[ev.target.value]?.ohneKey;
    }
    if (ev.target.dataset.a === "modell-wahl") {
      const p = ev.target.dataset.p, eigenes = ev.target.value === "eigenes";
      f[`${p}modell`].value = eigenes ? "" : ev.target.value;
      modellAnzeigen(p, eigenes);
      if (eigenes) f[`${p}modell`].focus();
    }
    if (/^ki_(ersatz_)?(modell|basis_url)$/.test(ev.target.name)) modellAnzeigen(ev.target.name.replace(/modell|basis_url/, ""), true);
  };
  modellAnzeigen("ki_");
  modellAnzeigen("ki_ersatz_");
  anleitungAnzeigen("ki_");
  anleitungAnzeigen("ki_ersatz_");
  ollamaStand();
}
