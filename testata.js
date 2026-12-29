// La testata, uguale in tutte le pagine: il pannello «Strumenti» e il pulsante che spegne il programma.
// Il contenuto sta in testata.html: lo mette app.py al posto di </h1>, segnando la voce della pagina aperta.
(() => {
  "use strict";
  const apri = document.getElementById("apriStrumenti"), pannello = document.getElementById("pannelloStrumenti");
  const link = [...pannello.querySelectorAll("a")];
  const aperto = () => pannello.matches(":popover-open");
  function metti() {
    pannello.style.display = "grid";                // si misura anche da chiuso: cosi' si apre gia' al suo posto
    const b = apri.getBoundingClientRect(), largo = pannello.offsetWidth;
    pannello.style.display = "";
    pannello.style.left = Math.max(8, Math.min(b.left, document.documentElement.clientWidth - largo - 8)) + "px";
    pannello.style.top = b.bottom + 9 + "px";
  }
  pannello.addEventListener("beforetoggle", e => {
    apri.setAttribute("aria-expanded", String(e.newState === "open"));
    if (e.newState === "open") metti();
  });
  addEventListener("resize", () => { if (aperto()) metti(); });
  apri.addEventListener("keydown", e => {
    if (e.key !== "ArrowDown") return;
    e.preventDefault(); if (!aperto()) pannello.showPopover(); link[0].focus();
  });
  pannello.addEventListener("keydown", e => {
    const i = link.indexOf(document.activeElement);
    const n = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: link.length - 1 }[e.key];
    if (n === undefined) return;
    e.preventDefault(); link.at(n % link.length).focus();
  });
  // il click prosegue verso passaggio.js, che porta con se' il PDF aperto
  pannello.addEventListener("click", e => { if (e.target.closest("a")) pannello.hidePopover(); });

  document.getElementById("spegni").onclick = async () => {
    if (!confirm("Chiudo il programma? Per riaprirlo: icona «Plico - Editor PDF» sul Desktop, o AVVIA.bat.")) return;
    try { await fetch("/chiudi", { method: "POST" }); } catch {}
    document.body.innerHTML = '<div style="font-family:Segoe UI,Arial;max-width:560px;margin:80px auto;text-align:center;color:#172b42">' +
      "<h1>Programma chiuso</h1><p>Puoi chiudere questa scheda.<br>Per riaprirlo: doppio clic sull’icona <b>Plico - Editor PDF</b> o su <b>AVVIA.bat</b>.</p></div>";
  };
})();
