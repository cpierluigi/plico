// Timbri: il disegno e la finestra di Modifica dove si sceglie o si scrive. Nel PDF li disegna timbri.py, con le stesse misure.
(() => {
"use strict";
const ARIA = .55, RIGA = 1.2, PIEDE = .8, FILO = .09, TONDO = .16;       // in altezze di lettera
const PRONTI = ["APPROVATO", "VISTO", "PAGATO", "ANNULLATO", "URGENTE", "RISERVATO", "COPIA", "BOZZA"], QUANTI = 24;
const COLORI = [["#c62828", "Rosso"], ["#1a4fa0", "Blu"], ["#007d74", "Verde"], ["#222222", "Nero"]];
const $ = id => document.getElementById(id), oggi = () => new Date().toLocaleDateString("it-IT", { day: "2-digit", month: "2-digit", year: "numeric" });
const pulito = t => t.split("\n").map(r => r.trim().replace(/\s+/g, " ")).filter(Boolean).slice(0, 5).join("\n");
const tela = document.createElement("canvas");

// {src, w, h, em}: il timbro come immagine trasparente; em = altezza di una lettera in punti dell'immagine
window.disegnaTimbro = (testo, colore, em = 110) => {
  const righe = testo.split("\n"), g = tela.getContext("2d"), carattere = `bold ${em}px Arial,sans-serif`;
  g.font = carattere;
  const w = Math.ceil(Math.max(...righe.map(r => g.measureText(r).width)) + ARIA * 2.4 * em), h = Math.ceil((righe.length * RIGA + ARIA) * em), filo = FILO * em;
  tela.width = w; tela.height = h;                                       // cancella anche le impostazioni
  g.font = carattere; g.fillStyle = g.strokeStyle = colore; g.lineWidth = filo; g.textAlign = "center";
  g.beginPath(); g.roundRect(filo / 2, filo / 2, w - filo, h - filo, TONDO * em); g.stroke();
  righe.forEach((r, i) => g.fillText(r, w / 2, h / 2 + (PIEDE + .14 + RIGA * i - righe.length * RIGA / 2) * em));
  return { src: tela.toDataURL("image/png"), w, h, em };
};

const miei = {
  tutti() { try { return JSON.parse(localStorage.getItem("timbri") || "[]").filter(t => typeof t === "string"); } catch { return []; } },
  salva(v) { localStorage.setItem("timbri", JSON.stringify(v.slice(0, QUANTI))); },
  tieni(t) { if (!PRONTI.includes(t)) this.salva([t, ...this.tutti().filter(x => x !== t)]); },
  dimentica(t) { this.salva(this.tutti().filter(x => x !== t)); },
};
let finestra = null, pronto = null, cambio = false;
function costruisci() {
  finestra = document.createElement("dialog"); finestra.id = "dlgTimbro"; finestra.className = "finestra"; finestra.setAttribute("aria-labelledby", "tm_titolo");
  finestra.innerHTML = `<form method="dialog" autocomplete="off">
    <h2 id="tm_titolo">Timbro</h2>
    <div id="tm_vista"><img id="tm_disegno" alt="Anteprima del timbro" hidden><p id="tm_nota" class="piccolo" aria-live="polite">Scegli un timbro o scrivi il tuo.</p></div>
    <div class="timbri" id="tm_pronti" role="group" aria-label="Timbri pronti"></div>
    <div id="tm_gruppo_miei"><p class="etichetta">I tuoi timbri</p><div class="timbri" id="tm_miei" role="group" aria-label="I tuoi timbri"></div></div>
    <label for="tm_testo">Scritta del timbro</label><textarea id="tm_testo" rows="2" maxlength="160" spellcheck="false" placeholder="Per esempio: Ricevuto il"></textarea>
    <label class="spunta"><input type="checkbox" id="tm_data"> <span></span></label>
    <div id="tm_colori"><span class="etichetta">Colore</span>${COLORI.map(([c, n]) => `<button type="button" data-tinta="${c}" title="${n}" aria-label="${n}" style="--tinta:${c}"></button>`).join("")}<input type="color" id="tm_colore" aria-label="Un altro colore" title="Un altro colore"></div>
    <div class="fine"><button id="tm_no" type="button">Annulla</button><button id="tm_metti" type="submit"></button></div></form>`;
  document.body.append(finestra);
  const intero = () => [pulito($("tm_testo").value), $("tm_data").checked && oggi()].filter(Boolean).join("\n");
  const aggiorna = () => {
    const t = pulito($("tm_testo").value), tutto = intero(), colore = $("tm_colore").value;
    $("tm_disegno").hidden = !tutto; $("tm_nota").hidden = !!tutto; $("tm_metti").disabled = !tutto;
    if (tutto) { $("tm_disegno").src = disegnaTimbro(tutto, colore).src; $("tm_disegno").alt = "Anteprima del timbro " + tutto.replace("\n", " "); }
    for (const b of finestra.querySelectorAll("[data-timbro]")) { const si = b.dataset.timbro === t; b.classList.toggle("attivo", si); b.setAttribute("aria-pressed", si); }
    for (const b of finestra.querySelectorAll("[data-tinta]")) b.setAttribute("aria-pressed", b.dataset.tinta === colore);
  };
  const voce = t => { const b = document.createElement("button"); b.type = "button"; b.dataset.timbro = t; b.textContent = t.replaceAll("\n", " · "); return b; };
  const mostraMiei = () => {
    const v = miei.tutti(); $("tm_gruppo_miei").hidden = !v.length;
    $("tm_miei").replaceChildren(...v.map(t => {
      const s = document.createElement("span"), x = document.createElement("button"); x.type = "button"; x.className = "via"; x.textContent = "✕"; x.title = "Dimentica questo timbro"; x.setAttribute("aria-label", "Dimentica il timbro " + t.replaceAll("\n", " "));
      x.onclick = () => { miei.dimentica(t); mostraMiei(); aggiorna(); }; s.append(voce(t), x); return s;
    }));
  };
  $("tm_pronti").append(...PRONTI.map(voce));
  finestra.addEventListener("click", e => {
    const t = e.target.closest("[data-timbro]"), c = e.target.closest("[data-tinta]");
    if (t) $("tm_testo").value = t.dataset.timbro; else if (c) $("tm_colore").value = c.dataset.tinta; else return;
    aggiorna();
  });
  finestra.oninput = aggiorna;
  $("tm_no").onclick = () => finestra.close();
  finestra.querySelector("form").onsubmit = e => {
    e.preventDefault(); const tutto = intero(), colore = $("tm_colore").value; if (!tutto) return;
    const suo = pulito($("tm_testo").value); if (suo && !cambio) miei.tieni(suo);
    localStorage.setItem("timbro_colore", colore); finestra.close(); pronto({ testo: tutto, colore, ...disegnaTimbro(tutto, colore) });
  };
  finestra.prepara = attuale => {
    cambio = !!attuale; mostraMiei();
    $("tm_testo").value = attuale?.testo || ""; $("tm_data").checked = false; $("tm_data").nextElementSibling.textContent = `Aggiungi la data di oggi (${oggi()})`;
    $("tm_colore").value = attuale?.colore || localStorage.getItem("timbro_colore") || COLORI[0][0];
    $("tm_metti").textContent = attuale ? "Cambia il timbro" : "Metti sul foglio"; aggiorna();
  };
}
// fatto({testo, colore, src, w, h, em}) riceve il timbro; attuale = {testo, colore} di quello da cambiare
window.apriTimbro = (fatto, attuale) => { if (!finestra) costruisci(); pronto = fatto; finestra.prepara(attuale); finestra.showModal(); };
})();
