// L'assistente di Leggi (lato server: assistente.py): riassunti e domande sul PDF aperto. Servizio e chiave si scelgono nel menu (collega.js).
// Le risposte vengono da fuori: diventano solo testo, elenchi e rimandi alle pagine, mai link o immagini.
(() => {
"use strict";
const $ = id => document.getElementById(id), pannello = $("assistente"), daCollegare = $("collegaAssistente"), dialogo = $("dialogoAssistente");
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const NOMI = { riassunto: "Riassumi", scadenze: "Date e importi", semplice: "Spiega in parole semplici" };
let imposta = null, storia = [], giro = 0;                                                 // giro: una risposta annullata o di un altro PDF si butta

// ------------------------------------------------------------ la conversazione
function piede() {
  const s = imposta.servizi.find(x => x.id === imposta.scelto);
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
function vista() {
  daCollegare.hidden = !!imposta.scelto; $("parlaAssistente").hidden = !imposta.scelto;
  if (imposta.scelto) { piede(); $("domandaAssistente").focus(); }
}
$("ruotaAssistente").onclick = daCollegare.querySelector("button").onclick = () => collegaAI.apri();
addEventListener("assistente-cambiato", e => { imposta = e.detail; if (!pannello.hidden) vista(); });
addEventListener("assistente-apri", () => { if (leggiPDF.stato().doc && pannello.hidden) $("apriAssistente").click(); });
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
  try { imposta = await collegaAI.impostazioni(); vista(); }
  catch (e) { daCollegare.hidden = false; $("parlaAssistente").hidden = true; daCollegare.querySelector("[role=status]").textContent = e.message; }
};
$("chiudiAssistente").onclick = () => { mostra(false); $("apriAssistente").focus(); };
pannello.addEventListener("keydown", e => { if (e.key === "Escape") $("chiudiAssistente").click(); });
addEventListener("leggi-aperto", nuovoDocumento);
})();
