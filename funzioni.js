// L'elenco di tutto quello che Plico sa fare: lo mostra la pagina iniziale e ci cerca dentro.
// In ogni pagina, l'indirizzo «#fai=timbro» porta fino al comando: se serve un PDF aspetta che sia aperto.
(() => {
  "use strict";
  const ICONE = {
    leggi: "M12 6c-2-1.5-5-2-9-2v14c4 0 7 .5 9 2 2-1.5 5-2 9-2V4c-4 0-7 .5-9 2zM12 6v14",
    cerca: "M11 4.5a6.5 6.5 0 1 0 .01 0M16 16l5 5", sostituisci: "M4 8h13M13.5 4.5 17 8l-3.5 3.5M20 16H7M10.5 12.5 7 16l3.5 3.5",
    stampa: "M7 8V3h10v5M7 17H4V8h16v9h-3M7 14h10v7H7z", spunta: "M4 4h16v16H4zM8 12l3 3 5.5-6", stella: "M11 4l1.9 5.1L18 11l-5.1 1.9L11 18l-1.9-5.1L4 11l5.1-1.9zM18.5 16v5M16 18.5h5",
    righe: "M5 6h14M5 10.5h14M5 15h9M5 19.5h6", scansione: "M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 9h8M8 12h8M8 15h5",
    persona: "M12 4a4 4 0 1 0 .01 0M4.5 20c1-4 4-6 7.5-6s6.5 2 7.5 6", info: "M12 3a9 9 0 1 0 .01 0M12 11v6M12 7.5v.1",
    matita: "M4 20l1-5L16 4l4 4L9 19zM13.5 6.5l4 4", testo: "M5 7V4h14v3M12 4v16M9 20h6", immagine: "M4 5h16v14H4zM8.5 8.5a1.5 1.5 0 1 0 .01 0M20 15l-4.5-4.5L7 19",
    evidenzia: "M9 14l-3 3v2h4l2-2M9 14l8-9 3.5 3.5-8.5 8.5M9 14l3 3M3 22h18", cancella: "M8 20H20M5 14l9-10 6 5.5L11 20H8.5L5 16.5z",
    penna: "M3 17c3-8 6-11 8-9s-4 8-2 9 5-6 7-5-1 5 1 5 3-1 4-2", forme: "M4 4h10v9H4zM14.5 9a5.5 5.5 0 1 1-4 9.4",
    freccia: "M5 19 19 5M10 5h9v9", link: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 18.7l1-1",
    timbro: "M5 20h14M6 16.5h12V14a2 2 0 0 0-2-2h-2.2c-.5-1.2.8-2.6.8-4.8a2.6 2.6 0 0 0-5.2 0c0 2.2 1.3 3.6.8 4.8H8a2 2 0 0 0-2 2z",
    qr: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM18 18h2v2h-2zM18 14h2M14 18v2", goccia: "M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11z",
    numeri: "M9 4 7 20M17 4l-2 16M4 9h16M3.5 15h16", confronta: "M3 5h7v14H3zM14 5h7v14h-7zM12 3v18", foglio: "M6 3h8l5 5v13H6zM14 3v5h5", foglioPiu: "M6 3h8l5 5v13H6zM14 3v5h5M12.5 11v6M9.5 14h6",
    unisci: "M8 3h12v14H8zM4 7v13a1 1 0 0 0 1 1h11", riordina: "M4 5h7v6H4zM4 14h7v6H4zM17 5v14M14 8l3-3 3 3M14 16l3 3 3-3", gira: "M20 11a8 8 0 1 0-2 6M20 5v6h-6",
    dividi: "M6 3a3 3 0 1 0 .01 0M6 15a3 3 0 1 0 .01 0M8.5 7.7 20 17M8.5 16.3 20 7", estrai: "M5 3h8l4 4v4M5 3v18h6M14 17h7M18 14l3 3-3 3", ritaglia: "M7 2v15h15M2 7h15v15", cestino: "M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6",
    firma: "M3 18c4-1 7-12 9-12s-3 11 0 11 3-4 5-4 1 3 4 3M3 21h18", sigillo: "M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6zM8.5 11.5l2.5 2.5 4.5-5",
    modulo: "M4 5h16v5H4zM4 14h4v4H4zM11 16h9", calcolo: "M5 3h14v18H5zM8 7h8M8.5 12v.1M12 12v.1M15.5 12v.1M8.5 16v.1M12 16v.1M15.5 16v.1", elenco: "M3 5h18v14H3zM3 10h18M9 5v14",
    word: "M6 3h8l5 5v13H6zM14 3v5h5M9 12l1.2 5 1.8-4 1.8 4 1.2-5", griglia: "M4 4h16v16H4zM4 9.5h16M4 15h16M10 4v16", diapositive: "M3 4h18v12H3zM12 16v4M8 20h8M10 7.5v5l4-2.5z", mondo: "M12 3a9 9 0 1 0 .01 0M3 12h18M12 3c-5 5-5 13 0 18 5-5 5-13 0-18", archivio: "M4 4h16v5H4zM5.5 9v11h13V9M10 13h4",
    occhioChiuso: "M3 3l18 18M10.5 5.1A10 10 0 0 1 12 5c6 0 10 7 10 7a17 17 0 0 1-3 3.7M6.5 6.7A16 16 0 0 0 2 12s4 7 10 7a9.6 9.6 0 0 0 5-1.5M9.9 9.9a3 3 0 0 0 4.2 4.2",
    pulisci: "M14 10l7-7M10 8l6 6M9.5 9C7 9.5 5.5 12 3 13c1 4 4 7 8 8 1-2.5 3.5-4 4-6.5z", lucchetto: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3", aperto: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 7.7-1.5M12 14v3",
    comprimi: "M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7", aggiorna: "M20 11A8 8 0 0 0 6 6L4 8M4 4v4h4M4 13a8 8 0 0 0 14 5l2-2M20 20v-4h-4", guida: "M4 5a2 2 0 0 1 2-2h14v15H6a2 2 0 0 0-2 2zM4 20a2 2 0 0 0 2 1h14v-3"
  };
  const svg = n => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONE[n]}"/></svg>`;

  // Un comando si puo': premere («premi»), oppure solo indicare («mostra») quando farlo partire da solo sarebbe una sorpresa.
  // «menu» si apre prima. «dopo» e' il consiglio che compare; «senno» quello per i PDF in cui il comando non c'e'. «vuoto»: non serve un file.
  const GRUPPI = [
    ["Leggere", "/leggi", [
      ["leggi", "Leggi un PDF", "leggi", "aprire vedere sfogliare visualizzare lettore documento", {}],
      ["cerca", "Cerca una parola", "cerca", "trova trovare ricerca testo", { premi: "#cerca", dopo: "Scrivi la parola da cercare." }],
      ["compila", "Compila un modulo", "spunta", "riempire scrivere campi caselle domanda iscrizione formulario", { premi: "#apriCompila", senno: "In questo PDF non ci sono campi da compilare. Per scriverci sopra usa Modifica, per aggiungere i campi usa Moduli." }],
      ["assistente", "Riassumi o fai domande", "stella", "riassunto riassumere chiedere spiegare assistente intelligenza artificiale ia ai scadenze", { premi: "#apriAssistente" }],
      ["comoda", "Lettura comoda", "righe", "ingrandire caratteri grandi solo testo", { premi: "#comoda" }],
      ["stampa", "Stampa", "stampa", "stampante stampare carta", { mostra: "#stampa" }],
      ["firme", "Controlla le firme digitali", "sigillo", "verificare firma identita certificato valida p7m firmato aruba", { premi: "#firme", senno: "Questo PDF non ha firme digitali." }],
      ["senzafirma", "Togli la busta a un .p7m", "foglio", "p7m originale estrarre salvare senza firma digitale", { mostra: "#senzaFirma", senno: "Serve un file firmato .p7m: questo è già un PDF normale." }],
      ["controlla", "Controlla per stampa e accessibilità", "spunta", "tipografia accessibilita accessibile controllo colori quadricromia font", { premi: "#apriControlla" }]]],
    ["Modificare", "/modifica", [
      ["scrivi", "Correggi o aggiungi testo", "testo", "scrivere cambiare parole errore modificare riga paragrafo font carattere colore", { premi: '#barra [data-modo="testo"]', dopo: "Fai clic su una scritta per correggerla, o in un punto vuoto per scrivere." }],
      ["sostituisci", "Trova e sostituisci", "sostituisci", "cambiare tutte parole nome", { premi: () => apriCerca(true), dopo: "Scrivi la parola da cercare e quella nuova." }],
      ["immagine", "Aggiungi un’immagine", "immagine", "foto logo inserire figura disegno mettere", { mostra: "#btnImmagine" }],
      ["evidenzia", "Evidenzia e sottolinea", "evidenzia", "evidenziare sottolineare barrare giallo segnare", { premi: "#btnSegna" }],
      ["cancella", "Cancella una parte", "cancella", "cancellare eliminare togliere coprire bianchetto gomma censurare", { premi: '#barra [data-modo="cancella"]', dopo: "Trascina un riquadro su quello che vuoi togliere." }],
      ["penna", "Disegna a mano", "penna", "penna disegnare disegno scarabocchio annotare", { premi: '#menuAltro [data-modo="penna"]', dopo: "Disegna sulla pagina tenendo premuto." }],
      ["forme", "Frecce, linee e riquadri", "forme", "freccia linea rettangolo cerchio ellisse forma quadrato", { menu: "#btnAltro", mostra: '#menuAltro [data-modo="freccia"]' }],
      ["timbro", "Timbro", "timbro", "timbrare approvato pagato bozza urgente data", { premi: "#btnTimbro" }],
      ["qr", "QR code", "qr", "codice qrcode barre wifi contatto", { premi: "#btnQr" }],
      ["link", "Link", "link", "collegamento sito internet indirizzo web", { premi: '#menuAltro [data-modo="link"]', dopo: "Trascina un riquadro sul punto da rendere cliccabile." }],
      ["filigrana", "Filigrana", "goccia", "sfondo scritta trasparente bozza copia logo", { premi: "#btnFiligrana" }],
      ["numeri", "Numeri di pagina", "numeri", "numerare numerazione pagina", { premi: "#btnNumeri" }],
      ["confronta", "Confronta prima e dopo", "confronta", "differenze modifiche confronto versioni", { premi: "#btnConfronta" }],
      ["ocr", "Leggi il testo di una scansione", "scansione", "ocr riconoscere testo scansioni scanner ricercabile foto", { mostra: "#btnLeggi", senno: "In questo PDF il testo si legge già: non serve riconoscerlo." }],
      ["proprieta", "Titolo e autore", "info", "proprieta metadati titolo autore parole chiave", { premi: "#btnProprieta" }],
      ["bianco", "Crea un PDF nuovo", "foglioPiu", "nuovo vuoto creare pagina bianca foglio a4", { premi: "#nuovoBianco", vuoto: 1 }]]],
    ["Pagine", "/pagine", [
      ["unisci", "Unisci più file", "unisci", "unire mettere insieme fondere attaccare combinare merge", { dopo: "Aggiungi gli altri file: poi li metti in ordine e salvi un PDF solo." }],
      ["riordina", "Cambia l’ordine delle pagine", "riordina", "riordinare spostare ordine sequenza", { dopo: "Trascina le pagine nell’ordine che vuoi." }],
      ["ruota", "Ruota le pagine", "gira", "girare storto capovolto orizzontale verticale raddrizzare", { dopo: "Premi ↻ sotto a una pagina per girarla di un quarto." }],
      ["togli", "Elimina pagine", "cestino", "togliere cancellare eliminare pagina", { dopo: "Premi ✕ sotto alle pagine che non ti servono." }],
      ["dividi", "Dividi in tanti PDF", "dividi", "dividere separare spezzare una pagina per file", { mostra: "#dividi" }],
      ["estrai", "Estrai alcune pagine", "estrai", "estrarre prendere separare salvare solo", { dove: "/modifica", premi: "#btnEstrai" }],
      ["ritaglia", "Ritaglia i bordi", "ritaglia", "ritagliare tagliare margini bordi dimensione", { dove: "/modifica", premi: '#menuAltro [data-modo="ritaglia"]' }]]],
    ["Moduli e firme", "/moduli", [
      ["moduli", "Prepara un modulo da compilare", "modulo", "creare campi caselle formulario compilabile checkbox tendina", { dopo: "I campi trovati sono già sulla pagina: controllali, aggiungi quelli che mancano e salva." }],
      ["trovacampi", "Trova i campi da solo", "cerca", "riconoscere automatico campi righe puntini", { mostra: "#trova", senno: "I campi che ho trovato sono già tutti sulla pagina." }],
      ["calcoli", "Campi che fanno i conti", "calcolo", "calcolo calcoli somma totale formula iva prezzo automatico", { dopo: "Seleziona il campo del risultato: il calcolo si sceglie nel pannello Proprietà." }],
      ["dacompilare", "Compila da un elenco Excel", "elenco", "excel elenco massa tanti nomi attestati unione stampa", { premi: "#btnElenco" }],
      ["firma", "Metti la tua firma", "firma", "firmare autografa scritta a mano disegnare", { dove: "/modifica", premi: "#btnFirma" }],
      ["firmadigitale", "Campo per la firma digitale", "sigillo", "certificato digitale firmare campo", { premi: "#btnFirma", mostra: '[data-firma="digitale"]' }]]],
    ["Convertire", "/modifica", [
      ["word", "Da PDF a Word", "word", "docx convertire trasformare esportare modificabile", { menu: "#btnEsporta", mostra: '[data-formato="docx"]' }],
      ["excel", "Da PDF a Excel", "griglia", "xlsx tabella convertire esportare foglio calcolo", { menu: "#btnEsporta", mostra: '[data-formato="xlsx"]' }],
      ["powerpoint", "Da PDF a PowerPoint", "diapositive", "pptx presentazione diapositive convertire esportare slide", { menu: "#btnEsporta", mostra: '[data-formato="pptx"]' }],
      ["web", "Da PDF a pagina web o testo", "mondo", "html txt testo semplice convertire esportare", { menu: "#btnEsporta", mostra: '[data-formato="web"]' }],
      ["pdfa", "PDF/A per archivi e uffici", "archivio", "pdfa archiviazione archivio conservazione uffici", { menu: "#btnEsporta", mostra: '[data-formato="pdfa"]' }],
      ["inimmagini", "Da PDF a immagini", "immagine", "jpg png jpeg convertire foto figura", { dove: "/immagini", premi: ".direzione button:nth-child(2)", vuoto: 1 }],
      ["dafoto", "Dalle foto a un PDF", "foglioPiu", "jpg png jpeg scansionare raddrizzare fotografia immagini creare telefono", { dove: "/immagini", premi: ".direzione button:nth-child(1)", vuoto: 1 }]]],
    ["Privacy e password", "/anonimizza", [
      ["anonimizza", "Anonimizza", "occhioChiuso", "privacy oscurare coprire nascondere nomi dati personali gdpr censurare", { vuoto: 1 }],
      ["pulisci", "Togli i dati nascosti", "pulisci", "metadati autore commenti revisioni allegati pulire", { dove: "/pulisci", vuoto: 1 }],
      ["password", "Metti una password", "lucchetto", "proteggere protezione cifrare chiudere bloccare stampa copia permessi", { dove: "/modifica", premi: "#btnProteggi" }],
      ["sblocca", "Togli password e blocchi", "aperto", "sbloccare sblocco protetto rimuovere permessi stampa copia", { dove: "/sblocca", vuoto: 1 }],
      ["comprimi", "Comprimi", "comprimi", "ridurre rimpicciolire leggero peso dimensione email allegato pesante", { dove: "/comprimi", vuoto: 1 }]]],
    ["Programma", "", [
      ["aggiornamenti", "Aggiornamenti", "aggiorna", "aggiornare versione nuova", { dove: "/aggiornamenti", vuoto: 1 }],
      ["chiave", "Collega l’assistente", "stella", "chiave api gemini openrouter modello assistente impostazioni", { qui: "assistente" }],
      ["guida", "Guida", "guida", "aiuto istruzioni manuale come si fa", { qui: "guida" }]]]
  ].map(([nome, dove, voci]) => ({ nome, voci: voci.map(([id, titolo, ico, parole, come]) => ({ id, titolo, ico, parole, dove, gruppo: nome, ...come })) }));
  const tutte = GRUPPI.flatMap(g => g.voci);

  // ------------------------------------------------------------ la ricerca
  const piana = s => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, " ").trim();
  const VUOTE = new Set("a ad al alla alle ai agli il lo la le i gli l un uno una di del della dei delle da dal dalla in nel nella su sul sulla con per e o che mi si come voglio vorrei devo posso fare pdf file documento".split(" "));
  const indice = tutte.map(f => ({ f, titolo: piana(f.titolo).split(" "), parole: piana(f.parole + " " + f.gruppo).split(" ") }));
  /** Quanto differiscono due parole: una lettera sbagliata, in piu', in meno o due scambiate valgono 1. */
  function distanza(a, b) {
    if (Math.abs(a.length - b.length) > 1) return 9;
    let i = 0; while (i < a.length && a[i] === b[i]) i++;
    let x = a.length, y = b.length; while (x > i && y > i && a[x - 1] === b[y - 1]) { x--; y--; }
    return x - i <= 1 && y - i <= 1 || x - i === 2 && y - i === 2 && a[i] === b[i + 1] && a[i + 1] === b[i] ? 1 : 9;
  }
  const simile = (p, q) => q.startsWith(p) ? (p === q ? 3 : 2) : p.length > 4 && q.startsWith(p.slice(0, -1)) ? 1.5 : p.length > 3 && distanza(p, q.slice(0, Math.max(p.length, Math.min(q.length, p.length + 1)))) === 1 ? 1 : 0;
  function trova(testo) {
    let chieste = piana(testo).split(" ").filter(Boolean);
    const utili = chieste.filter((p, i) => !VUOTE.has(p) || i === chieste.length - 1 && chieste.length === 1);
    if (utili.length) chieste = utili; else return [];
    const voti = indice.map(({ f, titolo, parole }, n) => {
      let voto = 0, trovate = 0;
      for (const p of chieste) {
        const v = Math.max(...titolo.map((q, i) => simile(p, q) * (i ? 2 : 2.5)), ...parole.map(q => simile(p, q)));
        if (v) trovate++;
        voto += v;
      }
      return { f, n, trovate, voto };
    }).filter(v => v.trovate);
    const max = Math.max(...voti.map(v => v.trovate));
    return voti.filter(v => v.trovate === max).sort((a, b) => b.voto - a.voto || a.n - b.n).slice(0, 7).map(v => v.f);
  }
  window.funzioniPlico = { gruppi: GRUPPI, tutte, trova, svg, per: id => tutte.find(f => f.id === id) };

  // ------------------------------------------------------------ all'arrivo: fino al comando
  const voluta = window.funzioniPlico.per(new URLSearchParams(location.hash.slice(1)).get("fai"));
  if (!voluta || voluta.dove !== location.pathname) return;
  if (!location.hash.includes("continua-pdf=")) history.replaceState(null, "", location.pathname);
  const q = s => document.querySelector(s);
  const visibile = e => e && !e.disabled && e.checkVisibility();
  let nota = null, tempo = 0;
  function consiglia(testo, resta) {
    clearTimeout(tempo); nota?.remove(); nota = null;
    if (!testo) return;
    nota = document.createElement("div"); nota.id = "consiglio"; nota.setAttribute("role", "status");
    nota.innerHTML = `${svg(voluta.ico)}<p><b></b><span></span></p><button type="button" aria-label="Chiudi il consiglio"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>`;
    nota.querySelector("b").textContent = voluta.titolo; nota.querySelector("span").textContent = testo;
    nota.querySelector("button").onclick = () => consiglia("");
    document.body.append(nota);
    if (!resta) tempo = setTimeout(consiglia, 12000, "");
  }
  function indica(e) {
    e.scrollIntoView({ block: "nearest", inline: "nearest" }); e.focus({ preventScroll: true });
    e.classList.remove("indicato"); void e.offsetWidth; e.classList.add("indicato");
    e.addEventListener("animationend", () => e.classList.remove("indicato"), { once: true });
  }
  const aperto = () => ({ "/leggi": () => window.leggiPDF?.stato().doc, "/pagine": () => pagine.length })[location.pathname]?.() ??
    (typeof doc !== "undefined" && doc && document.body.classList.contains("editor"));
  const pausa = ms => new Promise(r => setTimeout(r, ms));
  async function arriva() {
    if (document.readyState !== "complete") await new Promise(r => addEventListener("load", r, { once: true }));
    if (!voluta.vuoto) {
      const inArrivo = location.hash.includes("continua-pdf=");
      for (let n = 0; !aperto(); n++) {
        if (!nota && n > (inArrivo ? 40 : 0)) consiglia("Apri un PDF: poi ti porto io al comando.", true);
        await pausa(150);
      }
      consiglia("");
      await pausa(450);                                            // la pagina sistema ancora barra, firme e campi
    }
    const comando = typeof voluta.premi === "string" ? q(voluta.premi) : null, meta = voluta.mostra && q(voluta.mostra);
    if (voluta.senno && !(comando ? !comando.hidden && !comando.disabled : visibile(meta))) return consiglia(voluta.senno);
    if (voluta.menu) q(voluta.menu).click();
    if (typeof voluta.premi === "function") voluta.premi();
    else if (comando?.matches("input")) comando.focus();
    else comando?.click();
    if (meta) { await pausa(60); if (visibile(meta)) indica(meta); }
    if (voluta.dopo) consiglia(voluta.dopo);
  }
  arriva();
})();
