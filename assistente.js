// L'assistente di Leggi (lato server: assistente.py): riassunti e domande sul PDF aperto, con il servizio e la chiave di chi usa il programma.
// Le risposte vengono da fuori: diventano solo testo, elenchi e rimandi alle pagine, mai link o immagini.
(() => {
"use strict";
const $ = id => document.getElementById(id), pannello = $("assistente"), modulo = $("impostaAssistente"), dialogo = $("dialogoAssistente");
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const NOMI = { riassunto: "Riassumi", scadenze: "Date e importi", semplice: "Spiega in parole semplici" }, ALTRO = "\u0000";
let imposta = null, storia = [], giro = 0;                                                 // giro: una risposta annullata o di un altro PDF si butta

async function manda(cosa, dati = {}) {
  let r;
  try { r = await (await fetch("/assistente/" + cosa, { method: "POST", headers: { "Content-Type": "application/json", "X-Anonimizzatore": "1" }, body: JSON.stringify(dati) })).json(); }
  catch { throw new Error("Il programma non risponde: riaprilo con l’icona «Plico - Editor PDF» e riprova."); }
  if (r.errore) throw new Error(r.errore);
  return r;
}
const servizio = (id = imposta.scelto) => imposta.servizi.find(s => s.id === id);

// ------------------------------------------------------------ impostazioni
function dillo(testo, tono = "") { $("esitoAssistente").textContent = testo; $("esitoAssistente").dataset.tono = tono; }
function riempiModelli(s, elenco) {
  const voce = m => `<option value="${esc(m.id)}">${esc(m.id)}${m.id === s.consigliato ? " (consigliato)" : ""}</option>`;
  const c = elenco || [], ora = c.some(m => m.id === s.modello) ? [] : [{ id: s.modello }], gratis = c.filter(m => m.gratis), altri = c.filter(m => !m.gratis);
  $("modelloAssistente").innerHTML = ora.map(voce).join("") +
    (gratis.length ? `<optgroup label="Gratuiti">${gratis.map(voce).join("")}</optgroup><optgroup label="A pagamento">${altri.map(voce).join("")}</optgroup>` : altri.map(voce).join("")) +
    `<option value="${ALTRO}">Scrivi il nome di un altro…</option>`;
  $("modelloAssistente").value = s.modello;
}
function mostraServizio(id) {
  const s = servizio(id);
  ricerca++;
  $("servizioAssistente").value = id;
  $("chiaveAssistente").value = ""; $("chiaveAssistente").placeholder = s.chiave ? "Già salvata su questo PC" : id === "altro" ? "Se il servizio la chiede" : "Incollala qui";
  $("doveChiave").hidden = !s.chiavi; $("doveChiave").href = s.chiavi || "#";
  $("campoIndirizzo").hidden = id !== "altro"; $("indirizzoAssistente").value = s.indirizzo;
  $("campoRiservati").hidden = id !== "openrouter"; $("riservatiAssistente").checked = s.riservati;
  $("dimenticaAssistente").hidden = !s.chiave && imposta.scelto !== id;
  riempiModelli(s); dillo("");
  if (s.chiave || id === "altro" && imposta.scelto === id) cercaModelli(id);
}
let ricerca = 0;
async function cercaModelli(id) {
  const mia = ++ricerca;                                                                   // se intanto si cambia o si cancella, la risposta non serve piu'
  dillo("Chiedo l’elenco dei modelli…");
  try {
    const elenco = await manda("modelli", { servizio: id });
    if (mia !== ricerca) return false;
    riempiModelli(servizio(id), elenco);
    dillo(elenco.length ? `Collegato: ${elenco.length === 1 ? "un modello" : elenco.length + " modelli"} tra cui scegliere.` : "Collegato, ma il servizio non dice quali modelli ha: scrivi tu il nome.", "bene");
    return true;
  } catch (e) { if (mia === ricerca) dillo(e.message, "male"); return false; }
}
const scelte = () => ({ servizio: $("servizioAssistente").value, chiave: $("chiaveAssistente").value, indirizzo: $("indirizzoAssistente").value,
  modello: $("modelloAssistente").value, riservati: $("riservatiAssistente").checked });
$("servizioAssistente").onchange = e => mostraServizio(e.target.value);
$("modelloAssistente").onchange = async e => {
  const id = $("servizioAssistente").value, s = servizio(id);
  if (e.target.value === ALTRO) {
    const nome = (prompt("Nome del modello, come lo scrive il servizio:", s.modello) || "").trim();
    s.modello = nome || s.modello;
    if (nome && ![...e.target.options].some(o => o.value === nome)) e.target.prepend(new Option(nome, nome));
    e.target.value = s.modello;
  }
  s.modello = e.target.value;
  if (!s.chiave && imposta.scelto !== id) return;                                          // si salva insieme alla chiave
  try { imposta = await manda("salva", { ...scelte(), chiave: "", indirizzo: s.indirizzo }); dillo("Modello scelto.", "bene"); piede(); } catch (err) { dillo(err.message, "male"); }
};
modulo.onsubmit = async e => {
  e.preventDefault();
  const b = $("salvaAssistente"), id = $("servizioAssistente").value;
  b.disabled = true;
  try {
    imposta = await manda("salva", scelte());
    $("chiaveAssistente").value = ""; $("chiaveAssistente").placeholder = servizio(id).chiave ? "Già salvata su questo PC" : "Se il servizio la chiede";
    $("dimenticaAssistente").hidden = false;
    if (await cercaModelli(id)) $("iniziaAssistente").hidden = false;
    piede();
  } catch (err) { dillo(err.message, "male"); }
  b.disabled = false;
};
$("dimenticaAssistente").onclick = async () => {
  const id = $("servizioAssistente").value;
  if (!confirm(`Cancello da questo PC la chiave di ${servizio(id).nome}? Sul sito del servizio resta valida finché non la elimini lì.`)) return;
  try { imposta = await manda("dimentica", { servizio: id }); mostraServizio(id); piede(); $("iniziaAssistente").hidden = !imposta.scelto; dillo("Chiave cancellata.", "bene"); } catch (e) { dillo(e.message, "male"); }
};
function vista(quale) {
  modulo.hidden = quale !== "imposta"; $("parlaAssistente").hidden = quale === "imposta";
  $("ruotaAssistente").setAttribute("aria-expanded", String(quale === "imposta"));
  if (quale === "imposta") { mostraServizio(imposta.scelto || "gemini"); $("iniziaAssistente").hidden = !imposta.scelto; }
  else { piede(); $("domandaAssistente").focus(); }
}
$("ruotaAssistente").onclick = () => imposta && vista(modulo.hidden || !imposta.scelto ? "imposta" : "parla");
$("iniziaAssistente").onclick = () => vista("parla");

// ------------------------------------------------------------ la conversazione
function piede() {
  const s = imposta.scelto && servizio();
  if (s) $("doveVa").textContent = `Il testo delle pagine scelte va a ${s.nome} (${s.modello}). Email, telefoni e codici riconosciuti restano qui; nomi e indirizzi no.`;
}
const rimandi = t => t.replace(/\[pagg?\.?\s*([\d\s,;e–-]+)\]/gi, (_, n) => `<span class="pagg">pag. ${n.trim().replace(/\d+/g, x => `<button type="button" data-pagina="${x}">${x}</button>`)}</span>`);
function impagina(testo) {
  let html = "", lista = "";
  const chiudi = () => { if (lista) html += `</${lista}>`; lista = ""; };
  for (const riga of esc(testo).split("\n")) {
    const r = rimandi(riga.trim()).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/(^|\s)\*(\S[^*]*)\*(?=[\s.,;:]|$)/g, "$1<i>$2</i>"), v = r.match(/^(?:([-*•])|(\d+)[.)])\s+(.*)$/), t = r.match(/^#{1,6}\s+(.*)$/);
    if (v) {
      const tipo = v[1] ? "ul" : "ol";
      if (lista !== tipo) { chiudi(); html += tipo === "ol" ? `<ol start="${v[2]}">` : "<ul>"; lista = tipo; }
      html += `<li>${v[3]}</li>`;
    } else if (r) { chiudi(); html += t ? `<h4>${t[1]}</h4>` : `<p>${r}</p>`; }
  }
  chiudi();
  return html;
}
function aggiungi(classe, html) {
  const d = document.createElement("div");
  d.className = classe; d.innerHTML = html;
  dialogo.append(d); $("vuotoAssistente").hidden = true; $("ricomincia").hidden = false;
  dialogo.scrollTop = dialogo.scrollHeight;
  return d;
}
function ricomincia() {
  giro++; storia = []; dialogo.replaceChildren(); $("vuotoAssistente").hidden = false; $("ricomincia").hidden = true; occupato(false);
}
function occupato(si) {
  $("inviaAssistente").hidden = si; $("fermaAssistente").hidden = !si; pannello.classList.toggle("pensa", si);
  for (const b of pannello.querySelectorAll("[data-compito]")) b.disabled = si;
}
async function chiedi(compito, domanda) {
  const mio = ++giro, doc = leggiPDF.stato().doc;
  occupato(true);
  aggiungi("mia", esc(compito ? NOMI[compito] : domanda));
  const attesa = aggiungi("sua attesa", '<span class="righe" aria-hidden="true"><i></i><i></i><i></i></span><span>Leggo il documento…</span>');
  try {
    const r = await leggiPDF.chiedi("/leggi/assistente", { compito, domanda, storia, da: $("daPagina").value, a: $("aPagina").value });
    if (mio !== giro) return;
    storia.push({ role: "user", content: r.domanda }, { role: "assistant", content: r.testo });
    const note = [r.troncata && "La risposta si è interrotta: chiedi «continua».", r.vuote.length && `Senza testo, quindi non lette: pag. ${r.vuote.slice(0, 12).join(", ")}${r.vuote.length > 12 ? "…" : ""}.`].filter(Boolean);
    attesa.className = "sua";
    attesa.innerHTML = impagina(r.testo) + note.map(n => `<p class="nota">${esc(n)}</p>`).join("") + `<div class="sotto"><small>${esc(r.modello)}</small><button type="button" data-copia>Copia</button></div>`;
    attesa.querySelector("[data-copia]").onclick = async e => {
      const b = e.target;
      try { await navigator.clipboard.writeText(r.testo.replace(/\*\*/g, "")); b.textContent = "Copiato"; } catch { b.textContent = "Non riesco a copiare"; }
      setTimeout(() => b.textContent = "Copia", 1600);
    };
    dialogo.scrollTop = attesa.offsetTop - dialogo.offsetTop - 60;                          // si legge dall'inizio della risposta
  } catch (e) {
    if (mio !== giro || doc !== leggiPDF.stato().doc) return;
    attesa.className = "sua male"; attesa.textContent = e instanceof TypeError ? "Il programma non risponde: riaprilo e riprova." : e.message;
    if (domanda && !$("domandaAssistente").value) $("domandaAssistente").value = domanda;
  }
  occupato(false);
}
dialogo.addEventListener("click", e => { const n = e.target.dataset.pagina; if (n && n <= leggiPDF.stato().doc.pagine.length && n > 0) leggiPDF.salta(n - 1); });
for (const b of pannello.querySelectorAll("[data-compito]")) b.onclick = () => chiedi(b.dataset.compito);
$("moduloDomanda").onsubmit = e => {
  e.preventDefault();
  const c = $("domandaAssistente"), t = c.value.trim();
  if (!t || pannello.classList.contains("pensa")) return c.focus();
  c.value = ""; chiedi(null, t);
};
$("domandaAssistente").onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("moduloDomanda").requestSubmit(); } };
$("fermaAssistente").onclick = () => { giro++; const a = dialogo.querySelector(".attesa"); if (a) { a.className = "sua"; a.textContent = "Annullata."; } occupato(false); };
$("ricomincia").onclick = ricomincia;

// ------------------------------------------------------------ aprire e chiudere
function nuovoDocumento() {
  const n = leggiPDF.stato().doc.pagine.length;
  ricomincia();
  for (const c of [$("daPagina"), $("aPagina")]) { c.max = n; c.value = c.id === "daPagina" ? 1 : n; }
}
function mostra(si) {
  pannello.hidden = !si; $("apriAssistente").setAttribute("aria-expanded", String(si));
  dispatchEvent(new Event("resize"));                                                      // le pagine si riadattano alla larghezza rimasta
}
$("apriAssistente").onclick = async () => {
  if (!pannello.hidden) return mostra(false);
  mostra(true);
  try { imposta = imposta || await manda("impostazioni"); vista(imposta.scelto ? "parla" : "imposta"); }
  catch (e) { modulo.hidden = false; $("parlaAssistente").hidden = true; dillo(e.message, "male"); }
};
$("chiudiAssistente").onclick = () => { mostra(false); $("apriAssistente").focus(); };
pannello.addEventListener("keydown", e => { if (e.key === "Escape") $("chiudiAssistente").click(); });
addEventListener("leggi-aperto", nuovoDocumento);
})();
