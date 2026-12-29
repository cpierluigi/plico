// Le formule dei campi calcolati, con le stesse regole di formule.py: servono all'anteprima e a dire subito che cosa non va.
(() => {
"use strict";
const PEZZI = /\s*(?:(\d+(?:[.,]\d+)?)\s*(%)?|([A-Za-z])(?![A-Za-z])|([-+*/×÷:()−–]))/y, UGUALI = { "×": "*", "÷": "/", ":": "/", "−": "-", "–": "-" };
function leggi(testo, quanti) {
  testo = String(testo ?? "").slice(0, 300).trim();
  const pezzi = []; let i = 0;
  while (i < testo.length) {
    PEZZI.lastIndex = i; const m = PEZZI.exec(testo);
    if (!m) throw new Error(`non capisco «${testo.slice(i, i + 12).trim()}»`);
    i = PEZZI.lastIndex;
    if (m[1]) pezzi.push(parseFloat(m[1].replace(",", ".")) / (m[2] ? 100 : 1));
    else if (m[3]) {
      const n = m[3].toUpperCase().charCodeAt(0) - 65;
      if (n >= quanti) throw new Error(`«${m[3].toUpperCase()}» non è fra i campi scelti`);
      pezzi.push(["campo", n]);
    } else pezzi.push(UGUALI[m[4]] || m[4]);
  }
  if (!pezzi.length) throw new Error("è vuota");
  pezzi.push(null);
  const primo = giu => {
    let x = pezzi.shift();
    if (giu > 40) throw new Error("ha troppe parentesi");
    if (x === "-") return ["-", primo(giu + 1)];
    if (x === "+") return primo(giu + 1);
    if (x === "(") { x = somma(giu + 1); if (pezzi.shift() !== ")") throw new Error("manca una parentesi chiusa"); return x; }
    if (x === null) throw new Error("finisce a metà");
    if (typeof x === "string") throw new Error(`«${x}» è fuori posto`);
    return x;
  };
  const fila = (segni, sotto, giu) => { let a = sotto(giu); while (typeof pezzi[0] === "string" && segni.includes(pezzi[0])) a = [pezzi.shift(), a, sotto(giu)]; return a; };
  const somma = giu => fila("+-", g => fila("*/", primo, g), giu);
  const albero = somma(0);
  if (pezzi[0] !== null) throw new Error(pezzi[0] === ")" ? "c’è una parentesi di troppo" : "manca un segno fra due valori");
  return albero;
}
function calcola(x, valori) {                      // non finito se si divide per zero
  if (typeof x === "number") return x;
  if (x[0] === "campo") return valori[x[1]];
  const v = x.slice(1).map(y => calcola(y, valori));
  return v.length === 1 ? -v[0] : { "+": v[0] + v[1], "-": v[0] - v[1], "*": v[0] * v[1], "/": v[0] / v[1] }[x[0]];
}
// tolti dei campi, le lettere di quelli rimasti si spostano e al posto degli altri resta un «?» da sistemare
const cambia = (testo, prima, dopo) => String(testo ?? "").replace(/(?<![A-Za-z])[A-Za-z](?![A-Za-z])/g, l => { const k = dopo.indexOf(prima[l.toUpperCase().charCodeAt(0) - 65]); return k < 0 ? "?" : lettera(k); });
const lettera = k => String.fromCharCode(65 + k);
window.formulePDF = { leggi, calcola, cambia, lettera };
})();
