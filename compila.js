// La compilazione guidata di Leggi (lato server: compila.py): un campo del modulo alla volta, con la pagina accanto che si aggiorna.
(() => {
"use strict";
const $ = id => document.getElementById(id), pannello = $("compila"), corpo = $("corpoCompila");
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let modulo = null, valori = {}, mandate = "{}", qui = 0, giro = 0, daSalvare = false, bloccato = false;      // qui = campi.length: il riepilogo

const valore = c => c.id in valori ? valori[c.id] : c.valore;
const pieno = c => Array.isArray(valore(c)) ? valore(c).length > 0 : String(valore(c)).trim() !== "";
const nome = (c, i) => c.etichetta || `Campo ${i + 1}`;
const finito = () => qui >= modulo.campi.length;

// ------------------------------------------------------------ date: nel campo come le vuole il modulo, qui col calendario
const PEZZI = { dd: "(\\d{1,2})", d: "(\\d{1,2})", mm: "(\\d{1,2})", m: "(\\d{1,2})", yyyy: "(\\d{4})", yy: "(\\d{2})" }, PEZZO = /yyyy|yy|mm|m|dd|d/g;
const aNumeri = f => /^(?:[^a-z]*(?:yyyy|yy|mm|m|dd|d))+[^a-z]*$/i.test(f) && !/mmm/i.test(f);
function dataISO(testo, formato) {                 // "" se non e' una data scritta cosi'
  const f = formato.toLowerCase(), chiavi = f.match(PEZZO), v = testo.match(new RegExp("^" + f.split(PEZZO).map(s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).reduce((a, s, i) => a + PEZZI[chiavi[i - 1]] + s) + "$"));
  if (!v) return "";
  const d = {}; chiavi.forEach((k, i) => d[k[0]] = v[i + 1]);
  return `${d.y?.length === 2 ? "20" + d.y : d.y || ""}-${(d.m || "").padStart(2, "0")}-${(d.d || "").padStart(2, "0")}`;
}
function dataScritta(iso, formato) {
  const [y, m, d] = iso.split("-");
  return iso && formato.toLowerCase().replace(PEZZO, k => ({ yyyy: y, yy: y.slice(2), mm: m, m: +m, dd: d, d: +d }[k]));
}
const eNumero = t => /^\s*[-+]?\s*(\d{1,3}([.,]\d{3})+([.,]\d*)?|\d+([.,]\d*)?|[.,]\d+)\s*[€%]?\s*$/.test(t);

const quanto = t => { let s = t.replace(/[^\d.,+-]/g, ""); if (s.includes(",") && s.lastIndexOf(".") < s.lastIndexOf(",") || /^[-+]?\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, "").replace(",", "."); return parseFloat(s.replace(/,/g, "")); };
const it = n => n.toLocaleString("it-IT", { maximumFractionDigits: 8 });
const entro = ({ limiti: [a, b] }) => b === null ? `da ${it(a)} in su` : a === null ? `fino a ${it(b)}` : `da ${it(a)} a ${it(b)}`;
const sbagliato = (c, v) => (c.numero !== undefined || c.limiti) && String(v).trim() !== "" && (!eNumero(v) || Boolean(c.limiti) && (c.limiti[0] !== null && quanto(v) < c.limiti[0] || c.limiti[1] !== null && quanto(v) > c.limiti[1]));

// ------------------------------------------------------------ la scheda di un campo
function aiuto(c) {
  if (c.data) return aNumeri(c.data) ? "" : `Scrivi la data così: ${c.data}`;
  if (c.limiti) return `Un numero ${entro(c)}`;
  if (c.numero !== undefined) return "Un numero, per esempio 1.250,50";
  if (c.piu) return "Puoi sceglierne più di una";
  return c.massimo ? `Al massimo ${c.massimo} caratter${c.massimo === 1 ? "e" : "i"}` : c.tipo === "righe" ? "Per andare avanti: Ctrl e Invio" : "";
}
const opzione = (tipo, v, testo, si) => `<label class="opzione"><input type="${tipo}" name="cp_voce" value="${esc(v)}"${si ? " checked" : ""}><span>${esc(testo)}</span></label>`;
function controllo(c) {
  const v = valore(c), id = 'id="cp_valore" aria-describedby="cp_nota"', max = c.massimo ? ` maxlength="${c.massimo}"` : "";
  if (c.tipo === "righe") return `<textarea ${id} rows="5"${max}>${esc(v)}</textarea>`;
  if (c.tipo === "casella") return opzione("checkbox", c.voci[0].id, "Segna questa casella", v);
  if (c.tipo === "scelta") return `<div class="opzioni" role="radiogroup" aria-labelledby="cp_nome">${c.voci.map(x => opzione("radio", x.id, x.testo || x.stato, v === x.id)).join("")}</div>`;
  if (c.tipo === "elenco") {
    if (c.libero) return `<input ${id} list="cp_voci" value="${esc(c.voci.find(x => x[0] === v[0])?.[1] ?? v[0] ?? "")}"><datalist id="cp_voci">${c.voci.map(x => `<option value="${esc(x[1])}">`).join("")}</datalist>`;
    if (c.piu || c.voci.length <= 7) return `<div class="opzioni" role="${c.piu ? "group" : "radiogroup"}" aria-labelledby="cp_nome">${c.voci.map(x => opzione(c.piu ? "checkbox" : "radio", x[0], x[1] || "—", v.includes(x[0]))).join("")}</div>`;
    return `<select ${id}><option value="">Scegli…</option>${c.voci.map((x, i) => `<option value="${i}"${v[0] === x[0] ? " selected" : ""}>${esc(x[1])}</option>`).join("")}</select>`;
  }
  const iso = c.data && aNumeri(c.data) ? dataISO(v, c.data) : "";
  if (c.data && aNumeri(c.data) && (iso || !v)) return `<input ${id} type="date" value="${iso}">`;
  return `<input ${id} type="${c.segreto ? "password" : "text"}"${c.numero !== undefined ? ' inputmode="decimal"' : ""}${max} value="${esc(v)}" autocomplete="off">`;
}
function letto(c) {                                // quello che c'e' nel controllo, come va nel PDF
  const el = $("cp_valore"), segnati = [...corpo.querySelectorAll("[name=cp_voce]:checked")].map(x => x.value);
  if (c.tipo === "casella" || c.tipo === "scelta") return segnati[0] || "";
  if (c.tipo === "elenco") return !el ? segnati : c.libero ? (el.value ? [c.voci.find(x => x[1] === el.value)?.[0] ?? el.value] : []) : el.value === "" ? [] : [c.voci[el.value][0]];
  return el.type === "date" ? dataScritta(el.value, c.data) : el.value;
}
function mostra(n, { fuoco = true, porta = true } = {}) {
  qui = Math.max(0, Math.min(modulo.campi.length, n));
  const quanti = modulo.campi.length, pieni = modulo.campi.filter(pieno).length;
  $("avanzamento").firstElementChild.style.width = pieni / quanti * 100 + "%";
  $("quantiCompila").textContent = pieni === 1 ? `1 campo compilato su ${quanti}` : `${pieni} campi compilati su ${quanti}`;
  $("cp_prima").disabled = !qui; $("cp_dopo").hidden = finito(); $("cp_dopo").textContent = qui === quanti - 1 ? "Controlla e salva" : "Avanti"; $("cp_fine").hidden = finito() || qui === quanti - 1;
  corpo.scrollTop = 0;
  if (finito()) riepilogo(fuoco); else {
    const c = modulo.campi[qui];
    corpo.innerHTML = `<p class="dove"><span>Campo ${qui + 1} di ${quanti} · pagina ${c.posti[0][0] + 1}</span>${c.obbligatorio ? '<b class="obbligo">Obbligatorio</b>' : ""}</p>
      <${$tag(c)} id="cp_nome">${esc(nome(c, qui))}</${$tag(c).split(" ")[0]}>${controllo(c)}<p class="nota" id="cp_nota">${esc(aiuto(c))}</p>
      <button type="button" class="svuotaCampo" id="cp_svuota">Svuota il campo</button>`;
    $("cp_svuota").hidden = !pieno(c);
    $("cp_svuota").onclick = () => { scrivi(c, Array.isArray(c.valore) ? [] : ""); mostra(qui, { porta: false }); };
    if (fuoco) (corpo.querySelector("[name=cp_voce]:checked") || corpo.querySelector("input,textarea,select"))?.focus({ preventScroll: true });
    if (porta) leggiPDF.porta(c.posti[0][0], c.posti[0].slice(1, 5));
  }
  segnaposti();
}
const $tag = c => c.tipo === "casella" || c.tipo === "scelta" || c.tipo === "elenco" && !c.libero && (c.piu || c.voci.length <= 7) ? "h3" : 'label for="cp_valore"';
function scrivi(c, v) {
  valori[c.id] = v; daSalvare = true; manda();
  const pieni = modulo.campi.filter(pieno).length; $("avanzamento").firstElementChild.style.width = pieni / modulo.campi.length * 100 + "%";
  $("quantiCompila").textContent = pieni === 1 ? `1 campo compilato su ${modulo.campi.length}` : `${pieni} campi compilati su ${modulo.campi.length}`;
}
corpo.addEventListener("input", () => {
  if (finito()) return;
  const c = modulo.campi[qui], v = letto(c), nota = $("cp_nota"), male = c.tipo === "testo" && sbagliato(c, v);
  scrivi(c, v); $("cp_svuota").hidden = !pieno(c);
  nota.textContent = male ? c.limiti ? `Qui va un numero ${entro(c)}` : "Qui va un numero, per esempio 1.250,50" : c.massimo && !c.data ? `${v.length} di ${c.massimo} caratteri` : aiuto(c); nota.classList.toggle("male", Boolean(male));
});
pannello.addEventListener("keydown", e => {
  if (e.key === "Escape") { e.preventDefault(); chiudi(); }
  else if (e.key === "Enter" && !finito() && e.target.matches("input,select,textarea") && (e.target.tagName !== "TEXTAREA" || e.ctrlKey)) { e.preventDefault(); mostra(qui + 1); }
});

// ------------------------------------------------------------ alla fine: che cosa manca, e il salvataggio
function riepilogo(fuoco) {
  const mancano = modulo.campi.flatMap((c, i) => c.obbligatorio && !pieno(c) ? [i] : []);
  const sbagliati = modulo.campi.flatMap((c, i) => c.tipo === "testo" && sbagliato(c, valore(c)) ? [i] : []);
  const elenco = (v, titolo) => v.length ? `<p class="esitoCompila" data-tono="attento">${titolo}</p><ul>${v.map(i => `<li><button type="button" data-vai="${i}">${esc(nome(modulo.campi[i], i))}<small>pagina ${modulo.campi[i].posti[0][0] + 1}</small></button></li>`).join("")}</ul>` : "";
  corpo.innerHTML = `<h3 id="cp_nome" tabindex="-1">Controlla e salva</h3>
    ${elenco(mancano, mancano.length === 1 ? "Manca un campo obbligatorio" : `Mancano ${mancano.length} campi obbligatori`)}${elenco(sbagliati, "Qui serviva un numero, o un altro numero")}
    ${mancano.length || sbagliati.length ? "" : `<p class="esitoCompila">${modulo.campi.some(c => c.obbligatorio) ? "I campi obbligatori ci sono tutti." : "Tutto pronto."}</p>`}
    ${modulo.script ? '<p class="nota">Questo modulo ha anche calcoli o controlli fatti in un modo che Plico non esegue: ricontrolla i totali sul foglio.</p>' : ""}
    ${modulo.firme ? `<p class="nota">C’è ${modulo.firme === 1 ? "uno spazio" : `posto per ${modulo.firme} firme`} per la firma: dopo aver salvato puoi metterla con «Modifica».</p>` : ""}
    ${leggiPDF.stato().doc.firmato ? '<p class="nota">Questo PDF ha una firma digitale: nella copia compilata non sarà più valida.</p>' : ""}
    <label class="opzione"><input type="checkbox" id="cp_blocca"${bloccato ? " checked" : ""}><span>Blocca le risposte<small>Chi riceve il PDF le legge ma non le può cambiare nei campi</small></span></label>
    <button type="button" class="primario" id="cp_salva">Salva il PDF compilato</button><p class="nota" id="cp_nota" role="status"></p>
    <button type="button" class="svuotaCampo" id="cp_tutto">Svuota tutto il modulo</button>`;
  for (const b of corpo.querySelectorAll("[data-vai]")) b.onclick = () => mostra(+b.dataset.vai);
  $("cp_blocca").onchange = e => bloccato = e.target.checked;
  $("cp_salva").onclick = salva;
  $("cp_tutto").hidden = !modulo.campi.some(pieno);
  $("cp_tutto").onclick = () => {
    if (!confirm("Svuoto tutti i campi del modulo?")) return;
    for (const c of modulo.campi) valori[c.id] = Array.isArray(c.valore) ? [] : "";
    daSalvare = true; manda(); mostra(0);
  };
  if (fuoco) $("cp_nome").focus({ preventScroll: true });
}
async function salva() {
  const b = $("cp_salva"), mio = giro, doc = leggiPDF.stato().doc;
  b.disabled = true; $("cp_nota").textContent = "Preparo il PDF…";
  try {
    await manda.subito();
    const r = await leggiPDF.chiedi("/leggi/compilato", { blocca: bloccato }), file = new File([await r.blob()], doc.nome.replace(/(_compilato)?\.pdf$/i, "") + "_compilato.pdf", { type: "application/pdf" });
    if (mio !== giro) return;
    leggiPDF.scarica(file); daSalvare = false;
    $("cp_nota").textContent = `«${file.name}» è nella cartella Download. Il file di partenza non è cambiato.`;
  } catch (e) { if (mio === giro && $("cp_nota")) $("cp_nota").textContent = leggiPDF.spiega(e); }
  finally { b.disabled = false; if (b.isConnected && !pannello.contains(document.activeElement)) b.focus(); }
}

// ------------------------------------------------------------ sul foglio
let attesa = 0, invio = Promise.resolve();
function manda() { clearTimeout(attesa); attesa = setTimeout(() => manda.subito().catch(e => { if (e.message !== "vecchio") leggiPDF.avvisa(leggiPDF.spiega(e)); }), 350); }
manda.subito = () => {                             // una richiesta per volta: arrivano nell'ordine in cui si scrive
  clearTimeout(attesa);
  const mio = giro;
  return invio = invio.catch(() => {}).then(async () => {
    const ora = JSON.stringify(valori);
    if (mio !== giro || ora === mandate) return;
    const { pagine } = await leggiPDF.chiedi("/leggi/rispondi", { valori: JSON.parse(ora) });
    if (mio !== giro) return;
    mandate = ora; leggiPDF.rinfresca(pagine);
  });
};
function segnaposti(solo) {
  for (const strato of solo ? [solo] : document.querySelectorAll("#fogli .campiModulo")) strato.replaceChildren();
  if (!modulo || pannello.hidden) return;
  for (const strato of solo ? [solo] : document.querySelectorAll("#fogli .campiModulo")) {
    const n = Number(strato.closest(".foglio").dataset.n);
    modulo.campi.forEach((c, i) => c.posti.forEach(([p, x0, y0, x1, y1, voce]) => {
      if (p !== n) return;
      const b = document.createElement("button"); b.type = "button"; b.tabIndex = -1; b.title = nome(c, i);
      b.className = [i === qui && "questo", c.obbligatorio && !pieno(c) && "manca"].filter(Boolean).join(" ");
      b.style.cssText = `left:${x0}px;top:${y0}px;width:${x1 - x0}px;height:${y1 - y0}px`;
      b.onclick = () => {
        if (voce) { const v = valore(c); scrivi(c, v === voce ? (c.fissa ? v : "") : voce); }
        mostra(i, { porta: false });
      };
      strato.append(b);
    }));
  }
}
addEventListener("leggi-foglio", e => { const s = document.createElement("div"); s.className = "campiModulo"; e.detail.append(s); segnaposti(s); });

// ------------------------------------------------------------ aprire e chiudere
function apri() {
  if (!modulo) return;
  if (!$("assistente").hidden) $("apriAssistente").click();
  window.controllaPDF?.chiudi();
  pannello.hidden = false; $("apriCompila").setAttribute("aria-expanded", "true"); leggiPDF.avvisa("");
  requestAnimationFrame(() => mostra(finito() ? 0 : qui));
}
function chiudi() { if (pannello.hidden) return; pannello.hidden = true; $("apriCompila").setAttribute("aria-expanded", "false"); segnaposti(); $("apriCompila").focus(); }
$("apriCompila").onclick = () => pannello.hidden ? apri() : chiudi();
$("chiudiCompila").onclick = chiudi;
$("apriAssistente").addEventListener("click", () => { if (!pannello.hidden && !$("assistente").hidden) { pannello.hidden = true; $("apriCompila").setAttribute("aria-expanded", "false"); segnaposti(); } });
$("cp_prima").onclick = () => mostra(qui - 1); $("cp_dopo").onclick = () => mostra(qui + 1); $("cp_fine").onclick = () => mostra(modulo.campi.length);
addEventListener("leggi-aperto", async () => {
  const mio = ++giro; modulo = null; valori = {}; mandate = "{}"; qui = 0; daSalvare = bloccato = false; clearTimeout(attesa);
  pannello.hidden = true; $("apriCompila").hidden = true; $("apriCompila").setAttribute("aria-expanded", "false");
  let m;
  try { m = await leggiPDF.chiedi("/leggi/modulo", {}); } catch { return; }                 // il PDF si legge lo stesso
  if (mio !== giro) return;
  if (m.xfa && $("notizia").hidden) return leggiPDF.avvisa("Questo modulo è fatto in un formato (XFA) che si compila solo col programma con cui è nato.");
  if (!m.campi.length) return;
  modulo = m; $("apriCompila").hidden = false;
  if ($("notizia").hidden) leggiPDF.avvisa(`Questo PDF è un modulo con ${m.campi.length === 1 ? "un campo" : m.campi.length + " campi"} da compilare.`, "Compila", apri);
});
addEventListener("beforeunload", e => { if (daSalvare) e.preventDefault(); });
window.compilaPDF = {
  apri, chiudi, daSalvare: () => daSalvare, compilato: () => Object.keys(valori).length > 0, subito: () => manda.subito(),
  lascia: () => !daSalvare || confirm("Non hai ancora salvato il modulo compilato. Apro l’altro PDF e perdo le risposte?"),
  passato: () => { daSalvare = false; },            // si continua in Modifica con le risposte
  dimentica: () => { mandate = "{}"; },              // il programma si e' riavviato: le risposte vanno rimandate
  stato: () => ({ modulo, valori, qui }),
};
})();
