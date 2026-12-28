// Menu del logo → Assistente: servizio, chiave e modello (lato server: assistente.py). E' l'unico posto dove si impostano.
// Chi li usa (assistente.js) li chiede con collegaAI.impostazioni() e ascolta «assistente-cambiato».
(() => {
"use strict";
const $ = id => document.getElementById(id), ALTRO = "?altro";            // «?»: nessun modello si chiama cosi'
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const MODULO = `<h2>Assistente</h2>
    <form id="impostaAssistente" autocomplete="off">
      <p>L’Assistente di <b>Leggi</b> riassume un PDF e risponde alle tue domande. Riassunti e risposte li scrive un servizio esterno, con la <b>tua chiave</b>. Il testo del PDF parte solo quando premi un pulsante dell’assistente: tutto il resto di Plico continua a lavorare su questo PC.</p>
      <label>Servizio<select id="servizioAssistente"><option value="gemini">Google Gemini</option><option value="openrouter">OpenRouter</option><option value="altro">FreeLLM o altro compatibile</option></select></label>
      <label id="campoIndirizzo">Indirizzo<input id="indirizzoAssistente" spellcheck="false" inputmode="url"></label>
      <label>Chiave<input type="password" id="chiaveAssistente" autocomplete="new-password" spellcheck="false"></label>
      <a id="doveChiave" target="_blank" rel="noopener noreferrer">Dove si prende la chiave</a>
      <div class="ml_azioni"><button class="primario" id="salvaAssistente">Salva e collega</button><button type="button" id="dimenticaAssistente">Cancella la chiave</button></div>
      <p id="esitoAssistente" role="status"></p>
      <label>Modello<select id="modelloAssistente"></select></label>
      <label id="campoNome" hidden>Nome del modello, come lo scrive il servizio<input id="nomeModello" spellcheck="false" maxlength="200"></label>
      <label id="campoRiservati" class="ml_spunta"><input type="checkbox" id="riservatiAssistente"> Solo fornitori che dichiarano di non conservare i testi</label>
      <a class="primario" id="iniziaAssistente" href="/leggi" hidden>Vai all’assistente</a>
      <p class="ml_nota">La chiave resta su questo PC, cifrata. Ogni servizio ha le sue regole su come usa i testi che riceve: leggile prima di mandare documenti riservati. Se ci sono nomi di persone, passa prima il PDF da Anonimizza.</p>
    </form>`;
let imposta = null, ricerca = 0;

async function manda(cosa, dati = {}) {
  let r;
  try { r = await (await fetch("/assistente/" + cosa, { method: "POST", headers: { "Content-Type": "application/json", "X-Anonimizzatore": "1" }, body: JSON.stringify(dati) })).json(); }
  catch { throw new Error("Il programma non risponde: riaprilo con l’icona «Plico - Editor PDF» e riprova."); }
  if (r.errore) throw new Error(r.errore);
  return r;
}
const servizio = id => imposta.servizi.find(s => s.id === id);
function avvisa() { $("iniziaAssistente").hidden = !imposta.scelto; dispatchEvent(new CustomEvent("assistente-cambiato", { detail: imposta })); }

function dillo(testo, tono = "") { $("esitoAssistente").textContent = testo; $("esitoAssistente").dataset.tono = tono; }
function riempiModelli(s, elenco) {
  const voce = m => `<option value="${esc(m.id)}">${esc(m.id)}${m.id === s.consigliato ? " (consigliato)" : ""}</option>`;
  const c = elenco?.length ? elenco : [{ id: s.consigliato }], ora = c.some(m => m.id === s.modello) ? [] : [{ id: s.modello }], gratis = c.filter(m => m.gratis), altri = c.filter(m => !m.gratis);
  $("modelloAssistente").innerHTML = ora.map(voce).join("") +
    (gratis.length ? `<optgroup label="Gratuiti">${gratis.map(voce).join("")}</optgroup><optgroup label="A pagamento">${altri.map(voce).join("")}</optgroup>` : altri.map(voce).join("")) +
    `<option value="${ALTRO}">Scrivi il nome di un altro…</option>`;
  $("modelloAssistente").value = s.modello; $("campoNome").hidden = true;
}
async function scegliModello(nome) {
  const id = $("servizioAssistente").value, s = servizio(id);
  s.modello = nome;
  if (!s.chiave && imposta.scelto !== id) return;                                          // si salva insieme alla chiave
  try { imposta = await manda("salva", { ...scelte(), modello: nome, chiave: "", indirizzo: s.indirizzo }); dillo(`Modello scelto: ${nome}.`, "bene"); avvisa(); } catch (e) { dillo(e.message, "male"); }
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
  modello: $("campoNome").hidden ? $("modelloAssistente").value : $("nomeModello").value.trim() || servizio($("servizioAssistente").value).modello, riservati: $("riservatiAssistente").checked });
// Il menu disegna la voce: qui si attaccano i pulsanti e si riempie.
async function pronta() {
  $("servizioAssistente").onchange = e => mostraServizio(e.target.value);
  $("modelloAssistente").onchange = e => {
    const altro = e.target.value === ALTRO;
    $("campoNome").hidden = !altro;
    if (altro) { $("nomeModello").value = ""; $("nomeModello").focus(); } else scegliModello(e.target.value);
  };
  $("nomeModello").onchange = () => {
    const nome = $("nomeModello").value.trim(), m = $("modelloAssistente");
    if (!nome) return;
    if (![...m.options].some(o => o.value === nome)) m.prepend(new Option(nome, nome));
    m.value = nome; $("campoNome").hidden = true; scegliModello(nome);
  };
  $("nomeModello").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); e.target.blur(); } };
  $("impostaAssistente").onsubmit = async e => {
    e.preventDefault();
    const b = $("salvaAssistente"), id = $("servizioAssistente").value;
    b.disabled = true;
    try {
      imposta = await manda("salva", scelte());
      $("chiaveAssistente").value = ""; $("chiaveAssistente").placeholder = servizio(id).chiave ? "Già salvata su questo PC" : "Se il servizio la chiede";
      $("dimenticaAssistente").hidden = false;
      avvisa();
      await cercaModelli(id);
    } catch (err) { dillo(err.message, "male"); }
    b.disabled = false;
  };
  $("dimenticaAssistente").onclick = async () => {
    const id = $("servizioAssistente").value;
    if (!confirm(`Cancello da questo PC la chiave di ${servizio(id).nome}? Sul sito del servizio resta valida finché non la elimini lì.`)) return;
    try { imposta = await manda("dimentica", { servizio: id }); mostraServizio(id); avvisa(); dillo("Chiave cancellata.", "bene"); } catch (e) { dillo(e.message, "male"); }
  };
  $("iniziaAssistente").onclick = e => {
    if (location.pathname !== "/leggi") return;                                              // altrove il collegamento porta a Leggi
    e.preventDefault(); menuPlico.chiudi(); dispatchEvent(new Event("assistente-apri"));
  };
  try { imposta = await manda("impostazioni"); $("iniziaAssistente").hidden = !imposta.scelto; mostraServizio(imposta.scelto || "gemini"); }
  catch (e) { dillo(e.message, "male"); }
}
menuPlico.voci.assistente = Object.assign(() => MODULO, { pronta });
window.collegaAI = { impostazioni: async () => imposta ||= await manda("impostazioni"), apri: () => menuPlico.apri("assistente") };
})();
