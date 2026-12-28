// QR code: il disegno (senza librerie e senza internet) e la finestra di Modifica dove si scrive che cosa deve dire.
// La norma e' la ISO/IEC 18004. Si usano sempre i byte (UTF-8) e la correzione media: si legge anche se ne e' rovinato il 15%.
(() => {
"use strict";
const MISURE = 20;                                                       // oltre, i quadretti sono troppo fitti per una stampa
const CORREZIONE = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26];      // byte per blocco
const BLOCCHI = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16];
const capienza = m => {                                                  // byte in tutto, fra dati e correzione
  let n = (16 * m + 128) * m + 64;
  if (m >= 2) { const a = Math.floor(m / 7) + 2; n -= (25 * a - 10) * a - 55; if (m >= 7) n -= 36; }
  return n >> 3;
};
const dati = m => capienza(m) - CORREZIONE[m - 1] * BLOCCHI[m - 1], cifre = m => m < 10 ? 8 : 16;

function inParole(byte, m) {                                             // tipo, lunghezza, testo e riempimento
  const esce = Array(dati(m)).fill(0); let bit = 0;
  const metti = (v, quante) => { for (let i = quante - 1; i >= 0; i--, bit++) if (v >>> i & 1) esce[bit >> 3] |= 0x80 >> bit % 8; };
  metti(4, 4); metti(byte.length, cifre(m)); for (const b of byte) metti(b, 8);
  bit = Math.ceil(Math.min(bit + 4, esce.length * 8) / 8) * 8;
  for (let pieno = 0xEC; bit < esce.length * 8; pieno ^= 0xEC ^ 0x11) metti(pieno, 8);
  return esce;
}
const per = (a, b) => { let r = 0; for (let i = 7; i >= 0; i--) { r = r << 1 ^ (r >>> 7) * 0x11D; if (b >>> i & 1) r ^= a; } return r; };
function correzione(blocco, quanti) {                                    // Reed-Solomon
  const divisore = Array(quanti).fill(0); divisore[quanti - 1] = 1;
  for (let k = 0, radice = 1; k < quanti; k++, radice = per(radice, 2)) for (let i = 0; i < quanti; i++) divisore[i] = per(divisore[i], radice) ^ (divisore[i + 1] ?? 0);
  const resto = Array(quanti).fill(0);
  for (const b of blocco) { const f = b ^ resto.shift(); resto.push(0); divisore.forEach((d, i) => resto[i] ^= per(d, f)); }
  return resto;
}
function conCorrezione(tutti, m) {                                       // a blocchi mescolati: una macchia non ne rovina mai uno solo
  const quanti = BLOCCHI[m - 1], corto = Math.floor(tutti.length / quanti), corti = quanti - tutti.length % quanti, blocchi = [], esce = [];
  for (let i = 0, da = 0; i < quanti; i++) { const n = corto + (i < corti ? 0 : 1); blocchi.push(tutti.slice(da, da += n)); }
  const extra = blocchi.map(b => correzione(b, CORREZIONE[m - 1]));
  for (let i = 0; i <= corto; i++) for (const b of blocchi) if (i < b.length) esce.push(b[i]);
  for (let i = 0; i < CORREZIONE[m - 1]; i++) for (const c of extra) esce.push(c[i]);
  return esce;
}
const MASCHERE = [(x, y) => (x + y) % 2, (x, y) => y % 2, x => x % 3, (x, y) => (x + y) % 3, (x, y) => (Math.floor(x / 3) + (y >> 1)) % 2,
  (x, y) => x * y % 2 + x * y % 3, (x, y) => (x * y % 2 + x * y % 3) % 2, (x, y) => ((x + y) % 2 + x * y % 3) % 2];

function disegna(parole, m, maschera) {
  const lato = 17 + 4 * m, neri = new Uint8Array(lato * lato), fissi = new Uint8Array(lato * lato), ultimo = lato - 1;
  const fisso = (x, y, nero) => { neri[y * lato + x] = nero ? 1 : 0; fissi[y * lato + x] = 1; };
  for (let i = 0; i < lato; i++) { fisso(6, i, i % 2 === 0); fisso(i, 6, i % 2 === 0); }
  for (const [cx, cy] of [[3, 3], [lato - 4, 3], [3, lato - 4]]) for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) {
    const x = cx + dx, y = cy + dy, d = Math.max(Math.abs(dx), Math.abs(dy));
    if (x >= 0 && y >= 0 && x < lato && y < lato) fisso(x, y, d !== 2 && d !== 4);
  }
  if (m > 1) {
    const quanti = Math.floor(m / 7) + 2, passo = Math.floor((m * 4 + quanti * 2 + 1) / (quanti * 2 - 2)) * 2;
    const centri = [6, ...Array.from({ length: quanti - 1 }, (_, i) => lato - 7 - passo * (quanti - 2 - i))], fine = centri.at(-1);
    for (const cx of centri) for (const cy of centri) {
      if (cx === 6 && (cy === 6 || cy === fine) || cx === fine && cy === 6) continue;              // li' ci sono gli angoli grandi
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) fisso(cx + dx, cy + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
    }
  }
  if (m >= 7) {
    let resto = m; for (let i = 0; i < 12; i++) resto = resto << 1 ^ (resto >>> 11) * 0x1F25;
    for (let i = 0, bit = m << 12 | resto; i < 18; i++) { const a = lato - 11 + i % 3, b = Math.floor(i / 3), nero = bit >>> i & 1; fisso(a, b, nero); fisso(b, a, nero); }
  }
  let resto = maschera; for (let i = 0; i < 10; i++) resto = resto << 1 ^ (resto >>> 9) * 0x537;       // correzione media (zero) e maschera
  for (let i = 0, bit = (maschera << 10 | resto) ^ 0x5412; i < 15; i++) {
    const nero = bit >>> i & 1;
    if (i < 6) fisso(8, i, nero); else if (i < 8) fisso(8, i + 1, nero); else if (i === 8) fisso(7, 8, nero); else fisso(14 - i, 8, nero);
    if (i < 8) fisso(ultimo - i, 8, nero); else fisso(8, lato - 15 + i, nero);
  }
  fisso(8, lato - 8, true);
  let i = 0, su = true;
  for (let destra = ultimo; destra > 0; destra -= 2, su = !su) {                                         // colonne di due, da destra
    if (destra === 6) destra = 5;
    for (let passo = 0; passo < lato; passo++) for (const x of [destra, destra - 1]) {
      const y = su ? ultimo - passo : passo;
      if (fissi[y * lato + x]) continue;
      const bit = i < parole.length * 8 ? parole[i >> 3] >>> 7 - i % 8 & 1 : 0; i++;
      neri[y * lato + x] = bit ^ (MASCHERE[maschera](x, y) === 0 ? 1 : 0);
    }
  }
  return { lato, neri };
}
function difetti({ lato, neri }) {                                       // quanto puo' confondere un lettore: si tiene la maschera migliore
  let n = 0;
  for (const dritto of [true, false]) for (let a = 0; a < lato; a++) {
    const nero = b => b >= 0 && b < lato && !!neri[dritto ? a * lato + b : b * lato + a];
    for (let b = 0, lunga = 0; b < lato; b++) {
      lunga = b && nero(b) === nero(b - 1) ? lunga + 1 : 1;
      if (lunga === 5) n += 3; else if (lunga > 5) n++;
      if ([0, 2, 3, 4, 6].every(k => nero(b + k)) && !nero(b + 1) && !nero(b + 5)) {
        if (![1, 2, 3, 4].some(k => nero(b - k))) n += 40;
        if (![7, 8, 9, 10].some(k => nero(b + k))) n += 40;
      }
    }
  }
  for (let y = 0; y < lato - 1; y++) for (let x = 0; x < lato - 1; x++) { const i = y * lato + x; if (neri[i] === neri[i + 1] && neri[i] === neri[i + lato] && neri[i] === neri[i + lato + 1]) n += 3; }
  return n + Math.floor(Math.abs(Math.floor(neri.reduce((s, v) => s + v, 0) * 100 / neri.length) - 50) / 5) * 10;
}

// {lato, neri}: il QR piu' piccolo che basta; null se il testo e' vuoto o troppo lungo.
window.qr = testo => {
  const byte = new TextEncoder().encode(testo);
  if (!byte.length) return null;
  let m = 1; while (m <= MISURE && 4 + cifre(m) + 8 * byte.length > 8 * dati(m)) m++;
  if (m > MISURE) return null;
  const parole = conCorrezione(inParole(byte, m), m);
  return MASCHERE.map((_, k) => disegna(parole, m, k)).map(q => [difetti(q), q]).reduce((a, b) => b[0] < a[0] ? b : a)[1];
};
window.qrTesti = {
  link(t) {                                                              // «esempio.it», un'email o un numero di telefono
    t = t.trim();
    if (/^(https?:\/\/|mailto:|tel:)\S+$/i.test(t)) return t;
    if (/^[+0-9 .\/()-]+$/.test(t)) { const n = t.replace(/[^+\d]/g, ""); return /^\+?\d{3,15}$/.test(n) ? "tel:" + n : ""; }
    if (/^[^\s@:\/]+@[^\s@:\/]+\.[^\s@:\/]{2,}$/.test(t)) return "mailto:" + t;
    return /^[\p{L}\p{N}-]+(\.[\p{L}\p{N}-]+)*\.\p{L}{2,}([\/:?#]\S*)?$/u.test(t) ? "https://" + t : "";
  },
  contatto(nome, telefono, email, azienda) {
    const v = t => t.trim().replace(/[\\;,]/g, "\\$&");
    if (!nome.trim()) return "";
    return ["BEGIN:VCARD", "VERSION:3.0", `N:;${v(nome)};;;`, "FN:" + v(nome), azienda.trim() && "ORG:" + v(azienda), telefono.trim() && "TEL:" + v(telefono), email.trim() && "EMAIL:" + v(email), "END:VCARD"].filter(Boolean).join("\n");
  },
  wifi(rete, password) {                                                 // gli spazi contano
    const v = t => t.replace(/[\\;,:"]/g, "\\$&");
    return !rete.trim() ? "" : password ? `WIFI:T:WPA;S:${v(rete)};P:${v(password)};;` : `WIFI:T:nopass;S:${v(rete)};;`;
  },
};

const $ = id => document.getElementById(id), BORDO = 4;                  // senza il bordo bianco i telefoni non lo trovano
function dipingi(tela, q) {
  const passo = Math.floor(1400 / (q.lato + 2 * BORDO)) + 1, g = tela.getContext("2d");
  tela.width = tela.height = (q.lato + 2 * BORDO) * passo;
  g.fillStyle = "#fff"; g.fillRect(0, 0, tela.width, tela.height); g.fillStyle = "#000";
  q.neri.forEach((nero, i) => { if (nero) g.fillRect((i % q.lato + BORDO) * passo, (Math.floor(i / q.lato) + BORDO) * passo, passo, passo); });
}
const campo = (id, nome, altro = "") => `<label for="${id}">${nome}</label><input type="text" id="${id}" maxlength="200" autocomplete="off" spellcheck="false" ${altro}>`;
let finestra = null, pronta = null;
function costruisci() {
  finestra = document.createElement("dialog"); finestra.id = "dlgQr"; finestra.className = "finestra"; finestra.setAttribute("aria-labelledby", "qr_titolo");
  finestra.innerHTML = `<form method="dialog" autocomplete="off">
    <h2 id="qr_titolo">QR code</h2>
    <div id="qr_vista"><canvas id="qr_tela" role="img" aria-label="Anteprima del QR code" hidden></canvas><p id="qr_nota" class="piccolo" aria-live="polite"></p></div>
    <div class="scelte" id="qr_tipi" role="group" aria-label="Che cosa contiene">${[["testo", "Testo"], ["link", "Link"], ["contatto", "Contatto"], ["wifi", "Wi-Fi"]].map(([t, n]) => `<button type="button" data-qr="${t}">${n}</button>`).join("")}</div>
    <div data-campi="testo"><label for="qr_testo">Testo da leggere</label><textarea id="qr_testo" rows="3" maxlength="1000"></textarea></div>
    <div data-campi="link">${campo("qr_link", "Sito, email o telefono", `placeholder="www.esempio.it"`)}</div>
    <div data-campi="contatto">${campo("qr_nome", "Nome e cognome")}${campo("qr_telefono", "Telefono")}${campo("qr_email", "Email")}${campo("qr_azienda", "Scuola o azienda")}</div>
    <div data-campi="wifi">${campo("qr_rete", "Nome della rete")}${campo("qr_password", "Password della rete", `placeholder="Vuota se la rete è aperta"`)}</div>
    <p class="piccolo">Chi inquadra il QR code legge tutto quello che scrivi qui. Si crea su questo PC, senza internet.</p>
    <div class="fine"><button id="qr_no" type="button">Annulla</button><button id="qr_metti" type="submit">Metti sul foglio</button></div></form>`;
  document.body.append(finestra);
  const scritto = () => ({
    testo: () => $("qr_testo").value.trim(), link: () => qrTesti.link($("qr_link").value),
    contatto: () => qrTesti.contatto($("qr_nome").value, $("qr_telefono").value, $("qr_email").value, $("qr_azienda").value),
    wifi: () => qrTesti.wifi($("qr_rete").value, $("qr_password").value),
  })[finestra.dataset.tipo]();
  const aggiorna = () => {
    const t = scritto(), q = t ? qr(t) : null;
    $("qr_tela").hidden = !q; $("qr_nota").hidden = !!q; $("qr_metti").disabled = !q;
    if (q) dipingi($("qr_tela"), q); else $("qr_nota").textContent = t ? "È troppo lungo: accorcialo." : "Scrivi qui sotto: il QR code compare qui.";
  };
  const scegli = tipo => {
    finestra.dataset.tipo = tipo;
    for (const b of finestra.querySelectorAll("[data-qr]")) { b.classList.toggle("attivo", b.dataset.qr === tipo); b.setAttribute("aria-pressed", b.dataset.qr === tipo); }
    for (const d of finestra.querySelectorAll("[data-campi]")) d.hidden = d.dataset.campi !== tipo;
    aggiorna(); finestra.querySelector(`[data-campi=${tipo}] :is(input,textarea)`).focus();
  };
  finestra.scegli = scegli;
  $("qr_tipi").onclick = e => { const b = e.target.closest("[data-qr]"); if (b) scegli(b.dataset.qr); };
  finestra.oninput = aggiorna;
  $("qr_no").onclick = () => finestra.close();
  finestra.querySelector("form").onsubmit = e => {
    e.preventDefault(); aggiorna(); if ($("qr_metti").disabled) return;
    const t = $("qr_tela"); finestra.close(); pronta({ src: t.toDataURL("image/png"), w: t.width, h: t.height });
  };
  finestra.onclose = () => { $("qr_password").value = ""; };             // la password del Wi-Fi non resta nella pagina
}
// Apre la finestra; fatto({src, w, h}) riceve il disegno quando si preme «Metti sul foglio».
window.apriQr = fatto => { if (!finestra) costruisci(); pronta = fatto; finestra.showModal(); finestra.scegli(finestra.dataset.tipo || "testo"); };
})();
