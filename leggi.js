// Leggi: il lettore di PDF (lato server: leggi.py).
// Le pagine si disegnano solo quando stanno per vedersi. Ogni foglio contiene «dentro», grande quanto la pagina in punti e poi
// ingrandito e girato tutto insieme: immagine, parole da selezionare, link e risultati della ricerca restano sempre allineati.
(() => {
"use strict";
const $ = id => document.getElementById(id), corpo = document.body, lettore = $("lettore"), scorri = $("scorri"), fogli = $("fogli");
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const TAGLIE = [.25, .33, .5, .67, .75, 1, 1.25, 1.5, 2, 3, 4], PUNTO = 96 / 72;            // 100% = grandezza vera
const attendi = ms => new Promise(ok => setTimeout(ok, ms));
const ritarda = (f, ms) => { let t; const g = () => { clearTimeout(t); t = setTimeout(f, ms); }; g.ferma = () => clearTimeout(t); return g; };
let doc = null, attuale = 0, scala = 1, giro = 0, zoom = "largo", altezze = [], elementi = [], parole = new Map();
let apertura = 0;                                                                          // cambia a ogni PDF: le risposte vecchie si buttano

// ------------------------------------------------------------ parlare con il programma
const spiega = e => e instanceof TypeError ? "Il programma non risponde: riaprilo con l’icona «Plico - Editor PDF» e riprova." : e.message;
async function chiedi(url, dati) {
  const mio = apertura;
  for (let volta = 0; ; volta++) {
    const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "X-Anonimizzatore": "1" }, body: JSON.stringify({ id: doc.id, ...dati }) });
    if (mio !== apertura) throw new Error("vecchio");
    if (r.headers.has("X-Scaduto") && !volta) { await rimanda(); continue; }
    if (!(r.headers.get("Content-Type") || "").includes("json")) return r;
    const j = await r.json();
    if (j.errore) throw new Error(j.errore);
    return j;
  }
}
const manda = (file, id, busta) => fetch("/leggi/carica", { method: "POST", body: file, headers: { "Content-Type": "application/octet-stream", "X-Anonimizzatore": "1", "X-Nome": encodeURIComponent(file.name), ...(id && { "X-Id": id }), ...(busta && { "X-Busta": busta.id }) } });
let rimando = null;                                                                       // il programma si e' riavviato, o e' passata un'ora
function rimanda() {
  const { file, id, busta } = doc;
  return rimando ||= Promise.resolve(busta && p7mPDF.rinnova(busta)).then(() => manda(file, id, busta)).then(r => r.json()).then(r => { if (r.errore) throw new Error(r.errore); window.compilaPDF?.dimentica(); }).finally(() => rimando = null);
}
function scarica(file, nome = file.name) {
  const a = document.createElement("a"), u = URL.createObjectURL(file);
  a.href = u; a.download = nome; a.click(); setTimeout(() => URL.revokeObjectURL(u), 60000);
}
function avvisa(testo, nome, fai) {
  $("notizia").hidden = !testo; delete $("notizia").dataset.tono;
  $("notizia").firstElementChild.textContent = testo || "";
  const b = $("notizia").querySelector("[data-fai]");
  b.hidden = !fai; b.textContent = nome || ""; b.onclick = fai || null;
}
$("notizia").querySelector("[data-via]").onclick = () => avvisa("");

// ------------------------------------------------------------ recenti: nome, punto di lettura e segnalibri, solo in questo browser
const memoria = {
  acceso: () => localStorage.getItem("leggi_ricorda") !== "no",
  async deposito(modo, fai) {
    const db = await (this.db ||= new Promise((ok, ko) => {
      const r = indexedDB.open("plico-leggi", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("recenti", { keyPath: "impronta" });
      r.onsuccess = () => ok(r.result); r.onerror = () => ko(r.error);
    }));
    return new Promise((ok, ko) => {
      const t = db.transaction("recenti", modo), r = fai(t.objectStore("recenti"));
      t.oncomplete = () => ok(r?.result); t.onerror = t.onabort = () => ko(t.error);
    });
  },
  prendi(k) { return this.deposito("readonly", d => d.get(k)).catch(() => null); },
  async tutti() { return (await this.deposito("readonly", d => d.getAll()).catch(() => null) || []).sort((a, b) => b.quando - a.quando); },
  async metti(v) {
    if (!this.acceso()) return;
    await this.deposito("readwrite", d => d.put(v)).catch(() => {});
    for (const x of (await this.tutti()).slice(30)) await this.togli(x.impronta);
  },
  togli(k) { return this.deposito("readwrite", d => d.delete(k)).catch(() => {}); },
  svuota() { return this.deposito("readwrite", d => d.clear()).catch(() => {}); }
};
async function impronta(f) {
  const b = new Uint8Array(await crypto.subtle.digest("SHA-256", await f.arrayBuffer()));
  return [...b.slice(0, 16)].map(x => x.toString(16).padStart(2, "0")).join("");
}
const quandoDetto = t => {
  const g = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(t).setHours(0, 0, 0, 0)) / 864e5);
  return g <= 0 ? "oggi" : g === 1 ? "ieri" : new Date(t).toLocaleDateString("it-IT");
};
async function mostraRecenti() {
  const lista = await memoria.tutti(), ul = $("recenti").querySelector("ul");
  $("ricorda").checked = memoria.acceso();
  $("recenti").hidden = !lista.length && memoria.acceso();
  $("svuota").hidden = !lista.length;
  ul.replaceChildren(...lista.map(v => {
    const li = document.createElement("li");
    li.innerHTML = `<button type="button"><b>${esc(v.nome)}</b><small>Pagina ${v.pagina + 1} di ${v.pagine} · ${quandoDetto(v.quando)}${v.segnalibri?.length ? ` · ${v.segnalibri.length} segnalibr${v.segnalibri.length === 1 ? "o" : "i"}` : ""}</small></button><button type="button" title="Togli dai recenti" aria-label="Togli ${esc(v.nome)} dai recenti">✕</button>`;
    li.firstChild.onclick = () => riapri(v);
    li.lastChild.onclick = async () => { await memoria.togli(v.impronta); mostraRecenti(); };
    return li;
  }));
}
const dillo = (testo, classe = "errore") => { $("messaggio").className = testo ? classe : ""; $("messaggio").textContent = testo; };
async function riapri(v) {
  dillo("");
  if (!v.maniglia) {                                                                      // Firefox, o file trascinato: il browser non sa dov'e'
    dillo(`Questo browser non può riaprire da solo «${v.nome}»: scegli di nuovo il file e torni a pagina ${v.pagina + 1}.`, "avviso");
    return $("file").click();
  }
  try {
    const come = { mode: "read" };
    if (await v.maniglia.queryPermission(come) !== "granted" && await v.maniglia.requestPermission(come) !== "granted") return dillo("Senza il permesso del browser non posso aprire il file.", "avviso");
    await apri(await v.maniglia.getFile(), { maniglia: v.maniglia, da: v });
  } catch (e) {
    dillo(e.name === "NotFoundError" ? `«${v.nome}» non è più dov’era: è stato spostato, rinominato o cancellato. Cercalo e trascinalo qui.` : spiega(e));
  }
}
$("svuota").onclick = async () => {
  const n = (await memoria.tutti()).reduce((t, v) => t + (v.segnalibri?.length || 0), 0);
  if (n && !confirm(`Svuoto i file recenti? Si perdono anche i segnalibri che hai messo (${n}). I PDF restano dove sono.`)) return;
  await memoria.svuota(); mostraRecenti();
};
$("ricorda").onchange = async e => {
  if (!e.target.checked && (await memoria.tutti()).length) {
    if (!confirm("Smetto di ricordare e cancello l’elenco dei recenti, con i segnalibri? I PDF restano dove sono.")) { e.target.checked = true; return; }
    await memoria.svuota();
  }
  localStorage.setItem("leggi_ricorda", e.target.checked ? "si" : "no");
  mostraRecenti();
};
function ricorda() {
  if (!doc?.impronta) return;
  const p = posizione();
  return memoria.metti({ impronta: doc.impronta, nome: doc.busta?.nome || doc.nome, pagine: doc.pagine.length, pagina: p.n, punto: p.y, quando: Date.now(), maniglia: doc.maniglia, segnalibri: doc.segnalibri, vista: { zoom, giro, disposizione: $("disposizione").value } });
}
const ricordaPoi = ritarda(ricorda, 600);
addEventListener("pagehide", ricorda);

// ------------------------------------------------------------ aprire e chiudere
async function apri(file, { maniglia, da, passato } = {}) {
  if (window.compilaPDF && !compilaPDF.lascia() || window.controllaPDF && !controllaPDF.lascia()) return;
  const mio = ++apertura;
  dillo("⏳ Apro il PDF…", "avviso"); if (doc) avvisa("Apro il PDF…");
  try {
    const scelto = file;
    if (p7mPDF.e(file)) file = await p7mPDF.apri(file);
    if (mio !== apertura) return;
    const busta = p7mPDF.busta(file);
    if (busta && !busta.pdf) return await apriSenzaPDF(file, busta, mio);
    if (!/\.pdf$/i.test(file.name)) throw new Error(`«${file.name}» non è un PDF.`);
    const chiave = passato ? null : await impronta(scelto);
    const r = await (await manda(file, null, busta)).json();
    if (mio !== apertura) return;
    if (r.errore) throw new Error(r.errore);
    const suo = chiave && await memoria.prendi(chiave) || da || {};
    if (da && da.impronta !== chiave) await memoria.togli(da.impronta);                   // il file e' cambiato: segnalibri e pagina passano al nuovo
    ricordaPoi.ferma(); if (doc) await ricorda();
    if (mio !== apertura) return;
    doc = { ...r, busta, contenuto: file, file: window.passwordPDF.aperto(file), impronta: chiave, maniglia: maniglia || suo.maniglia, segnalibri: (suo.segnalibri || []).filter(n => n < r.pagine.length) };
    zoom = suo.vista?.zoom || localStorage.getItem("leggi_zoom") || "largo"; giro = suo.vista?.giro || 0;
    if (!isNaN(zoom)) zoom = Number(zoom);
    $("disposizione").value = suo.vista?.disposizione || localStorage.getItem("leggi_disposizione") || "una";
    parole = new Map(); indietro = []; $("torna").hidden = true; $("cerca").value = ""; azzeraRicerca();
    corpo.classList.add("leggendo"); lettore.hidden = false; dillo(""); avvisa("");
    $("nomeFile").textContent = $("nomeFile").title = busta?.nome || doc.nome; document.title = doc.nome + " - Leggi"; $("senzaFirma").hidden = !busta;
    $("diQuante").textContent = "di " + doc.pagine.length;
    window.passaggioPDF?.reset(); window.passaggioPDF?.risultato(doc.file, doc.nome);
    costruisci(); preparaPannello();
    vai(Math.min(suo.pagina || 0, doc.pagine.length - 1), suo.punto || 0);
    if (suo.pagina) avvisa(`Riprendi da pagina ${suo.pagina + 1}.`, "Torna all’inizio", () => { vai(0); avvisa(""); });
    scorri.focus({ preventScroll: true });
    ricordaPoi();
    leggiFirme();
    dispatchEvent(new Event("leggi-aperto"));
  } catch (e) {
    if (mio !== apertura) return;
    if (doc) { dillo(""); avvisa(spiega(e)); } else dillo(spiega(e));
  }
}
async function scegliFile() {
  if (!window.showOpenFilePicker) return $("file").click();
  try {
    const [m] = await showOpenFilePicker({ types: [{ description: "PDF, anche firmati (.p7m)", accept: { "application/pdf": [".pdf"], "application/pkcs7-mime": [".p7m"] } }] });
    apri(await m.getFile(), { maniglia: m });
  } catch (e) { if (e.name !== "AbortError") $("file").click(); }
}
$("zona").onclick = $("altro").onclick = scegliFile;
$("file").onchange = e => { const f = e.target.files[0]; e.target.value = ""; if (f) apri(f); };
addEventListener("dragover", e => { e.preventDefault(); $("zona").classList.add("sopra"); });
addEventListener("dragleave", e => { if (!e.relatedTarget) $("zona").classList.remove("sopra"); });
addEventListener("drop", async e => {
  e.preventDefault(); $("zona").classList.remove("sopra");
  const f = e.dataTransfer.files[0], m = e.dataTransfer.items[0]?.getAsFileSystemHandle?.();      // da chiedere subito, prima di ogni attesa
  if (f) apri(f, { maniglia: await Promise.resolve(m).catch(() => null) });
});

// ------------------------------------------------------------ i fogli
const girata = n => giro % 180 ? [doc.pagine[n][1], doc.pagine[n][0]] : doc.pagine[n];
const guarda = new IntersectionObserver(voci => {
  for (const { target: f, isIntersecting: si } of voci) { f._vicino = si; if (si) vicini.add(f); else { vicini.delete(f); svuota(f); } }
  servi();
}, { root: scorri, rootMargin: "2500px 0px" });
// Le immagini si chiedono poche per volta, scegliendo ogni volta la pagina piu' vicina a quella che si guarda: scorrendo in
// fretta, quelle gia' passate non si chiedono nemmeno.
const vicini = new Set(), INSIEME = 3;
let inCorso = 0;
function servi() {
  const z = doc && definizione(), meta = scorri.scrollTop + scorri.clientHeight / 2;
  const lontano = f => Math.max(0, altezze[f.dataset.n] - meta, meta - altezze[f.dataset.n] - f.offsetHeight);
  while (inCorso < INSIEME) {
    let scelto = null, quanto = Infinity;
    for (const f of vicini) if (f._z !== z && f._attesa !== z && lontano(f) < quanto) { scelto = f; quanto = lontano(f); }
    if (!scelto) return;
    inCorso++;
    riempi(scelto, z).finally(() => { inCorso--; servi(); });
  }
}
function costruisci() {
  guarda.disconnect(); vicini.clear(); elementi = [];
  const come = $("disposizione").value, file = [], n = doc.pagine.length;
  for (let i = 0; i < n;) { const q = come === "una" || come === "libro" && !i ? 1 : 2; file.push([i, q === 2 && i + 1 < n ? i + 1 : null, come === "libro" && !i]); i += q; }
  fogli.replaceChildren(...file.map(([a, b, copertina]) => {
    const fila = document.createElement("div"); fila.className = "fila";
    if (copertina && n > 1) fila.append(Object.assign(document.createElement("div"), { className: "vuoto" }));
    for (const i of b === null ? [a] : [a, b]) {
      const f = document.createElement("div"); f.className = "foglio"; f.dataset.n = i; f.setAttribute("aria-label", "Pagina " + (i + 1)); f.setAttribute("role", "group");
      elementi[i] = f; fila.append(f);
    }
    return fila;
  }));
  misura();
  elementi.forEach(f => guarda.observe(f));
}
function misura() {
  const due = $("disposizione").value !== "una" && doc.pagine.length > 1, W = Math.max(...doc.pagine.map((_, n) => girata(n)[0])), H = Math.max(...doc.pagine.map((_, n) => girata(n)[1]));
  const largo = (scorri.clientWidth - 34 - (due ? 6 : 0)) / (W * (due ? 2 : 1));
  scala = zoom === "largo" ? Math.min(largo, due ? 9 : 2.2) : zoom === "intera" ? Math.min(largo, (scorri.clientHeight - 32) / H) : zoom * PUNTO;
  scala = Math.max(.08, scala);
  for (const [n, f] of elementi.entries()) {
    const [w, h] = girata(n); f.style.width = w * scala + "px"; f.style.height = h * scala + "px";
    if (f.firstChild) gira(f.firstChild, n);
  }
  const v = fogli.querySelector(".vuoto"); if (v) v.style.width = girata(0)[0] * scala + "px";
  altezze = elementi.map(f => f.offsetTop);
  const s = $("ingrandimento"), testo = Math.round(scala / PUNTO * 100) + "%", nota = [...s.options].find(o => o.value === String(zoom));
  if (nota) s.value = nota.value; else { s.lastElementChild.textContent = testo; s.value = "libero"; }
  s.title = testo;
}
function gira(d, n) {
  const [w, h] = doc.pagine[n], s = scala;
  d.style.width = w + "px"; d.style.height = h + "px";
  d.style.transform = { 0: "", 90: `translate(${h * s}px,0) rotate(90deg)`, 180: `translate(${w * s}px,${h * s}px) rotate(180deg)`, 270: `translate(0,${w * s}px) rotate(270deg)` }[giro] + ` scale(${s})`;
}
const definizione = () => { const z = scala * Math.min(devicePixelRatio || 1, 3); return [.5, .75, 1, 1.5, 2, 2.5, 3, 4, 5].find(x => x >= z * .98) || 6; };
const indirizzo = (n, z) => `/leggi/pagina?id=${doc.id}&n=${n}&z=${z}&v=${doc.versione || 0}`;
async function carica(n, z) {                                                             // l'immagine pronta da mostrare
  const mio = apertura;
  for (let volta = 0; ; volta++) {
    const i = new Image(); i.alt = ""; i.src = indirizzo(n, z);
    try { await i.decode(); return i; } catch {
      if (mio !== apertura || volta) return null;
      const r = await fetch(i.src).catch(() => null);
      if (r?.headers.has("X-Scaduto")) await rimanda().catch(() => {}); else if (!r) await attendi(800); else return null;
    }
  }
}
async function riempi(f, z) {
  const n = Number(f.dataset.n), mio = apertura;
  if (!f.firstChild) {
    const d = document.createElement("div"); d.className = "dentro"; d.innerHTML = '<div class="luci"></div><div class="parole"></div><div class="collegamenti"></div>';
    gira(d, n); f.append(d); accendi(n); dispatchEvent(new CustomEvent("leggi-foglio", { detail: d }));
  }
  f._attesa = z;
  const i = await carica(n, z);
  if (mio !== apertura || f._attesa !== z) return;
  f._attesa = 0;
  if (!f.firstChild) return;
  f.classList.toggle("rotta", !i);
  f._z = z;                                                                               // anche se rovinata: non si richiede all'infinito
  if (i) { f.querySelector("img")?.remove(); f.firstChild.prepend(i); }
  scritte(f, n);
}
function svuota(f) {
  const s = getSelection();
  if (!f.firstChild || !s.isCollapsed && s.containsNode(f, true)) return;                  // il testo scelto non sparisce scorrendo
  f.replaceChildren(); f._z = f._attesa = 0;
}
const tela = document.createElement("canvas").getContext("2d");
async function scritte(f, n) {
  let t = parole.get(n);
  if (!t) try { t = await chiedi("/leggi/testo", { pagina: n }); parole.set(n, t); } catch { return; }
  if (!f.firstChild || f.querySelector(".parole").firstChild) return;
  f.querySelector(".parole").append(...t.parole.map(([w, x0, y0, x1, y1, riga], i) => {
    const s = document.createElement("span"), alta = Math.max(1, (y1 - y0) * .86), fine = t.parole[i + 1]?.[5] !== riga;
    tela.font = `${alta}px Arial`;
    // lo spazio arriva giusto alla parola dopo: ne' buchi ne' sovrapposizioni nella selezione
    const scala = (x1 - x0) / (tela.measureText(w).width || 1) || 1, spazio = fine ? 0 : Math.max(0, t.parole[i + 1][1] - x1) / scala - tela.measureText(" ").width;
    s.textContent = w + (fine ? "\n" : " ");
    s.style.cssText = `left:${x0}px;top:${y0}px;font-size:${alta}px;height:${y1 - y0}px;line-height:${y1 - y0}px;word-spacing:${spazio}px;transform:scaleX(${scala})`;
    return s;
  }));
  f.querySelector(".collegamenti").append(...t.link.map(([x0, y0, x1, y1, dove, y]) => {
    const a = document.createElement("a");
    a.style.cssText = `left:${x0}px;top:${y0}px;width:${x1 - x0}px;height:${y1 - y0}px`;
    if (typeof dove === "number") { a.href = "#pagina-" + (dove + 1); a.title = "Vai a pagina " + (dove + 1); a.onclick = e => { e.preventDefault(); salta(dove, y); }; }
    else { a.href = a.title = dove; a.target = "_blank"; a.rel = "noopener noreferrer"; }
    a.setAttribute("aria-label", a.title);
    return a;
  }));
  if (t.daLeggere && !doc.dettoScansione) { doc.dettoScansione = true; avvisa("Ci sono pagine fotografate: per cercare e copiare il testo va prima riconosciuto.", "Leggi le scansioni", leggiScansioni); }
}
const ridisegna = ritarda(servi, 160);

// ------------------------------------------------------------ muoversi
function posizione() {                                                                    // pagina in alto e a che punto (0-1)
  const y = scorri.scrollTop + 8; let a = 0, b = altezze.length - 1;
  while (a < b) { const m = a + b + 1 >> 1; if (altezze[m] <= y) a = m; else b = m - 1; }
  while (a && altezze[a - 1] === altezze[a]) a--;
  return { n: a, y: Math.max(0, Math.min(1, (y - 8 - altezze[a]) / (elementi[a]?.offsetHeight || 1))) };
}
function vai(n, y = 0) {
  n = Math.max(0, Math.min(doc.pagine.length - 1, n));
  scorri.scrollTop = altezze[n] + y * elementi[n].offsetHeight - (y ? 0 : 6);
  segnaQui();
}
let indietro = [];
function salta(n, y) {                                                                    // da un link o dall'indice: si puo' tornare
  indietro.push(posizione());
  const t = $("torna"), prima = indietro.at(-1); t.hidden = false; t.textContent = `↩ Torna a pagina ${prima.n + 1}`;
  t.onclick = () => { const p = indietro.pop(); vai(p.n, p.y); if (indietro.length) t.textContent = `↩ Torna a pagina ${indietro.at(-1).n + 1}`; else t.hidden = true; };
  const h = doc.pagine[n][1];
  vai(n, y > 0 && y < h && !giro ? Math.max(0, y - 24) / h : 0);
}
function segnaQui() {
  if (!doc || !altezze.length) return;
  const meta = scorri.scrollTop + scorri.clientHeight * .4; let n = posizione().n;
  while (n + 1 < altezze.length && altezze[n + 1] <= meta && altezze[n + 1] !== altezze[n]) n++;
  if (scorri.scrollTop + scorri.clientHeight >= scorri.scrollHeight - 2 && scorri.scrollTop > 0) n = altezze.length - 1;
  attuale = n;
  if (document.activeElement !== $("pagina")) $("pagina").value = n + 1;
  $("prima").disabled = !n; $("dopo").disabled = n >= doc.pagine.length - 1;
  const s = doc.segnalibri.includes(n); $("segna").setAttribute("aria-pressed", String(s)); $("segna").title = s ? "Togli il segnalibro da questa pagina" : "Metti un segnalibro a questa pagina";
  evidenziaPannello();
}
let quadro = 0;
scorri.addEventListener("scroll", () => { quadro ||= requestAnimationFrame(() => { quadro = 0; segnaQui(); }); ricordaPoi(); });
const passo = verso => { const q = $("disposizione").value === "una" ? 1 : 2; let n = attuale + verso; while (q > 1 && altezze[n] === altezze[attuale] && altezze[n + verso] !== undefined) n += verso; vai(n); };
$("prima").onclick = () => passo(-1); $("dopo").onclick = () => passo(1);
$("pagina").onfocus = e => e.target.select();
$("pagina").onchange = e => { const n = parseInt(e.target.value, 10); if (n) vai(n - 1); e.target.value = attuale + 1; };
$("pagina").onkeydown = e => { if (e.key === "Enter") { e.target.onchange(e); scorri.focus({ preventScroll: true }); } };

// ------------------------------------------------------------ vista
function rifai(cosa = misura) { const p = posizione(); cosa(); vai(p.n, p.y || 0); ridisegna(); ricordaPoi(); }
function ingrandisci(z) { zoom = z; if (isNaN(z) || TAGLIE.includes(z)) localStorage.setItem("leggi_zoom", z); rifai(); }
const taglia = verso => { const ora = scala / PUNTO; ingrandisci(verso > 0 ? TAGLIE.find(t => t > ora * 1.02) || 4 : TAGLIE.findLast(t => t < ora * .98) || .25); };
$("meno").onclick = () => taglia(-1); $("piu").onclick = () => taglia(1);
$("ingrandimento").onchange = e => ingrandisci(isNaN(e.target.value) ? e.target.value : Number(e.target.value));
scorri.addEventListener("wheel", e => { if (!e.ctrlKey) return; e.preventDefault(); ingrandisci(Math.max(.25, Math.min(4, scala / PUNTO * Math.exp(-e.deltaY / 500)))); }, { passive: false });
let largaPrima = 0;
new ResizeObserver(() => { const w = scorri.clientWidth + "x" + scorri.clientHeight; if (doc && w !== largaPrima) { largaPrima = w; rifai(); } }).observe(scorri);
$("disposizione").onchange = e => { localStorage.setItem("leggi_disposizione", e.target.value); rifai(costruisci); };
$("gira").onclick = () => { giro = (giro + 90) % 360; rifai(); };
const carta = v => { lettore.dataset.carta = $("carta").value = v; localStorage.setItem("leggi_carta", v); };
$("carta").onchange = e => carta(e.target.value); carta(localStorage.getItem("leggi_carta") || "bianca");
const tendina = document.querySelector(".tendina");
addEventListener("pointerdown", e => { if (!tendina.contains(e.target)) tendina.open = false; });
for (const b of tendina.querySelectorAll("button")) b.addEventListener("click", () => tendina.open = false);

// ------------------------------------------------------------ pannello: miniature, indice, segnalibri, trovati
const parte = p => document.querySelector(`#pannelloLettore [data-p=${p}]`);
const guardaPiccole = new IntersectionObserver(voci => {
  for (const v of voci) if (v.isIntersecting) { guardaPiccole.unobserve(v.target); carica(Number(v.target.dataset.n), .3).then(i => { if (i) v.target.firstChild.style.backgroundImage = `url("${i.src}")`; }); }
}, { root: $("miniature"), rootMargin: "300px" });
function voce(n, testo, sotto, fai) {
  const b = document.createElement("button"); b.type = "button"; b.className = "voce"; b.dataset.n = n; b.textContent = testo;
  if (sotto) b.append(Object.assign(document.createElement("small"), { textContent: sotto }));
  b.onclick = fai || (() => salta(n)); return b;
}
function preparaPannello() {
  guardaPiccole.disconnect();
  $("miniature").replaceChildren(...doc.pagine.map(([w, h], n) => {
    const b = document.createElement("button"); b.type = "button"; b.dataset.n = n; b.setAttribute("aria-label", "Pagina " + (n + 1));
    b.innerHTML = `<i style="aspect-ratio:${w}/${h};max-height:150px"></i>${n + 1}`; b.onclick = () => vai(n); guardaPiccole.observe(b); return b;
  }));
  const minimo = Math.min(...doc.indice.map(v => v[0]));
  parte("indice").replaceChildren(...(doc.indice.length ? doc.indice.map(([l, t, n]) => { const b = voce(n, t, "Pagina " + (n + 1)); b.style.paddingLeft = 8 + Math.min(5, l - minimo) * 13 + "px"; return b; }) : ["Questo PDF non ha un indice."]));
  mostraSegnalibri(); evidenziaPannello();
}
function mostraSegnalibri() {
  parte("segnalibri").replaceChildren(...(doc.segnalibri.length ? doc.segnalibri.map(n => {
    const d = document.createElement("div"), x = document.createElement("button"); d.className = "conX"; x.type = "button"; x.textContent = "✕"; x.setAttribute("aria-label", "Togli il segnalibro di pagina " + (n + 1)); x.onclick = () => segna(n); d.append(voce(n, "Pagina " + (n + 1)), x); return d;
  }) : ["Nessun segnalibro. Per metterne uno premi il simbolo del nastro in alto."]));
}
function segna(n) {
  doc.segnalibri = doc.segnalibri.includes(n) ? doc.segnalibri.filter(x => x !== n) : [...doc.segnalibri, n].sort((a, b) => a - b);
  mostraSegnalibri(); segnaQui(); ricorda();
  if (!memoria.acceso() && doc.segnalibri.length) avvisa("I segnalibri si perdono chiudendo: «Ricorda i file recenti» è spento.");
}
$("segna").onclick = () => segna(attuale);
let evidenziata = -1;
function evidenziaPannello() {
  if ($("pannelloLettore").hidden) return;
  const m = $("miniature").children[attuale];
  if (m && (evidenziata !== attuale || !m.classList.contains("qui"))) {
    $("miniature").querySelector(".qui")?.classList.remove("qui"); m.classList.add("qui"); evidenziata = attuale;
    const c = $("miniature"); if (!c.hidden && (m.offsetTop < c.scrollTop || m.offsetTop + m.offsetHeight > c.scrollTop + c.clientHeight)) c.scrollTop = m.offsetTop - c.clientHeight / 3;
  }
  let qui = null; for (const b of parte("indice").children) { b.classList.remove("qui"); if (Number(b.dataset.n) <= attuale) qui = b; }
  qui?.classList.add("qui");
}
function apriParte(p) {
  $("pannelloLettore").hidden = false; $("mostraPannello").setAttribute("aria-expanded", "true");
  for (const t of document.querySelectorAll("#pannelloLettore [role=tab]")) t.setAttribute("aria-selected", String(t.dataset.parte === p));
  for (const d of document.querySelectorAll("#pannelloLettore [data-p]")) d.hidden = d.dataset.p !== p;
  evidenziata = -1; evidenziaPannello();
}
for (const t of document.querySelectorAll("#pannelloLettore [role=tab]")) t.onclick = () => apriParte(t.dataset.parte);
$("mostraPannello").onclick = () => {
  if ($("pannelloLettore").hidden) return apriParte(document.querySelector("#pannelloLettore [aria-selected=true]")?.dataset.parte || (doc.indice.length ? "indice" : "miniature"));
  $("pannelloLettore").hidden = true; $("mostraPannello").setAttribute("aria-expanded", "false");
};

// ------------------------------------------------------------ cercare
let trovati = [], questo = -1, giroRicerca = 0, cercato = "";
function azzeraRicerca() { giroRicerca++; trovati = []; questo = -1; cercato = ""; $("quanti").textContent = ""; $("trovaPrima").disabled = $("trovaDopo").disabled = true; parte("trovati").textContent = "Scrivi una parola nella casella «Cerca nel PDF»."; elementi.forEach((_, n) => accendi(n)); }
function accendi(n) {
  const l = elementi[n]?.querySelector(".luci"); if (!l) return;
  l.replaceChildren();
  trovati.forEach((t, k) => { if (t[0] === n) for (const [x0, y0, x1, y1] of t[1]) { const i = document.createElement("i"); i.style.cssText = `left:${x0}px;top:${y0}px;width:${x1 - x0}px;height:${y1 - y0}px`; i.className = k === questo ? "questo" : ""; l.append(i); } });
}
function conta(finito) {
  $("quanti").textContent = trovati.length ? `${questo + 1} di ${trovati.length}${finito ? "" : "…"}` : finito ? "Nessuno" : "Cerco…";
  $("trovaPrima").disabled = $("trovaDopo").disabled = !trovati.length;
}
function mostraTrovato(k) {
  const prima = trovati[questo]?.[0]; questo = (k + trovati.length) % trovati.length;
  const [n, riquadri] = trovati[questo]; if (prima !== undefined) accendi(prima); accendi(n); conta(!cercando);
  porta(n, riquadri[0]);
  parte("trovati").querySelector(".qui")?.classList.remove("qui"); const v = parte("trovati").children[questo]; v?.classList.add("qui"); if (v && !parte("trovati").hidden) v.scrollIntoView({ block: "nearest" });
}
function porta(n, [x0, y0, x1, y1] = [0, 0, 0, 0]) {                                      // scorre quanto basta per vedere quel punto
  const f = elementi[n], [w, h] = doc.pagine[n], x = (x0 + x1) / 2, y = (y0 + y1) / 2;
  const [vx, vy] = { 0: [x, y], 90: [h - y, x], 180: [w - x, h - y], 270: [y, w - x] }[giro].map(v => v * scala);
  const Y = f.offsetTop + vy, X = f.offsetLeft + vx;
  if (Y < scorri.scrollTop + 40 || Y > scorri.scrollTop + scorri.clientHeight - 60) scorri.scrollTop = Y - scorri.clientHeight * .35;
  if (X < scorri.scrollLeft + 20 || X > scorri.scrollLeft + scorri.clientWidth - 20) scorri.scrollLeft = X - scorri.clientWidth / 2;
}
function rinfresca(pagine) {                                                              // cambiate dal programma: si ridisegnano, senza sparire intanto
  if (!pagine.length) return;
  doc.versione = (doc.versione || 0) + 1;
  for (const n of pagine) if (elementi[n]) elementi[n]._z = elementi[n]._attesa = 0;
  servi();
}
let cercando = false;
async function cerca() {
  const testo = $("cerca").value.trim(); if (testo === cercato) return;
  azzeraRicerca(); if (!testo) return;
  const mio = giroRicerca; cercato = testo; cercando = true; conta(false); parte("trovati").textContent = "";
  const da = attuale; let segue = 0;
  try {
    while (segue !== null) {
      const r = await chiedi("/leggi/cerca", { testo, da: segue });
      if (mio !== giroRicerca) return;
      const primo = trovati.length; trovati.push(...r.trovati); segue = trovati.length >= 5000 ? null : r.segue;
      parte("trovati").append(...r.trovati.map((t, i) => voce(t[0], t[2] || "Pagina " + (t[0] + 1), "Pagina " + (t[0] + 1), () => mostraTrovato(primo + i))));
      for (const n of new Set(r.trovati.map(t => t[0]))) accendi(n);
      cercando = segue !== null;
      if (questo < 0) { const k = trovati.findIndex(t => t[0] >= da); if (k >= 0 || !cercando && trovati.length) mostraTrovato(Math.max(0, k)); }
      conta(!cercando);
    }
    if (!trovati.length) parte("trovati").textContent = "Non trovato." + ([...parole.values()].some(t => t.daLeggere) ? " Ci sono pagine fotografate: usa prima Vista → Leggi le scansioni." : "");
  } catch (e) { if (mio === giroRicerca) { cercando = false; cercato = ""; $("quanti").textContent = ""; avvisa(spiega(e)); } }
}
const cercaPoi = ritarda(cerca, 350);
$("cerca").oninput = cercaPoi;
$("cerca").onkeydown = async e => {
  if (e.key === "Escape") { e.target.value = ""; azzeraRicerca(); scorri.focus({ preventScroll: true }); }
  if (e.key !== "Enter") return;
  e.preventDefault();
  if (e.target.value.trim() !== cercato) { cercaPoi.ferma(); return cerca(); }
  if (trovati.length) mostraTrovato(questo + (e.shiftKey ? -1 : 1));
};
$("trovaPrima").onclick = () => mostraTrovato(questo - 1); $("trovaDopo").onclick = () => mostraTrovato(questo + 1);

// ------------------------------------------------------------ copiare
addEventListener("copy", e => {                                                            // righe e spazi come nel PDF, qualunque sia il browser
  const s = getSelection();
  if (!doc || s.isCollapsed || !fogli.contains(s.anchorNode) || !fogli.contains(s.focusNode)) return;
  e.clipboardData.setData("text/plain", s.getRangeAt(0).cloneContents().textContent.replace(/ +\n/g, "\n").trim());
  e.preventDefault();
});
function tuttaLaPagina() { const p = elementi[attuale].querySelector(".parole"); if (p?.firstChild) getSelection().selectAllChildren(p); }

// ------------------------------------------------------------ stampare, scansioni, lettura comoda, informazioni
let foglioStampa = null;
$("stampa").onclick = async () => {
  try {
    await window.compilaPDF?.subito();
    if (!(await fetch("/leggi/pdf?id=" + doc.id, { method: "GET", headers: { Range: "bytes=0-0" } }).then(r => (r.body?.cancel(), r))).headers.get("Content-Type").includes("pdf")) { await rimanda(); await window.compilaPDF?.subito(); }
    foglioStampa?.remove();
    const f = foglioStampa = document.createElement("iframe");                              // lo stampa il browser, con la sua anteprima
    f.style.cssText = "position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;opacity:0"; f.title = "Stampa";
    f.onload = () => setTimeout(() => { try { f.contentWindow.focus(); f.contentWindow.print(); } catch { open("/leggi/pdf?id=" + doc.id, "_blank"); } }, 250);
    f.src = "/leggi/pdf?id=" + doc.id; document.body.append(f);
  } catch (e) { avvisa(spiega(e)); }
};
let leggendoFoto = false;
async function leggiScansioni() {
  if (leggendoFoto) return;
  leggendoFoto = true; let fermo = false; const mio = apertura, letto = {};
  const ferma = () => { fermo = true; avvisa("Mi fermo appena finita questa pagina…"); };
  try {
    avvisa("Cerco le pagine fotografate…");
    let segue = 0; const da = [];
    while (segue !== null) { const r = await chiedi("/leggi/scansioni", { da: segue }); da.push(...r.pagine); segue = r.segue; }
    if (!da.length) return avvisa("Non ci sono pagine fotografate: il testo si può già cercare e copiare.");
    for (const [i, n] of da.entries()) {
      if (fermo) break;
      avvisa(`Leggo pagina ${n + 1} (${i + 1} di ${da.length}). Può servire qualche secondo a pagina.`, "Fermati", ferma);
      letto[n] = (await chiedi("/leggi/riconosci", { pagina: n })).righe;
    }
    if (!Object.keys(letto).length) return avvisa("");
    avvisa("Metto il testo nel PDF…");
    const r = await chiedi("/leggi/ricercabile", { letto }), info = JSON.parse(decodeURIComponent(r.headers.get("X-Info"))), b = await r.blob();
    if (mio !== apertura) return;
    doc.file = new File([b], doc.nome, { type: "application/pdf" }); doc.versione = (doc.versione || 0) + 1;
    window.passaggioPDF?.risultato(doc.file, doc.nome);
    for (const n in letto) { parole.delete(Number(n)); const f = elementi[n]; if (f.firstChild) { f.replaceChildren(); f._z = f._attesa = 0; } }
    servi();
    cercato = ""; if ($("cerca").value) cerca();
    avvisa(info.parole ? `Fatto: ora puoi cercare e copiare il testo delle scansioni (${Object.keys(letto).length} pagin${Object.keys(letto).length === 1 ? "a" : "e"}). Il riconoscimento può sbagliare qualche parola.` : "Nelle foto non ho trovato testo.", info.parole && "Salva una copia", () => scarica(b, doc.nome.replace(/\.pdf$/i, "") + "_ricercabile.pdf"));
  } catch (e) { if (mio === apertura) avvisa(spiega(e)); } finally { leggendoFoto = false; }
}
$("riconosci").onclick = leggiScansioni;

const com = $("dlgComoda"), gusti = { lettere: 20, carta: "bianca", ...JSON.parse(localStorage.getItem("lettura") || "{}") };      // gli stessi di Modifica
function gustiComoda() {
  gusti.lettere = Math.max(14, Math.min(40, gusti.lettere)); localStorage.setItem("lettura", JSON.stringify(gusti));
  com.style.setProperty("--lettere", gusti.lettere + "px"); com.dataset.carta = com.querySelector("select").value = gusti.carta;
}
for (const b of com.querySelectorAll("[data-dim]")) b.onclick = () => { gusti.lettere += Number(b.dataset.dim); gustiComoda(); };
com.querySelector("select").onchange = e => { gusti.carta = e.target.value; gustiComoda(); };
com.onclose = () => com.querySelector("article").replaceChildren();
$("comoda").onclick = async () => {
  avvisa("Preparo la lettura comoda…");
  try {
    const r = await chiedi("/leggi/comoda", {}); avvisa("");
    com.querySelector("article").innerHTML = r.html; com.querySelector("b").textContent = doc.nome; gustiComoda(); com.showModal(); com.querySelector("article").focus();
  } catch (e) { if (e.message !== "vecchio") avvisa(spiega(e)); }
};
for (const b of document.querySelectorAll("dialog [data-esci]")) b.onclick = () => b.closest("dialog").close();
// ------------------------------------------------------------ firme digitali
const SEGNI = { bene: "M12 3a9 9 0 1 0 .01 0M8 12l3 3 5-6", attento: "M12 9v4M12 16.5v.01M12 3 2 20h20z", male: "M12 3a9 9 0 1 0 .01 0M9 9l6 6M15 9l-6 6" };
const dellePagine = f => f.diverse.length === 1 ? "alla pagina " + f.diverse[0] : "alle pagine " + f.diverse.slice(0, 12).join(", ") + (f.diverse.length > 12 ? "…" : "");
const ESITI = {                                                                           // [tono, titolo, spiegazione]
  integra: () => ["bene", "Il documento non è cambiato dopo la firma", ""],
  aggiunte: f => f.tutte ? ["bene", "Le pagine sono uguali a quelle firmate", "Dopo la firma è stato aggiunto qualcosa al file, per esempio un’altra firma, ma le pagine si vedono come prima."]
    : ["attento", "Dopo la firma è stato aggiunto qualcosa", "La parte firmata è intatta, ma non sono riuscito a confrontare tutte le pagine: potrebbero esserci differenze."],
  cambiato: f => ["male", "Il documento è cambiato dopo la firma", `Quello che vedi ${dellePagine(f)} è diverso da ciò che è stato firmato. A volte è solo un numero di protocollo aggiunto dopo: controlla che cosa c’è di nuovo.`],
  rotta: () => ["male", "Firma non valida", "Il contenuto firmato è stato alterato, oppure la firma è rovinata."],
  ignota: () => ["attento", "Firma non controllata", "È di un tipo che Plico non sa verificare."],
  senza: () => ["attento", "Firma non controllata", "Manca la libreria che legge i certificati: chiudi Plico e riaprilo con internet acceso, si installa da sola."],
};
const IDENTITA = {                                                                        // risposta di «Verifica identità»: [tono, titolo]
  confermata: ["bene", f => f.tipo === "marca" ? "Ora certificata da un gestore riconosciuto" : "Identità confermata"],
  dubbia: ["attento", () => "Gestore riconosciuto, ma con riserva"],
  revocata: ["male", () => "Certificato revocato"],
  sconosciuta: ["attento", () => "Identità non confermata"],
  senza_internet: ["attento", () => "Identità non verificata"],
};
const PESO = { bene: 0, attento: 1, male: 2 };
const peggiore = toni => toni.sort((a, b) => PESO[b] - PESO[a])[0];
const tonoDi = f => peggiore([esito(f)[0], ...(f.identita ? [IDENTITA[f.identita.esito][0]] : [])]);
function esito(f) {                                                                       // il documento puo' essere a posto e il certificato no
  const [tono, titolo, spiega] = ESITI[f.stato](f);
  const dubbio = f.stato === "rotta" ? "" : f.da_solo ? "Il certificato è fatto in proprio: quel nome può averlo scritto chiunque." : f.fuori ? "Al momento della firma il certificato era scaduto, o non ancora valido." : "";
  return [dubbio && tono === "bene" ? "attento" : tono, titolo, [spiega, dubbio].filter(Boolean).join(" ")];
}
async function leggiFirme() {
  $("firme").hidden = !doc.firmato; delete $("firme").dataset.tono;
  if (!doc.firmato) return;
  const mio = apertura;
  try {
    const lette = await chiedi("/leggi/firme", {});
    if (mio !== apertura || !lette.length) return;
    doc.firme = lette;
  } catch { return; }                                                                     // il clic su «Firme» riprova e dice che cosa non va
  const tono = peggiore(doc.firme.map(tonoDi));
  $("firme").dataset.tono = tono;
  if (!$("notizia").hidden && tono === "bene") return;
  const f = doc.firme.find(f => esito(f)[0] === tono), chi = [...new Set(doc.firme.filter(f => f.tipo === "firma").map(f => f.nome).filter(Boolean))];
  avvisa((chi.length ? `Firma a nome di ${chi.slice(0, 3).join(", ")}${chi.length > 3 ? ` e altri ${chi.length - 3}` : ""} (identità non verificata). ` : "") + ESITI[f.stato](f)[1] + ".", "Dettagli", () => mostraFirme(doc));
  $("notizia").dataset.tono = tono;
}
async function apriSenzaPDF(file, busta, mio) {                                           // dentro il .p7m c'e' un Word, un XML…: si vedono le firme e si salva
  const manda = async (url, dati) => { const j = await (await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "X-Anonimizzatore": "1" }, body: JSON.stringify(dati) })).json(); if (j.errore) throw new Error(j.errore); return j; };
  const { id } = await manda("/leggi/solo_firme", { busta: busta.id }), firme = await manda("/leggi/firme", { id });
  if (mio !== apertura) return;
  dillo(""); avvisa("");
  mostraFirme({ id, firme, busta, contenuto: file, chiedi: url => manda(url, { id }) });
}
let nelDialogo = null;                                                                    // il documento di cui si vedono le firme
function mostraFirme(d) {
  nelDialogo = d;
  $("contenutoBusta").hidden = !d.busta; $("contenutoBusta").querySelector("p").textContent = !d.busta ? "" : d.busta.pdf ? `«${d.busta.nome}» è una busta firmata con dentro il PDF.` : `Dentro «${d.busta.nome}» non c’è un PDF: qui non si può leggere, ma lo puoi salvare e aprire con il suo programma.`;
  const righe = f => [["Busta", f.busta && f.busta + (f.busta.startsWith("1 ") ? " (la più interna)" : "")], ["Firmato il", f.tipo === "firma" && f.quando && f.quando + (f.marca ? "" : " (ora del PC di chi ha firmato)")], ["Ora certificata da", f.marca], ["Data del documento", f.tipo === "marca" && f.quando],
    ["Marca temporale", f.marca_rotta && "presente, ma non valida"], ["Per conto di", f.ente], ["Codice", f.codice], ["Motivo", f.motivo], ["Luogo", f.luogo], ["Riquadro della firma", f.pagina && "pagina " + f.pagina],
    ["Certificato rilasciato da", f.da_solo ? "chi ha firmato" : f.emesso], ["Certificato valido", f.dal && `dal ${f.dal} al ${f.al}`],
    ["Tipo", f.stato !== "rotta" && f.qualificato && (f.identita?.gestore ? "certificato qualificato" : "si presenta come firma qualificata (non verificato)")], ["Metodo", f.metodo && `${f.chiave}, ${f.metodo}`]];
  $("dlgFirme").querySelector(".elencoFirme").innerHTML = d.firme.map(f => {
    const [tono, titolo, spiega] = esito(f), v = f.identita, riga = (tono, titolo) => `<p class="esito" data-tono="${tono}"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${SEGNI[tono]}"/></svg><b>${titolo}</b></p>`;
    return `<section data-tono="${tonoDi(f)}"><h3>${f.tipo === "marca" ? "Marca temporale" : esc(f.nome || "Senza nome")}</h3>
      ${riga(tono, titolo)}${spiega ? `<p>${esc(spiega)}</p>` : ""}
      ${v ? riga(IDENTITA[v.esito][0], IDENTITA[v.esito][1](f)) + `<p>${esc([v.gestore && `Gestore: ${v.gestore.replace(/\.$/, "")}.`, ...v.perche].filter(Boolean).join(" "))}</p>` : ""}
      <dl>${righe(f).filter(v => v[1]).map(([a, b]) => `<dt>${a}</dt><dd>${esc(b)}</dd>`).join("")}</dl></section>`;
  }).join("");
  $("verificaIdentita").hidden = !d.firme.some(f => f.verificabile && (!f.identita || f.identita.esito === "senza_internet"));
  if ($("dlgFirme").open) return;
  $("dlgFirme").showModal(); $("dlgFirme").scrollTop = 0;
}
$("verificaIdentita").onclick = async () => {                                             // usa internet, e solo da qui (oltre all’assistente)
  const b = $("verificaIdentita"), scritta = b.textContent, mio = apertura, stato = $("statoIdentita"), d = nelDialogo;
  b.disabled = true; b.textContent = "Verifico…"; stato.textContent = "Chiedo agli elenchi ufficiali e al gestore: la prima volta può volerci mezzo minuto.";
  try {
    const risposte = await (d.chiedi || chiedi)("/leggi/identita", {});
    if (mio !== apertura) return;
    d.firme.forEach((f, i) => { if (risposte[i]) f.identita = risposte[i]; });
    if (d === doc) $("firme").dataset.tono = peggiore(doc.firme.map(tonoDi));
    mostraFirme(d); stato.textContent = "Verifica finita."; $("titoloFirme").focus();
    $("dlgFirme").scrollTop = 0;
  } catch (e) { stato.textContent = e.message === "vecchio" ? "" : spiega(e); }
  finally { b.disabled = false; b.textContent = scritta; if (mio !== apertura) stato.textContent = ""; }
};
$("firme").onclick = async () => {
  if (!doc.firme) try { avvisa("Controllo le firme…"); doc.firme = await chiedi("/leggi/firme", {}); avvisa(""); } catch (e) { if (e.message !== "vecchio") avvisa(spiega(e)); return; }
  mostraFirme(doc);
};
$("senzaFirma").onclick = () => scarica(doc.contenuto);
$("salvaContenuto").onclick = () => scarica(nelDialogo.contenuto);
$("dlgFirme").addEventListener("close", () => $("statoIdentita").textContent = "");
$("informazioni").onclick = () => {
  const [w, h] = doc.pagine[attuale], mm = v => Math.round(v / 72 * 25.4), p = doc.proprieta, g = p.creato.match(/^D:(\d{4})(\d\d)(\d\d)/);
  const peso = doc.peso > 1e6 ? (doc.peso / 1e6).toLocaleString("it-IT", { maximumFractionDigits: 1 }) + " MB" : Math.ceil(doc.peso / 1e3) + " kB";
  $("dlgInfo").querySelector("dl").innerHTML = [["File", doc.busta?.nome || doc.nome], ["Titolo", p.titolo], ["Autore", p.autore], ["Argomento", p.argomento], ["Creato il", g && `${g[3]}/${g[2]}/${g[1]}`], ["Creato con", p.programma], ["Pagine", doc.pagine.length], ["Questa pagina", `${mm(w)} × ${mm(h)} mm`], ["Peso", peso], ["Firma digitale", doc.firmato && "Presente: i dettagli sono nel pulsante «Firme»"]]
    .filter(v => v[1]).map(([a, b]) => `<dt>${a}</dt><dd>${esc(b)}</dd>`).join("");
  $("dlgInfo").showModal();
};
$("vaiModifica").onclick = async () => {
  if (window.compilaPDF?.compilato()) try {                                               // di la' si continua col modulo compilato
    await compilaPDF.subito();
    const b = await (await chiedi("/leggi/compilato", {})).blob(); await window.passaggioPDF?.risultato(new File([b], doc.nome, { type: "application/pdf" }), doc.nome); compilaPDF.passato();
  } catch (e) { return avvisa(spiega(e)); }
  document.querySelector('header nav a[href="/modifica"]').click();       // stessa copia temporanea di sempre (passaggio.js)
};

// ------------------------------------------------------------ tasto destro (il menu e' in tasto_destro.js)
$("scorri").addEventListener("contextmenu", e => {
  if (!doc || e.target.closest(".collegamenti a[target]")) return;                         // sui link di internet serve il menu del browser
  const s = getSelection(), scelto = !s.isCollapsed && fogli.contains(s.anchorNode) ? s.toString().replace(/\s+/g, " ").trim() : "";
  const n = Math.max(0, elementi.findIndex(f => { const r = f.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; }));
  const segnata = doc.segnalibri.includes(n), premi = id => () => $(id).click(), breve = scelto.length > 24 ? scelto.slice(0, 24).trim() + "…" : scelto;
  const voce = (id, v) => [v === $(id).value ? "spunta" : "vuota", [...$(id).options].find(o => o.value === v).textContent, () => { $(id).value = v; $(id).onchange({ target: $(id) }); }];
  apriMenu(e, [
    { righe: [["copia", "Copia", () => document.execCommand("copy"), "Ctrl+C", !scelto], ["tutte", "Scegli tutto", () => { attuale = n; tuttaLaPagina(); }, "Ctrl+A", !elementi[n].querySelector(".parole")?.firstChild],
      ["segnalibro", segnata ? "Togli segno" : "Segnalibro", () => segna(n)], ["stampa", "Stampa", premi("stampa"), "Ctrl+P"]] }, null,
    scelto && ["cerca", `Cerca «${breve}»`, () => { $("cerca").value = scelto.slice(0, 100); cerca(); }],
    !scelto && ["cerca", "Cerca nel PDF…", () => { $("cerca").focus(); $("cerca").select(); }, "Ctrl+F"],
    !$("apriCompila").hidden && ["righe", "Compila il modulo", () => compilaPDF.apri()],
    ["assistente", "Chiedi all’assistente", () => { if ($("assistente").hidden) $("apriAssistente").click(); }], null,
    ["zoom", "Ingrandimento", [["piu", "Ingrandisci", () => taglia(1), "Ctrl++"], ["meno", "Rimpicciolisci", () => taglia(-1), "Ctrl+−"], null, ["spazi", "Larghezza", () => ingrandisci("largo"), "Ctrl+0"], ["pagina", "Pagina intera", () => ingrandisci("intera")]]],
    ["occhio", "Vista", [...["una", "due", "libro"].map(v => voce("disposizione", v)), null, ...["bianca", "seppia", "scura"].map(v => voce("carta", v).with(1, "Carta " + v))]],
    ["gira", "Ruota le pagine", premi("gira")], ["righe", "Lettura comoda", premi("comoda")], ["scansione", "Leggi le scansioni", premi("riconosci")], null,
    ["matita", "Modifica questo PDF", premi("vaiModifica")], ["spunta", "Controlla il PDF", () => controllaPDF.apri()], ["info", "Informazioni sul PDF", premi("informazioni")]]);
});

// ------------------------------------------------------------ tastiera
addEventListener("keydown", e => {
  if (!doc || document.querySelector("dialog[open]")) return;
  const ctrl = e.ctrlKey || e.metaKey, k = e.key.toLowerCase(), scrive = e.target.matches("input,select,textarea");
  const fai = f => { e.preventDefault(); f(); };
  if (e.key === "Escape" && tendina.open) return fai(() => tendina.open = false);
  if (ctrl && k === "f") return fai(() => { $("cerca").focus(); $("cerca").select(); });
  if (ctrl && k === "p") return fai(() => $("stampa").click());
  if (ctrl && k === "g") return fai(() => $("pagina").focus());
  if (ctrl && (k === "+" || k === "=")) return fai(() => taglia(1));
  if (ctrl && k === "-") return fai(() => taglia(-1));
  if (ctrl && k === "0") return fai(() => ingrandisci("largo"));
  if (e.key === "F3") return fai(() => trovati.length && mostraTrovato(questo + (e.shiftKey ? -1 : 1)));
  if (scrive || ctrl && k !== "a" || e.altKey) return;
  if (ctrl) return fai(tuttaLaPagina);
  if (e.key === "ArrowRight" && scorri.scrollWidth <= scorri.clientWidth) return fai(() => passo(1));
  if (e.key === "ArrowLeft" && scorri.scrollWidth <= scorri.clientWidth) return fai(() => passo(-1));
  if (e.key === "Home") return fai(() => vai(0));
  if (e.key === "End") return fai(() => scorri.scrollTop = scorri.scrollHeight);
  if (["PageDown", "PageUp", " "].includes(e.key) && !e.target.closest("button,a,summary")) fai(() => scorri.scrollBy(0, (e.key === "PageUp" || e.shiftKey ? -1 : 1) * scorri.clientHeight * .9));
});

mostraRecenti();
window.leggiPDF = { apri, chiedi, salta, porta, rinfresca, avvisa, scarica, spiega, stato: () => ({ attuale, scala, giro, zoom, trovati: trovati.length, questo, doc, cercando }) };
})();
