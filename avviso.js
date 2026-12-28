// L'avviso di una versione nuova, uguale in tutte le pagine: un riquadro in basso e un segno sul logo e sulla voce del menu.
// Se c'e' qualcosa di nuovo lo dice il programma (aggiornamenti.avviso); a installare ci pensa la pagina Aggiornamenti.
(() => {
"use strict";
const DOPO = "avviso-rimandato", UN_GIORNO = 24 * 3600 * 1000;
if (location.pathname === "/aggiornamenti") return;                       // li' si vede gia' tutto
const rimandato = v => { try { const [n, q] = (localStorage.getItem(DOPO) || "").split("|"); return n === v && Date.now() - q < UN_GIORNO; } catch { return false; } };

function mostra(v) {
  const voce = document.querySelector('#menuLogo nav a[href="/aggiornamenti"]'), logo = document.getElementById("logo");
  voce.href = "/aggiornamenti#controlla";
  voce.insertAdjacentHTML("beforeend", "<small></small>"); voce.lastChild.textContent = v;
  logo.classList.add("nuovo"); logo.setAttribute("aria-label", logo.getAttribute("aria-label") + `, c’è la versione ${v}`);
  if (rimandato(v)) return;
  const a = document.createElement("aside");
  a.id = "avvisoVersione"; a.setAttribute("role", "status");
  a.innerHTML = `<b></b><p>Dopo l’aggiornamento Plico si riapre da solo.</p><div><a href="/aggiornamenti#controlla">Vedi e aggiorna</a><button type="button">Più tardi</button></div>`;
  a.querySelector("b").textContent = `È uscita la versione ${v} di Plico`;
  a.querySelector("button").onclick = () => { try { localStorage.setItem(DOPO, `${v}|${Date.now()}`); } catch { /* ricompare alla prossima pagina */ } a.remove(); };
  document.body.append(a);
}
fetch("/aggiornamenti/avviso", { headers: { "X-Anonimizzatore": "1" } }).then(r => r.json()).then(r => { if (r.nuova) mostra(r.nuova); }).catch(() => {});
})();
