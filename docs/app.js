"use strict";

const STANDARD_REPO = "WalterGerig/Nacht-tracker";
const WORKFLOW = "nachtwecker.yml";

// Beschriftungen für die Einstellungen: [Abschnitt, Schlüssel, Text, Schrittweite]
const FELDER = {
  "Benachrichtigung": [
    ["benachrichtigung", "ab_score", "Nachricht ab Score (0–100)", 1],
    ["benachrichtigung", "naechte", "Nächte prüfen (2 = heute + morgen)", 1],
    [null, "vorhersage_naechte", "Nächte in der Übersicht", 1],
  ],
  "Sterne": [
    ["sterne", "bewoelkung_gut", "Bewölkung gut bis (%)", 1],
    ["sterne", "bewoelkung_schlecht", "Bewölkung schlecht ab (%)", 1],
    ["sterne", "regen_ab_mm", "Regen zählt ab (mm/h)", 0.1],
    ["sterne", "dunst_feuchte_ab", "Dunst ab Luftfeuchte (%)", 1],
    ["sterne", "dunst_faktor", "Dunst-Faktor (1 = kein Abzug)", 0.05],
    ["sterne", "mond_ignorieren_unter_prozent", "Mond ignorieren unter (%)", 1],
    ["sterne", "mond_strafe", "Mond-Abzug bei Vollmond (0–1)", 0.05],
    ["sterne", "gute_stunde_ab", "Gute Stunde ab Score", 1],
    ["sterne", "min_stunden", "Fenster mindestens (Stunden)", 1],
  ],
  "Nebel": [
    ["nebel", "ende_uhrzeit", "Fenster endet morgens um (Uhr)", 1],
    ["nebel", "taupunkt_abstand_gut", "Taupunkt-Abstand gut bis (°C)", 0.1],
    ["nebel", "taupunkt_abstand_schlecht", "Taupunkt-Abstand schlecht ab (°C)", 0.1],
    ["nebel", "feuchte_gut", "Luftfeuchte gut ab (%)", 1],
    ["nebel", "feuchte_schlecht", "Luftfeuchte schlecht unter (%)", 1],
    ["nebel", "wind_gut_kmh", "Wind gut bis (km/h)", 1],
    ["nebel", "wind_schlecht_kmh", "Wind schlecht ab (km/h)", 1],
    ["nebel", "sicht_gut_m", "Sichtweite gut bis (m)", 100],
    ["nebel", "sicht_schlecht_m", "Sichtweite schlecht ab (m)", 100],
    ["nebel", "regen_stopp_mm", "Kein Nebel-Score ab Regen (mm/h)", 0.1],
    ["nebel", "gute_stunde_ab", "Gute Stunde ab Score", 1],
    ["nebel", "min_stunden", "Fenster mindestens (Stunden)", 1],
  ],
};

const $ = (s) => document.querySelector(s);
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const repo = () => localStorage.getItem("repo") || STANDARD_REPO;
const token = () => localStorage.getItem("token") || "";
let config = null, configSha = null;

function zeige(text, dauer = 4000) {
  const m = $("#meldung");
  m.textContent = text;
  m.hidden = false;
  clearTimeout(zeige.t);
  zeige.t = setTimeout(() => (m.hidden = true), dauer);
}

async function api(pfad, optionen = {}) {
  const kopf = { Accept: "application/vnd.github+json", ...(optionen.headers || {}) };
  if (token()) kopf.Authorization = "Bearer " + token();
  const antwort = await fetch(`https://api.github.com/repos/${repo()}${pfad}`, { ...optionen, headers: kopf, cache: "no-store" });
  if (!antwort.ok) {
    let text = "";
    try { text = (await antwort.json()).message; } catch (_) {}
    throw new Error(`GitHub ${antwort.status}: ${text}`);
  }
  return antwort.status === 204 ? null : antwort;
}

const ausBase64 = (b64) => new TextDecoder().decode(Uint8Array.from(atob(b64.replace(/\n/g, "")), (c) => c.charCodeAt(0)));
const zuBase64 = (text) => btoa(Array.from(new TextEncoder().encode(text), (b) => String.fromCharCode(b)).join(""));

async function ladeDatei(pfad) {
  const daten = await (await api(`/contents/${pfad}?ref=main`)).json();
  return { text: ausBase64(daten.content), sha: daten.sha };
}

// ------------------------------------------------------------ Nächte

const klasse = (s) => (s >= 60 ? "gut" : s >= 40 ? "mittel" : "");

function balken(stunden) {
  if (!stunden || !stunden.length) return "";
  const s = stunden.map((h) => `<span class="${klasse(h.score)}" style="height:${Math.max(8, h.score)}%" title="${esc(h.zeit)}: ${h.score}"></span>`).join("");
  return `<div class="balken">${s}</div><div class="achse"><span>${esc(stunden[0].zeit)}</span><span>${esc(stunden[stunden.length - 1].zeit)}</span></div>`;
}

function zeile(art, info) {
  return `<div class="zeile">
    <div class="score ${klasse(info.score)}">${info.score}</div>
    <div><span class="art">${art}</span>${info.fenster ? " · " + esc(info.fenster) : ""}
      <div class="leise">${esc(info.begruendung)}</div>${balken(info.stunden)}</div>
  </div>`;
}

async function ladeNaechte() {
  $("#stand").textContent = "Lade …";
  try {
    const daten = JSON.parse((await ladeDatei("data/vorhersage.json")).text);
    const stand = new Date(daten.erstellt);
    $("#stand").textContent = "Stand: " + stand.toLocaleString("de-DE", { weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
    $("#orte-liste").innerHTML = daten.orte.map((ort) => `
      <h2 class="ort-titel">${esc(ort.name)}</h2>
      ${ort.naechte.map((n, i) => `
        <div class="karte">
          <div class="nacht-kopf">
            <h3>${i === 0 ? "Heute Nacht" : i === 1 ? "Morgen Nacht" : "Nacht"} · ${esc(n.datum_text)}</h3>
            <span class="leise">🌙 ${n.ereignisse.mond_prozent} %</span>
          </div>
          ${zeile("✨ Sterne", n.sterne)}
          ${zeile("🌫️ Nebel", n.nebel)}
        </div>`).join("")}`).join("");
  } catch (e) {
    $("#stand").textContent = "Konnte die Vorhersage nicht laden: " + e.message +
      (token() ? "" : " – ist das Repo öffentlich? Sonst Token unter Einstellungen eintragen.");
  }
}

async function starteLauf(test) {
  if (!token()) { zeige("Dafür brauchst du zuerst einen Token (Einstellungen)."); return; }
  try {
    await api(`/actions/workflows/${WORKFLOW}/dispatches`, {
      method: "POST",
      body: JSON.stringify({ ref: "main", inputs: { test: test ? "true" : "false" } }),
    });
    zeige(test ? "Test gestartet – Nachricht kommt in ca. 1 Minute." : "Prüfung gestartet – in ca. 1–2 Minuten auf „Neu laden“ tippen.", 6000);
  } catch (e) { zeige("Fehler: " + e.message, 8000); }
}

// ------------------------------------------------------------ Einstellungen

function ortFormular() {
  $("#orte-form").innerHTML = config.orte.map((o, i) => `
    <div class="ort-karte" data-i="${i}">
      <label>Name <input data-feld="name" value="${esc(o.name)}"></label>
      <div class="raster">
        <label>Breite (lat) <input data-feld="lat" type="number" step="any" inputmode="decimal" value="${o.lat}"></label>
        <label>Länge (lon) <input data-feld="lon" type="number" step="any" inputmode="decimal" value="${o.lon}"></label>
      </div>
      <label>Höhe (m) <input data-feld="hoehe_m" type="number" step="1" value="${o.hoehe_m ?? 0}"></label>
      <label class="haken"><input data-feld="sterne_melden" type="checkbox" ${o.sterne_melden !== false ? "checked" : ""}> Sterne melden</label>
      <label class="haken"><input data-feld="nebel_melden" type="checkbox" ${o.nebel_melden !== false ? "checked" : ""}> Nebel melden</label>
      <div class="knopfreihe">
        <button class="zweit" data-aktion="gps">📍 Aktueller Standort</button>
        <button class="zweit" data-aktion="weg">Entfernen</button>
      </div>
    </div>`).join("");
}

function werteFormular() {
  $("#werte-form").innerHTML = Object.entries(FELDER).map(([titel, felder]) => `
    <div class="karte"><h2>${titel}</h2><div class="raster">
      ${felder.map(([abschnitt, schluessel, text, schritt]) => {
        const wert = abschnitt ? config[abschnitt]?.[schluessel] : config[schluessel];
        return `<label>${text}<input type="number" step="${schritt}" inputmode="decimal"
          data-abschnitt="${abschnitt ?? ""}" data-schluessel="${schluessel}" value="${wert ?? ""}"></label>`;
      }).join("")}
    </div></div>`).join("");
}

function leseFormular() {
  document.querySelectorAll("#orte-form .ort-karte").forEach((karte) => {
    const ort = config.orte[+karte.dataset.i];
    karte.querySelectorAll("[data-feld]").forEach((el) => {
      const f = el.dataset.feld;
      ort[f] = el.type === "checkbox" ? el.checked : el.type === "number" ? parseFloat(el.value) : el.value.trim();
    });
  });
  document.querySelectorAll("#werte-form input").forEach((el) => {
    const zahl = parseFloat(el.value);
    if (Number.isNaN(zahl)) return;
    if (el.dataset.abschnitt) config[el.dataset.abschnitt][el.dataset.schluessel] = zahl;
    else config[el.dataset.schluessel] = zahl;
  });
}

function pruefe() {
  if (!config.orte.length) return "Mindestens ein Ort wird gebraucht.";
  for (const o of config.orte) {
    if (!o.name) return "Jeder Ort braucht einen Namen.";
    if (!(o.lat >= -90 && o.lat <= 90) || !(o.lon >= -180 && o.lon <= 180)) return `Koordinaten von „${o.name}“ stimmen nicht.`;
  }
  return null;
}

async function ladeConfig() {
  if (!token()) { $("#config-bereich").hidden = true; return; }
  try {
    const datei = await ladeDatei("config.json");
    config = JSON.parse(datei.text);
    configSha = datei.sha;
    ortFormular();
    werteFormular();
    $("#config-bereich").hidden = false;
  } catch (e) { zeige("Einstellungen nicht ladbar: " + e.message, 8000); }
}

async function speichereConfig() {
  leseFormular();
  const fehler = pruefe();
  if (fehler) { zeige(fehler); return; }
  const knopf = $("#config-speichern");
  knopf.disabled = true;
  try {
    const antwort = await api("/contents/config.json", {
      method: "PUT",
      body: JSON.stringify({
        message: "Einstellungen über die App geändert",
        content: zuBase64(JSON.stringify(config, null, 2) + "\n"),
        sha: configSha,
        branch: "main",
      }),
    });
    configSha = (await antwort.json()).content.sha;
    zeige("Gespeichert ✔ Die Übersicht wird in 1–2 Minuten neu berechnet.", 6000);
  } catch (e) {
    zeige("Speichern fehlgeschlagen: " + e.message + (e.message.includes("409") ? " – bitte Seite neu laden." : ""), 8000);
  } finally { knopf.disabled = false; }
}

// ------------------------------------------------------------ Ereignisse

document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("aktiv", t === tab));
  $("#naechte").hidden = tab.dataset.tab !== "naechte";
  $("#einstellungen").hidden = tab.dataset.tab !== "einstellungen";
  if (tab.dataset.tab === "einstellungen" && !config) ladeConfig();
}));

$("#neu-laden").addEventListener("click", ladeNaechte);
$("#jetzt-pruefen").addEventListener("click", () => starteLauf(false));
$("#test-senden").addEventListener("click", () => starteLauf(true));
$("#config-speichern").addEventListener("click", speichereConfig);

$("#repo").value = repo();
$("#token").value = token();
$("#token-speichern").addEventListener("click", () => {
  localStorage.setItem("repo", $("#repo").value.trim() || STANDARD_REPO);
  localStorage.setItem("token", $("#token").value.trim());
  config = null;
  zeige("Gespeichert.");
  ladeConfig();
  ladeNaechte();
});
$("#token-loeschen").addEventListener("click", () => {
  localStorage.removeItem("token");
  $("#token").value = "";
  config = null;
  $("#config-bereich").hidden = true;
  zeige("Token gelöscht.");
});

$("#ort-neu").addEventListener("click", () => {
  leseFormular();
  config.orte.push({ name: "Neuer Ort", lat: 50.495, lon: 12.138, hoehe_m: 400, sterne_melden: true, nebel_melden: true });
  ortFormular();
});

$("#orte-form").addEventListener("click", (ev) => {
  const knopf = ev.target.closest("button[data-aktion]");
  if (!knopf) return;
  const karte = knopf.closest(".ort-karte");
  const i = +karte.dataset.i;
  if (knopf.dataset.aktion === "weg") {
    leseFormular();
    if (confirm(`„${config.orte[i].name}“ wirklich entfernen? (Wird erst mit „Speichern“ übernommen.)`)) {
      config.orte.splice(i, 1);
      ortFormular();
    }
  } else if (knopf.dataset.aktion === "gps") {
    if (!navigator.geolocation) { zeige("Standort wird nicht unterstützt."); return; }
    zeige("Suche Standort …");
    navigator.geolocation.getCurrentPosition((pos) => {
      karte.querySelector('[data-feld="lat"]').value = pos.coords.latitude.toFixed(5);
      karte.querySelector('[data-feld="lon"]').value = pos.coords.longitude.toFixed(5);
      if (pos.coords.altitude != null) karte.querySelector('[data-feld="hoehe_m"]').value = Math.round(pos.coords.altitude);
      zeige(`Standort übernommen (±${Math.round(pos.coords.accuracy)} m). Nicht vergessen: Speichern.`);
    }, (err) => zeige("Kein Standort: " + err.message), { enableHighAccuracy: true, timeout: 20000 });
  }
});

ladeNaechte();
