// La pagina iniziale: un file da trascinare, gli ultimi aperti, la ricerca fra le funzioni e l'elenco completo.
// Il file scelto arriva allo strumento come sempre: lo tiene il programma in memoria finche' l'altra pagina non lo ritira (passaggio.js).
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const { gruppi, trova, svg, per } = funzioniPlico;
  const el = (tag, testo, classe) => { const e = document.createElement(tag); if (testo) e.textContent = testo; if (classe) e.className = classe; return e; };
  const freccia = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h16m-6-6 6 6-6 6"/></svg>';
  let scelti = [], originali = false, occupato = false;

  // ------------------------------------------------------------ il file scelto
  const TIPI = { pdf: "pdf", p7m: "pdf", docx: "word", txt: "testo", jpg: "foto", jpeg: "foto", png: "foto" };
  const est = f => f.name.split(".").pop().toLowerCase();
  const tipo = f => TIPI[est(f)];
  // funzione -> scritta del pulsante; la prima e' quella piu' probabile
  const AZIONI = {
    pdf: { leggi: "Leggi", scrivi: "Modifica", firma: "Firma", compila: "Compila", word: "Converti in Word", comprimi: "Comprimi", password: "Metti una password", dividi: "Dividi", anonimizza: "Anonimizza" },
    piuPdf: { unisci: "Unisci in un PDF solo", comprimi: "Comprimi tutti", sblocca: "Togli le password", pulisci: "Togli i dati nascosti" },
    foto: { dafoto: "Crea un PDF", unisci: "Metti in ordine e unisci" },
    word: { anonimizza: "Anonimizza", pulisci: "Togli i dati nascosti" }, testo: { anonimizza: "Anonimizza" }, misti: { unisci: "Unisci in un PDF solo" }
  };
  // quali file accetta ogni pagina, e se ne accetta tanti
  const ACCETTA = { "/pagine": ["pdf", "foto"], "/immagini": ["pdf", "foto"], "/anonimizza": ["pdf", "word", "testo"], "/pulisci": ["pdf", "word"] };
  const SOLO = { dafoto: "foto", inimmagini: "pdf" };
  const SENZA = ["", "/aggiornamenti"];
  const TANTI = ["/pagine", "/immagini", "/pulisci", "/sblocca", "/comprimi"];
  const adatti = (dove, id) => scelti.length && !SENZA.includes(dove) && scelti.every(f => !SOLO[id] || SOLO[id] === tipo(f)) && scelti.every(f => (ACCETTA[dove] || ["pdf"]).includes(tipo(f))) && (scelti.length === 1 || TANTI.includes(dove)) &&
    (dove !== "/immagini" || new Set(scelti.map(tipo)).size === 1);
  const mb = n => n < 1e6 ? Math.max(1, Math.round(n / 1024)) + " KB" : (n / 1048576).toLocaleString("it-IT", { maximumFractionDigits: 1 }) + " MB";
  const dillo = (testo, classe = "errore") => { $("messaggio").className = testo ? classe : ""; $("messaggio").textContent = testo; };

  function mostra() {
    const n = scelti.length, tipi = new Set(scelti.map(tipo));
    $("apri").hidden = !!n; $("scelto").hidden = !n; $("porta").classList.toggle("pieno", !!n);
    if (!n) return;
    const genere = tipi.size > 1 ? "misti" : [...tipi][0] === "pdf" && n > 1 ? "piuPdf" : [...tipi][0];
    const [riga] = $("scelto").getElementsByClassName("file"), nome = n === 1 ? scelti[0].name : `${n} file`;
    riga.querySelector("i").textContent = tipi.size > 1 ? "FILE" : { pdf: "PDF", word: "DOC", testo: "TXT", foto: "FOTO" }[[...tipi][0]];
    riga.querySelector("b").textContent = riga.querySelector("b").title = nome;
    riga.querySelector("small").textContent = (n > 1 ? scelti.slice(0, 3).map(f => f.name).join(", ") + (n > 3 ? ` e altri ${n - 3}` : "") + " · " : "") + mb(scelti.reduce((t, f) => t + f.size, 0));
    $("scelto").querySelector(".azioni").replaceChildren(...Object.entries(AZIONI[genere]).filter(([id]) => adatti(per(id).dove, id)).map(([id, scritta], i) => {
      const b = el("button", "", i ? "" : "prima"); b.type = "button"; b.innerHTML = svg(per(id).ico) + "<span></span>"; b.lastChild.textContent = scritta;
      b.onclick = () => vai(per(id)); return b;
    }));
  }
  /** Prende i file; «maniglia» e' il riferimento con cui il browser li sa riaprire (Chrome ed Edge). */
  async function prendi(lista, { maniglia, passati } = {}) {
    lista = [...lista]; dillo("");
    const buoni = lista.filter(tipo);
    if (!buoni.length) return dillo("Qui si aprono PDF, anche firmati (.p7m), documenti Word (.docx), testi e foto JPG o PNG.");
    if (buoni.some(f => f.size > 300 * 1048576)) return dillo("Ogni file può essere al massimo di 300 MB.");
    if (buoni.reduce((t, f) => t + f.size, 0) > 600 * 1048576) return dillo("Tutti insieme sono troppo grandi (massimo 600 MB): scegline di meno.");
    if (buoni.length > 40) return dillo("Sono troppi per aprirli da qui: al massimo 40 per volta.");
    scelti = buoni; originali = !passati; mostra();
    if (buoni.length < lista.length) dillo(`Ho lasciato fuori ${lista.length - buoni.length === 1 ? "un file che" : lista.length - buoni.length + " file che"} non so aprire.`, "avviso");
    $("scelto").querySelector("h3").focus({ preventScroll: true });
    if (!passati && buoni.length === 1 && tipo(buoni[0]) === "pdf" && memoria.acceso()) {
      const chiave = await impronta(buoni[0]), suo = await memoria.prendi(chiave);
      await memoria.metti({ pagina: 0, pagine: 0, segnalibri: [], ...suo, impronta: chiave, nome: buoni[0].name, quando: Date.now(), maniglia: maniglia || suo?.maniglia });
      ultimi();
    }
  }
  window.paginaIniziale = { prendi };

  async function scegliFile() {
    if (!window.showOpenFilePicker) return $("file").click();
    try {
      const m = await showOpenFilePicker({ multiple: true, types: [{ description: "PDF, Word, testi e foto", accept: { "application/pdf": [".pdf"], "application/pkcs7-mime": [".p7m"],
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"], "text/plain": [".txt"], "image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"] } }] });
      prendi(await Promise.all(m.map(x => x.getFile())), { maniglia: m[0] });
    } catch (e) { if (e.name !== "AbortError") $("file").click(); }
  }
  $("apri").onclick = $("cambia").onclick = scegliFile;
  $("togli").onclick = () => { scelti = []; dillo(""); mostra(); $("apri").focus(); };
  $("file").onchange = e => { const f = [...e.target.files]; e.target.value = ""; if (f.length) prendi(f); };
  let sopra = 0;
  const conFile = e => e.dataTransfer?.types.includes("Files");
  addEventListener("dragenter", e => { if (conFile(e)) { sopra++; $("porta").classList.add("sopra"); } });
  addEventListener("dragleave", e => { if (conFile(e) && --sopra <= 0) { sopra = 0; $("porta").classList.remove("sopra"); } });
  addEventListener("dragover", e => { if (conFile(e)) e.preventDefault(); });
  addEventListener("drop", async e => {
    if (!conFile(e)) return;
    e.preventDefault(); sopra = 0; $("porta").classList.remove("sopra");
    const f = [...e.dataTransfer.files], m = e.dataTransfer.items[0]?.getAsFileSystemHandle?.();      // da chiedere subito, prima di ogni attesa
    if (f.length) prendi(f, { maniglia: await Promise.resolve(m).catch(() => null) });
  });

  // ------------------------------------------------------------ si va allo strumento
  async function porta(file, dove, altro = {}) {
    if (occupato) return;
    occupato = true; document.documentElement.classList.add("vado"); dillo("");
    try {
      if (dove !== "/leggi") file = await Promise.all(file.map(f => p7mPDF.e(f) ? p7mPDF.apri(f) : f));       // Leggi mostra anche le firme: lo apre da se'
      await passaggioPDF.porta(file, dove, altro);
    } catch (e) {
      dillo(e instanceof TypeError ? "Il programma non risponde: è ancora aperto?" : e.message);
      $("porta").scrollIntoView({ block: "center" });
    } finally { occupato = false; document.documentElement.classList.remove("vado"); }
  }
  function vai(f) {
    if (f.qui) return menuPlico.apri(f.qui);
    if (adatti(f.dove, f.id)) return porta(scelti, f.dove, { fai: f.id, originale: originali });
    location.assign(f.dove + (f.dove === "/aggiornamenti" ? "" : "#fai=" + f.id));
  }
  // anche il menu in alto porta con se' il file scelto
  document.addEventListener("click", e => {
    const a = e.target.closest("header nav a[href]");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || a.pathname === "/" || !adatti(a.pathname)) return;
    e.preventDefault(); porta(scelti, a.pathname, { originale: originali });
  });

  // ------------------------------------------------------------ gli ultimi aperti e i lavori lasciati a meta'
  function voce(titolo, sotto, ico, fai) {
    const li = el("li"), b = el("button"); b.type = "button"; b.innerHTML = svg(ico) + "<b></b><small></small>";
    b.querySelector("b").textContent = b.title = titolo; b.querySelector("small").textContent = sotto; b.onclick = fai; li.append(b); return li;
  }
  async function riapri(v) {
    if (!v.maniglia) { dillo(`Questo browser non può riaprire da solo «${v.nome}»: scegli di nuovo il file.`, "avviso"); return $("file").click(); }
    try {
      const f = await fileRecente(v), chiave = await impronta(f);
      if (chiave !== v.impronta) { await memoria.togli(v.impronta); await memoria.metti({ ...v, impronta: chiave }); }       // il file e' cambiato: pagina e segnalibri restano
      await porta([f], "/leggi", { originale: true });
    } catch (e) { dillo(e.message, e.classe); }
  }
  /** Una riga che si puo' togliere: la × chiama «via», poi il cursore passa alla riga accanto. */
  function conTogli(li, nome, via) {
    const b = el("button", "", "via"); b.type = "button"; b.title = "Togli dall’elenco"; b.setAttribute("aria-label", `Togli ${nome} dall’elenco`);
    b.innerHTML = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7l10 10M17 7 7 17"/></svg>';
    b.onclick = async () => {
      const posto = [...li.parentNode.children].indexOf(li);
      try { if (await via() === false) return; } catch (e) { dillo(e instanceof TypeError ? "Il programma non risponde: è ancora aperto?" : e.message); }
      await ultimi();
      const rimasti = $("ultimi").querySelectorAll(".via"); (rimasti[Math.min(posto, rimasti.length - 1)] || $("apri")).focus({ preventScroll: true });
    };
    li.classList.add("sua"); li.append(b); return li;
  }
  /** Una domanda, con eventuali caselle [id, titolo, spiegazione, segnata]. Risponde con gli id scelti, o null se si annulla. */
  function chiedi(titolo, testo, scritta, scelte = []) {
    const d = $("dlgTogli"), si = d.querySelector(".si"), caselle = d.querySelector(".scelte");
    d.querySelector("h2").textContent = titolo; d.querySelector("p").textContent = testo; si.textContent = scritta;
    caselle.replaceChildren(...scelte.map(([id, nome, che, segnata]) => {
      const l = el("label"), c = el("input"), s = el("span"); c.type = "checkbox"; c.value = id; c.checked = segnata;
      s.append(el("b", nome), el("small", che)); l.append(c, s); return l;
    }));
    const segnate = () => [...caselle.querySelectorAll(":checked")].map(c => c.value);
    caselle.onchange = () => { si.disabled = scelte.length > 0 && !segnate().length; }; caselle.onchange();
    d.showModal();
    return new Promise(ok => {                                   // «close» arriva in ritardo se la scheda non e' davanti: vale il pulsante premuto
      d.querySelector("form").onsubmit = e => ok(e.submitter?.value === "si" ? segnate() : null);
      d.onclose = () => { if (!d.open) ok(null); };              // Esc
    });
  }
  const contati = (n, uno, tanti) => n === 1 ? "1 " + uno : `${n} ${tanti}`;
  async function eliminaBozza(b) {
    const r = await fetch("/bozze/elimina", { method: "POST", headers: { "Content-Type": "application/json", "X-Anonimizzatore": "1" }, body: JSON.stringify({ id: b.id }) });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).errore || "Non sono riuscito a cancellare la copia.");
  }
  /** I lavori lasciati a meta', tranne quelli aperti adesso in un'altra scheda (il blocco e' quello di bozze.js). */
  async function daFinire() {
    try {
      const aperte = new Set((await navigator.locks.query()).held.map(x => x.name));
      return (await (await fetch("/bozze")).json()).bozze.filter(b => !aperte.has("bozza-" + b.id));
    } catch { return []; }
  }
  async function togliBozza(b) {
    if (!await chiedi("Elimini questo lavoro?", `Le modifiche a «${b.nome}» non sono ancora in un PDF salvato: si perdono. Il file di partenza resta dov’è.`, "Elimina")) return false;
    await eliminaBozza(b);
  }
  async function togliRecente(v) {
    const n = v.segnalibri?.length;
    if (n && !await chiedi("Lo tolgo dai recenti?", `Con «${v.nome}» se ne va${n === 1 ? " anche il segnalibro che hai" : `nno anche i ${n} segnalibri che hai`} messo. Il PDF resta dov’è.`, "Togli")) return false;
    await memoria.togli(v.impronta);
  }
  $("svuota").onclick = async () => {
    const visti = await memoria.tutti(), bozze = await daFinire(), segnalibri = visti.reduce((t, v) => t + (v.segnalibri?.length || 0), 0), scelte = [];
    if (visti.length) scelte.push(["recenti", "File recenti", contati(visti.length, "nome", "nomi") + (segnalibri ? ", con " + contati(segnalibri, "segnalibro", "segnalibri") : "") + ". I file restano dove sono.", true]);
    if (bozze.length) scelte.push(["bozze", "Lavori da finire", contati(bozze.length, "copia temporanea", "copie temporanee") + ". Le modifiche non salvate si perdono.", false]);
    if (!scelte.length) return ultimi();
    const via = await chiedi("Che cosa svuoto?", "", "Svuota", scelte);
    if (!via) return;
    try {
      if (via.includes("recenti")) await memoria.svuota();
      if (via.includes("bozze")) for (const b of bozze) await eliminaBozza(b);
    } catch (e) { dillo(e instanceof TypeError ? "Il programma non risponde: è ancora aperto?" : e.message); }
    await ultimi();
    ($("ultimi").classList.contains("vuoto") ? $("apri") : $("svuota")).focus({ preventScroll: true });
  };
  async function ultimi() {
    const bozze = await daFinire();
    const visti = await memoria.tutti(), quante = Math.min(bozze.length, 2), posti = 5 - quante;
    const righe = bozze.slice(0, 2).map(b => voce(b.nome, `Da finire in ${b.tipo === "moduli" ? "Moduli" : "Modifica"} · ${quandoDetto(b.quando * 1000)}`, "matita", () => location.assign("/" + b.tipo))).map((li, i) => conTogli(li, bozze[i].nome, () => togliBozza(bozze[i])));
    righe.push(...visti.slice(0, posti).map(v => conTogli(voce(v.nome, puntoDetto(v), "foglio", () => riapri(v)), v.nome, () => togliRecente(v))));
    $("ultimi").classList.toggle("vuoto", !righe.length);
    $("idee").hidden = righe.length > 2;
    $("ultimi").querySelector("ul").replaceChildren(...righe);
    $("ultimi").querySelector("a").hidden = visti.length <= posti;
  }
  $("idee").querySelector("ul").replaceChildren(...[["unisci", "Più PDF o foto in un file solo"], ["dafoto", "Fogli fotografati, raddrizzati da soli"], ["bianco", "Una pagina bianca da riempire"]]
    .map(([id, che]) => voce(per(id).titolo, che, per(id).ico, () => vai(per(id)))));
  ultimi();
  addEventListener("pageshow", e => { if (e.persisted) ultimi(); });

  // ------------------------------------------------------------ tutte le funzioni
  $("funzioni").querySelector(".gruppi").replaceChildren(...gruppi.map(g => {
    const s = el("section"), ul = el("ul"); s.append(el("h3", g.nome), ul);
    ul.append(...g.voci.map(f => {
      const li = el("li"), a = el(f.qui ? "button" : "a");
      if (f.qui) a.type = "button"; else a.href = f.dove + (f.dove === "/aggiornamenti" ? "" : "#fai=" + f.id);
      a.dataset.funzione = f.id; a.innerHTML = svg(f.ico) + "<span></span>"; a.lastChild.textContent = f.titolo;
      a.onclick = e => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); vai(f); };
      li.append(a); return li;
    }));
    return s;
  }));

  // ------------------------------------------------------------ la ricerca
  const casella = $("cerca"), lista = $("risposte");
  let risposte = [], attuale = -1;
  function segna(n) {
    attuale = n;
    [...lista.children].forEach((li, i) => li.setAttribute("aria-selected", String(i === n)));
    if (n < 0) return casella.removeAttribute("aria-activedescendant");
    casella.setAttribute("aria-activedescendant", "r" + n); lista.children[n].scrollIntoView({ block: "nearest" });
  }
  function chiudi() { lista.hidden = true; casella.setAttribute("aria-expanded", "false"); casella.removeAttribute("aria-activedescendant"); }
  function cerca() {
    const testo = casella.value.trim();
    if (!testo) { risposte = []; return chiudi(); }
    risposte = trova(testo);
    lista.replaceChildren(...risposte.map((f, i) => {
      const li = el("li"); li.id = "r" + i; li.setAttribute("role", "option");
      li.innerHTML = svg(f.ico) + "<b></b><small></small>" + freccia; li.querySelector("b").textContent = f.titolo; li.querySelector("small").textContent = f.gruppo;
      li.onmousemove = () => { if (attuale !== i) segna(i); };
      li.onmousedown = e => e.preventDefault();
      li.onclick = () => { chiudi(); vai(f); };
      return li;
    }));
    if (!risposte.length) { const li = el("li", "Non trovo niente con queste parole. Prova con una sola, oppure guarda l’elenco qui sotto.", "niente"); li.setAttribute("role", "presentation"); lista.append(li); }
    lista.hidden = false; casella.setAttribute("aria-expanded", "true");
    segna(risposte.length ? 0 : -1);
  }
  casella.oninput = cerca;
  casella.onfocus = () => { if (casella.value.trim()) cerca(); };
  casella.onblur = chiudi;
  casella.onkeydown = e => {
    if (e.key === "Escape") { if (lista.hidden) casella.value = ""; chiudi(); return; }
    if (lista.hidden && ["ArrowDown", "Enter"].includes(e.key) && casella.value.trim()) { e.preventDefault(); return cerca(); }
    if (lista.hidden || !risposte.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); segna((attuale + (e.key === "ArrowDown" ? 1 : -1) + risposte.length) % risposte.length); }
    if (e.key === "Enter") { e.preventDefault(); const f = risposte[attuale]; chiudi(); vai(f); }
  };
  addEventListener("keydown", e => {
    if (document.querySelector("dialog[open]")) return;
    const scrive = e.target.matches?.("input,textarea,select");
    if ((e.ctrlKey || e.metaKey) && !e.altKey && ["k", "f"].includes(e.key.toLowerCase()) || e.key === "/" && !scrive) { e.preventDefault(); casella.focus(); casella.select(); }
  });
  if (location.hash === "#funzioni") requestAnimationFrame(() => $("funzioni").scrollIntoView());
  else if (!location.hash && matchMedia("(pointer:fine)").matches) casella.focus({ preventScroll: true });
})();
