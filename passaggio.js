// Con un PDF aperto, un'altra voce del menu lo riapre lì, nella stessa scheda.
// Il file lo tiene il programma in memoria (passaggio.py) finché l'altra pagina non lo ritira: non passa tramite URL, appunti o archivi del browser.
(() => {
  "use strict";
  const percorso = p => p === "/unisci" ? "/pagine" : p;
  const qui = percorso(location.pathname);
  const nomi = new Map(Object.entries({
    "/":"Anonimizza", "/leggi":"Leggi", "/modifica":"Modifica", "/moduli":"Moduli",
    "/pagine":"Pagine", "/comprimi":"Comprimi", "/pulisci":"Dati nascosti", "/sblocca":"Sblocca", "/immagini":"Immagini"
  }));
  const risultati = new Map();
  const id = s => document.getElementById(s);
  function elemento(tag, testo) {
    const e = document.createElement(tag);
    if (testo) e.textContent = testo;
    return e;
  }
  window.passaggioPDF = {
    esce:false,                                    // si cambia pagina apposta: il browser non deve chiedere conferma
    reset(){ risultati.clear(); },
    risultato(blob,nome,chiave="ultimo",selezione=null){
      if (!/\.pdf$/i.test(nome)) return;
      risultati.set(chiave, {file:new File([blob],nome,{type:"application/pdf"}),selezione});
    }
  };
  addEventListener("pageshow",()=>{ window.passaggioPDF.esce=false; });

  const stile = elemento("style");
  stile.textContent = [
    "#passaPDF{box-sizing:border-box;width:min(460px,94vw);padding:24px;border:0;border-radius:16px;color:#202040;background:white;box-shadow:0 12px 64px #12123355;font:15px/1.45 'Segoe UI',sans-serif}",
    "#passaPDF::backdrop{background:#12123370}",
    "#passaPDF h2{color:#202040;font-size:21px;margin:0 0 10px}",
    "#passaPDF p{margin:8px 0 15px;overflow-wrap:anywhere}",
    "#passaPDF button,#passaPDF select,#riceviPDF button{display:block;width:100%;margin:7px 0 0;border:1px solid #d5d9e8;border-radius:9px;padding:10px;color:#25264a;background:#f5f6fb;cursor:pointer;font:600 14px 'Segoe UI',sans-serif;white-space:normal}",
    "#passaPDF .principale,#riceviPDF button{background:#ffd460;border-color:#ffd460}",
    "#passaPDF button:hover,#riceviPDF button:hover{filter:brightness(.95)}",
    "#passaPDF button:disabled{opacity:.55;cursor:progress}",
    "#passaPDF [role=alert]{color:#a12716}",
    "#riceviPDF{max-width:640px;margin:12px auto;padding:12px;background:#fff7d9;color:#262547;border-radius:10px;overflow-wrap:anywhere}"
  ].join("\n");
  document.head.append(stile);

  async function crea(url, corpo) {
    const r = await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:corpo});
    if (r.headers.get("Content-Type")?.includes("application/json"))
      throw new Error((await r.json()).errore || "Non è stato possibile creare il PDF.");
    if (!r.ok || !r.headers.get("Content-Type")?.includes("application/pdf"))
      throw new Error("Il risultato non è un PDF.");
    return r.blob();
  }

  const posta = (url,corpo,altro) => fetch(url,{method:"POST",headers:{"X-Anonimizzatore":"1",...altro},body:corpo});
  /** Dove aprire «destinazione» perché trovi il PDF. */
  async function lascia(f,destinazione) {
    const blob=await f.prepara();
    if (!blob.size) throw new Error("PDF vuoto.");
    const r=await (await posta("/passaggio",blob,{"Content-Type":"application/octet-stream","X-Nome":encodeURIComponent(f.nome)})).json();
    if (r.errore) throw new Error(r.errore);
    return destinazione+"#continua-pdf="+r.codice;
  }
  function vai(dove) { window.passaggioPDF.esce=true; location.assign(dove); }

  function sorgenti() {
    if (qui === "/modifica" && doc) return [{
      nome:doc.nome, prepara:async()=>{
        if (salvataggio) throw new Error("Attendi la fine del salvataggio.");
        return (await creaPDF()).blob;
      }
    }];
    if (qui === "/moduli" && doc) return [{
      nome:doc.nome, prepara:()=>crea("/moduli/crea",corpoPDF())
    }];
    if (qui === "/pagine" && pagine.length) {
      const nome = (id("nome-uscita").value.trim() || "pagine").replace(/\.pdf$/i,"")+".pdf";
      return [{nome,prepara:()=>crea("/unisci/crea",JSON.stringify({sequenza:pagine,nome,dividi:false}))}];
    }
    return Array.from(risultati.values())
      .filter(r=>!r.selezione || r.selezione===richiesta())
      .map(({file})=>({nome:file.name, prepara:()=>file}));
  }

  const spiega = e => e instanceof TypeError ? "Passaggio interrotto. Verifica che il programma sia aperto." : e.message;
  function scegli(destinazione, disponibili, guasto="") {
    const d = elemento("dialog");
    d.id = "passaPDF";
    const titolo = elemento("h2","Continua in "+nomi.get(destinazione));
    titolo.id="titoloPassa";
    d.setAttribute("aria-labelledby",titolo.id);
    d.append(titolo);
    const elenco = elemento("select");
    elenco.setAttribute("aria-label","PDF da trasferire");
    disponibili.forEach((f,i)=>elenco.add(new Option((i+1)+". "+f.nome,i)));
    if (disponibili.length>1) d.append(elenco);
    else if (disponibili.length) d.append(elemento("strong",disponibili[0].nome));
    const nota = qui==="/moduli" ? "Passano i campi e i valori iniziali. Le risposte di prova no." :
      qui==="/pagine" ? "Passa un unico PDF con le pagine nell’ordine attuale. Controlla i campi e le formule dopo il riordino." :
      qui==="/" ? "Passa l’ultimo PDF anonimizzato creato. Se hai cambiato le selezioni, ricrealo e verifica il rapporto prima di proseguire." :
      qui==="/pulisci" ? "Puoi scegliere fra le copie prodotte e i PDF risultati già puliti. Verifica gli avvisi di pulizia." :
      qui==="/leggi" ? "Passa il PDF che stai leggendo." :
      qui==="/sblocca" ? "Passa la copia senza password." :
      qui==="/immagini" || qui==="/comprimi" ? "Passa l’ultimo PDF ricevuto o prodotto. Le immagini e gli archivi ZIP restano esclusi." :
      "Passano le modifiche attuali. Annulla riparte da capo.";
    if (disponibili.length) {
      d.append(elemento("p",nota),elemento("p",window.lavoroBozza ? "Si apre in questa scheda. Quando hai finito scarica il PDF." :
        "Si apre in questa scheda, al posto del lavoro che vedi adesso. Per tenerli tutti e due usa una nuova scheda."));
    } else {
      d.append(elemento("p",qui==="/" ? "Crea prima il PDF anonimizzato e verifica il rapporto. Il PDF originale non viene trasferito." :
        "Completa prima la pulizia del PDF."),
        elemento("p","Per non perdere quello che hai fatto qui, apri l’altro strumento in una nuova scheda."));
    }
    const errore = elemento("div");
    errore.setAttribute("role","alert");
    errore.textContent=guasto;
    const continua = elemento("button","Continua con il PDF");
    continua.className="principale";
    const nuova = elemento("button",disponibili.length ? "Continua in una nuova scheda" : "Apri in una nuova scheda");
    if (!disponibili.length) nuova.className="principale";
    const vuota = elemento("button","Apri qui senza documento");
    const annulla = elemento("button","Annulla");
    d.append(errore);
    if (disponibili.length) d.append(continua);
    d.append(nuova,vuota,annulla);
    document.body.append(d);
    d.onclose=()=>d.remove();
    annulla.onclick=()=>d.close();
    vuota.onclick=async()=>{
      // Senza la copia automatica resta la domanda del browser: le modifiche andrebbero perse davvero.
      if (await window.salvaBozza?.()) vai(destinazione);
      else location.assign(destinazione);
    };
    async function passa(scheda) {
      d.oncancel=e=>e.preventDefault();
      for (const e of d.querySelectorAll("button,select")) e.disabled=true;
      try {
        const dove=await lascia(disponibili[Number(elenco.value)],destinazione);
        if (scheda) {
          if (scheda.closed) throw new Error("Passaggio annullato.");
          scheda.location.replace(dove);
        } else {
          await window.salvaBozza?.();             // le modifiche sono già nel PDF che passa; qui si potranno anche riprendere
          vai(dove);
        }
        d.close();
      } catch(e) {
        scheda?.close();
        errore.textContent=spiega(e);
        d.oncancel=null;
        for (const b of d.querySelectorAll("button,select")) b.disabled=false;
      }
    }
    continua.onclick=()=>passa(null);
    nuova.onclick=()=>{
      const scheda=window.open(disponibili.length?"about:blank":destinazione,"_blank");
      if (!scheda) { errore.textContent="Consenti l’apertura di nuove schede per Plico."; return; }
      scheda.opener=null;
      if (!disponibili.length) return d.close();
      scheda.document.title="Preparo il PDF";
      scheda.document.body.textContent="Preparo il PDF per "+nomi.get(destinazione)+"…";
      passa(scheda);
    };
    d.showModal();
  }

  let inViaggio=false;
  /** Qui non c'è niente da perdere: si va subito, senza domande. */
  async function diretto(destinazione,lista) {
    if (inViaggio) return;
    inViaggio=true;
    document.documentElement.style.cursor="progress";
    try { vai(await lascia(lista[0],destinazione)); }
    catch(e) { scegli(destinazione,lista,spiega(e)); }
    finally { inViaggio=false; document.documentElement.style.cursor=""; }
  }

  document.addEventListener("click",e=>{
    const a=e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button!==0 ||
        a.origin!==location.origin || (!a.closest("nav") && a.getAttribute("href")!=="/moduli")) return;
    const dest=percorso(a.pathname);
    if (!nomi.has(dest) && dest!=="/aggiornamenti") return;
    const lista=sorgenti();
    if (!lista.length && !(qui==="/" && lavoro && tipoFile==="pdf") &&
        !(qui==="/pulisci" && id("risultati").childElementCount)) return;
    e.preventDefault();
    if (dest==="/aggiornamenti") {
      window.open(dest,"plico-aggiornamenti");      // sempre la stessa scheda: il lavoro resta qui
      return;
    }
    if (dest===qui || id("passaPDF")) return;
    if (lista.length===1 && (qui==="/leggi" || window.lavoroBozza && !window.lavoroBozza.modificato())) diretto(dest,lista);
    else scegli(dest,lista);
  });

  async function ricevi(codice) {
    history.replaceState(null,"",location.pathname);
    let file;
    try {
      const r=await posta("/passaggio/ritira",JSON.stringify({codice}),{"Content-Type":"application/json"});
      if (r.ok) file=new File([await r.blob()],decodeURIComponent(r.headers.get("X-Nome-File")),{type:"application/pdf"});
    } catch {}
    if (!file) {
      alert("Il PDF non è arrivato fin qui: aprilo di nuovo.");
      return;
    }
    if (qui==="/modifica" || qui==="/moduli") return carica(file);
    if (qui==="/leggi") return leggiPDF.apri(file,{passato:true});
    if (qui==="/pagine") return carica([file]);
    if (qui==="/pulisci" || qui==="/sblocca") return analizza(file);
    if (qui==="/" && pronto) return carica(file);
    if (qui==="/comprimi" || qui==="/immagini")
      window.passaggioPDF.risultato(file,file.name);
    // Compressione e conversione scaricano subito un file. Lascia scegliere le impostazioni.
    const box=elemento("div","Copia temporanea · "+file.name);
    box.id="riceviPDF";
    const usa=elemento("button",qui==="/"?"Analizza quando il modello è pronto":qui==="/comprimi"?"Comprimi questo PDF":"Converti questo PDF in immagini");
    box.append(usa);
    const zona=id(qui==="/immagini"?"zona-pdf":"zona");
    zona.before(box);
    box.scrollIntoView({block:"center"});
    usa.onclick=async()=>{
      if (qui==="/" && !pronto) {usa.textContent="Modello non ancora pronto. Riprova tra poco.";return;}
      usa.disabled=true;
      try {
        if (qui==="/") {await carica(file);box.remove();}
        else if (qui==="/comprimi") await comprimi(file);
        else await convertiElencoPDF([file]);
      } finally {usa.disabled=false;}
    };
  }
  if (location.hash.startsWith("#continua-pdf=")) ricevi(location.hash.slice(14));
})();
