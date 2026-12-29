// «Controlla il PDF» di Leggi (lato server: controlla.py): accessibilita' e tipografia, coi problemi da vedere sul foglio.
(() => {
"use strict";
const $ = id => document.getElementById(id), pannello = $("controlla"), corpo = $("corpoControlla");
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const ico = d => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
const TONI = {
  male: ["Da sistemare", ico("M12 3 2.5 20h19zM12 10v4.5M12 17.4v.1")], attento: ["Da guardare", ico("M12 3a9 9 0 1 0 .01 0M12 7.5v5.5M12 16.4v.1")],
  info: ["Da sapere", ico("M12 3a9 9 0 1 0 .01 0M12 11v6M12 7.5v.1")], bene: ["A posto", ico("m5 12.5 4.5 4.5L19 7.5")],
};
const LINGUE = { "it-IT": "Italiano", "en-GB": "Inglese", "fr-FR": "Francese", "de-DE": "Tedesco", "es-ES": "Spagnolo", "pt-PT": "Portoghese", "ro-RO": "Romeno", "sq-AL": "Albanese", "uk-UA": "Ucraino", "ar": "Arabo", "zh-CN": "Cinese", "la": "Latino" };
let quale = "accessibilita", esiti = {}, giro = 0, scritto = {}, mostrato = null, daSalvare = false;           // scritto: quello che si corregge da qui

const pagine = v => [...new Set(v.dove.map(d => d[0]))];
const vai = (d, i) => `<button type="button" class="vaiPunto" data-punto="${i}">Pagina ${d[0] + 1}${d[2] ? `<small>${esc(d[2])}</small>` : ""}</button>`;
function punti(v, k) {                             // i posti: pochi subito, gli altri a richiesta
  if (!v.dove.length) return "";
  const tutti = v.dove.some(d => d[1] || d[2]) ? v.dove : pagine(v).map(n => [n, null, ""]), pochi = tutti.slice(0, 4), altri = tutti.slice(4);
  v.posti = tutti;
  return `<div class="punti" data-voce="${k}">${pochi.map(vai).join("")}${altri.length ? `<details><summary>Altri ${v.quanti > v.dove.length ? v.quanti - 4 : altri.length}</summary>${altri.map((d, i) => vai(d, i + 4)).join("")}</details>` : ""}</div>`;
}
function rimedio(v) {                              // quello che si sistema senza uscire da Leggi
  const testo = (gruppo, id, i, segnaposto, valore = "") => `<div class="daScrivere"><button type="button" class="vaiPunto" data-solo="${i}">Pagina ${v.dove[i][0] + 1}</button>
    <input data-gruppo="${gruppo}" data-id="${id}" aria-label="${esc(segnaposto)}, pagina ${v.dove[i][0] + 1}" placeholder="${esc(segnaposto)}" maxlength="400" value="${esc(scritto[gruppo]?.[id] ?? valore)}"></div>`;
  if (v.id === "titolo" && v.tono !== "bene") return `<input id="ct_titolo" aria-label="Titolo del documento" placeholder="Titolo del documento" maxlength="300" value="${esc(scritto.titolo ?? v.valore)}">`;
  if (v.id === "lingua" && v.tono !== "bene") return `<select id="ct_lingua" aria-label="Lingua del documento"><option value="">Scegli la lingua…</option>${Object.entries(LINGUE).map(([k, n]) => `<option value="${k}"${scritto.lingua === k ? " selected" : ""}>${n}</option>`).join("")}</select>`;
  if (v.figure) return v.figure.map((x, i) => testo("figure", x, i, "Che cosa si vede")).join("") + resto(v);
  if (v.campi) return v.campi.map((x, i) => testo("campi", x, i, "Che cosa va scritto", v.dove[i][2])).join("") + resto(v);
  return "";
}
const resto = v => v.quanti > v.dove.length ? `<p class="nota">Ce ne sono altri ${v.quanti - v.dove.length}: salva la copia e ricontrolla per vederli.</p>` : "";
const scheda = (v, k) => {
  const r = rimedio(v);
  return `<li data-tono="${v.tono}">${TONI[v.tono][1]}<div><b>${esc(v.titolo)}</b>${v.spiega ? `<p>${esc(v.spiega)}</p>` : ""}${r || punti(v, k)}</div></li>`;
};
function mostra() {
  const e = esiti[quale];
  for (const b of pannello.querySelectorAll("[role=tab]")) { const si = b.dataset.quale === quale; b.setAttribute("aria-selected", si); b.tabIndex = si ? 0 : -1; }
  corpo.setAttribute("aria-labelledby", "ct_" + quale);
  $("piedeControlla").hidden = quale !== "accessibilita" || !e?.voci?.some(v => v.tono !== "bene" && ["titolo", "lingua", "figure", "campi", "ordine"].includes(v.id));
  segna(null);
  if (!e) { corpo.innerHTML = '<p class="attesa" role="status"><i></i>Guardo il PDF…</p>'; return; }
  if (e.errore) { corpo.innerHTML = `<p class="nota male" role="alert">${esc(e.errore)}</p><button type="button" class="primario" id="ct_riprova">Riprova</button>`; $("ct_riprova").onclick = () => { delete esiti[quale]; guarda(); }; return; }
  const n = t => e.voci.filter(v => v.tono === t).length, male = n("male"), attento = n("attento");
  const frase = [male && (male === 1 ? "1 cosa da sistemare" : `${male} cose da sistemare`), attento && (attento === 1 ? "1 da guardare" : `${attento} da guardare`)].filter(Boolean).join(", ");
  corpo.innerHTML = `<p class="esitoCompila"${male || attento ? ' data-tono="attento"' : ""} role="status">${frase || (quale === "accessibilita" ? "Non ho trovato problemi." : "Sembra pronto per la stampa.")}</p>
    ${e.viste < e.pagine ? `<p class="nota">Il PDF è lungo: ho guardato le prime ${e.viste} pagine su ${e.pagine}.</p>` : ""}
    ${["male", "attento", "info"].map(t => n(t) ? `<h3>${TONI[t][0]}</h3><ul class="vociControllo">${e.voci.map((v, k) => v.tono === t ? scheda(v, k) : "").join("")}</ul>` : "").join("")}
    ${n("bene") ? `<details class="aPosto"${frase ? "" : " open"}><summary>${TONI.bene[0]} (${n("bene")})</summary><ul class="vociControllo">${e.voci.map((v, k) => v.tono === "bene" ? scheda(v, k) : "").join("")}</ul></details>` : ""}
    <p class="nota">${quale === "accessibilita" ? "È un aiuto pratico, non una certificazione: per un documento che deve rispettare la legge serve anche una persona che lo provi con un lettore di schermo." : "È un controllo generale: ogni tipografia ha le sue regole, chiedile prima di consegnare."}</p>`;
  corpo.scrollTop = 0;
}
async function guarda() {
  mostra();
  if (esiti[quale]) return;
  const mio = giro, cosa = quale;
  let e;
  try { await window.compilaPDF?.subito(); e = await leggiPDF.chiedi("/leggi/controlla", { cosa }); }
  catch (x) { if (x.message === "vecchio") return; e = { errore: leggiPDF.spiega(x) }; }
  if (mio !== giro) return;
  esiti[cosa] = e;
  if (cosa === quale && !pannello.hidden) mostra();
}

// ------------------------------------------------------------ il punto sul foglio
function segna(posto) {
  mostrato = posto;
  document.querySelectorAll("#fogli .segnoControllo").forEach(s => s.remove());
  document.querySelectorAll("#fogli .foglio").forEach(f => disegna(f.querySelector(".dentro"), Number(f.dataset.n)));
}
function disegna(dove, n) {
  if (!dove || !mostrato || mostrato[0] !== n || !mostrato[1]) return;
  const [x0, y0, x1, y1] = mostrato[1], s = document.createElement("div");
  s.className = "segnoControllo"; s.style.cssText = `left:${x0 - 3}px;top:${y0 - 3}px;width:${x1 - x0 + 6}px;height:${y1 - y0 + 6}px`;
  dove.append(s);
}
addEventListener("leggi-foglio", e => disegna(e.detail, Number(e.detail.closest(".foglio").dataset.n)));
corpo.addEventListener("click", e => {
  const b = e.target.closest(".vaiPunto"); if (!b) return;
  const voci = esiti[quale].voci, d = b.dataset.solo ? voci.find(v => v[b.nextElementSibling.dataset.gruppo]).dove[b.dataset.solo] : voci[b.closest(".punti").dataset.voce].posti[b.dataset.punto];
  corpo.querySelector(".vaiPunto[aria-current]")?.removeAttribute("aria-current"); b.setAttribute("aria-current", "true");
  if (d[1]) leggiPDF.porta(d[0], d[1]); else leggiPDF.salta(d[0]);
  segna(d);
});

// ------------------------------------------------------------ correzioni
corpo.addEventListener("input", e => {
  const t = e.target; daSalvare = true;
  if (t.id === "ct_titolo") scritto.titolo = t.value;
  else if (t.id === "ct_lingua") scritto.lingua = t.value;
  else if (t.dataset.gruppo) (scritto[t.dataset.gruppo] ||= {})[t.dataset.id] = t.value;
});
$("ct_salva").onclick = async () => {
  const b = $("ct_salva"), nota = $("ct_nota"), mio = giro, doc = leggiPDF.stato().doc;
  const campi = { ...scritto.campi };                                                     // quelli proposti valgono anche se non toccati
  for (const i of corpo.querySelectorAll('[data-gruppo="campi"]')) campi[i.dataset.id] ??= i.value;
  if (doc.firmato && !confirm("Questo PDF ha una firma digitale: nella copia corretta non sarà più valida. Vado avanti?")) return;
  b.disabled = true; nota.textContent = "Preparo il PDF…";
  try {
    await window.compilaPDF?.subito();
    const r = await leggiPDF.chiedi("/leggi/corretto", { ...scritto, titolo: scritto.titolo ?? $("ct_titolo")?.value, campi });
    const file = new File([await r.blob()], doc.nome.replace(/(_accessibile)?\.pdf$/i, "") + "_accessibile.pdf", { type: "application/pdf" });
    if (mio !== giro) return;
    leggiPDF.scarica(file); daSalvare = false;
    nota.textContent = `«${file.name}» è nella cartella Download. Il file di partenza non è cambiato.`;
  } catch (e) { if (mio === giro) nota.textContent = leggiPDF.spiega(e); }
  finally { b.disabled = false; if (!pannello.contains(document.activeElement)) b.focus(); }
};

// ------------------------------------------------------------ aprire e chiudere
function apri(cosa) {
  if (cosa) quale = cosa;
  if (!$("assistente").hidden) $("apriAssistente").click();
  window.compilaPDF?.chiudi();
  pannello.hidden = false; guarda();
  pannello.querySelector("[aria-selected=true]").focus({ preventScroll: true });
}
function chiudi() { if (pannello.hidden) return; pannello.hidden = true; segna(null); $("scorri").focus({ preventScroll: true }); }
$("apriControlla").onclick = () => { $("apriControlla").closest("details").open = false; apri(); };
$("chiudiControlla").onclick = chiudi;
for (const id of ["apriAssistente", "apriCompila"]) $(id).addEventListener("click", () => { if (!pannello.hidden && $(id).getAttribute("aria-expanded") === "true") { pannello.hidden = true; segna(null); } });
const schede = [...pannello.querySelectorAll("[role=tab]")];
for (const b of schede) b.onclick = () => { quale = b.dataset.quale; guarda(); };
pannello.addEventListener("keydown", e => {
  if (e.key === "Escape") { e.preventDefault(); chiudi(); }
  else if (/^Arrow(Left|Right)$/.test(e.key) && e.target.matches("[role=tab]")) { const b = schede[1 - schede.indexOf(e.target)]; b.click(); b.focus(); }
});
addEventListener("leggi-aperto", () => { giro++; esiti = {}; scritto = {}; mostrato = null; daSalvare = false; $("ct_nota").textContent = ""; pannello.hidden = true; });
addEventListener("beforeunload", e => { if (daSalvare) e.preventDefault(); });
window.controllaPDF = { apri, chiudi, lascia: () => !daSalvare || confirm("Non hai ancora salvato la copia corretta. Apro l’altro PDF e perdo quello che hai scritto?"), stato: () => ({ quale, esiti, scritto, mostrato }) };
})();
