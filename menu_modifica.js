// «Modifica PDF»: che cosa c'e' nel menu del tasto destro, a seconda di che cosa c'e' sotto il mouse. Il menu e' in tasto_destro.js.
"use strict";

document.querySelectorAll("[data-ico]").forEach(b=>b.insertAdjacentHTML("afterbegin",disegnoIcona(b.dataset.ico)));
function menuSotto(b,voci){const r=b.getBoundingClientRect();finisciScrittura();apriMenu({preventDefault(){},clientX:r.left,clientY:r.bottom+4},voci)}

const vociModifica=(dove,niente)=>({righe:[["taglia","Taglia",taglia,"Ctrl+X",niente],["copia","Copia",copia,"Ctrl+C",niente],["incolla","Incolla",()=>incollaDalMenu(dove),"Ctrl+V"],
  ["duplica","Duplica",duplica,"Ctrl+D",niente],["cestino","Elimina",elimina,"Canc"]]});
function vociDisponi(c){                           // ruotare, mettere in ordine, allineare: per un oggetto o per il gruppo
  const uno=c?siGira(c)&&!bloccata(c):![...gruppo.values()].every(gruppoFisso),fermi=c?bloccata(c):[...gruppo.values()].every(fermo),tanti=c?1:[...gruppo.values()].filter(o=>!fermo(o)).length;
  const allinea=x=>()=>{if(c)prendiGruppo(tutti(c.pagina).filter(o=>o.k==="ogg"&&o.i===c.uid));allineaGruppo(x)},misura=k=>()=>{if(c)prendiGruppo(tutti(c.pagina).filter(o=>o.k==="ogg"&&o.i===c.uid));ridimensionaGruppo(k)};
  return [
    immagineScelta()&&["immagine","Sostituisci l’immagine…",chiediSostituta],
    uno&&["davanti","Ordine",[["davanti","Porta in primo piano",()=>piano(1)],["dietro","Porta in fondo",()=>piano(-1)]]],
    uno&&["destra","Ruota",[["destra","A destra",()=>ruota(90)],["sinistra","A sinistra",()=>ruota(-90)],["ripeti","Sottosopra",()=>ruota(180)]]],
    !fermi&&["grande","Misura",[["grande","Ingrandisci",misura(1.1111)],["piccolo","Riduci",misura(.9)],["piu","Raddoppia",misura(2)],["piccolo","Dimezza",misura(.5)]]],
    !fermi&&["allinea_s",tanti>1?"Allinea fra loro":"Allinea al foglio",[["allinea_s","A sinistra",allinea("s")],["allinea_c","Al centro",allinea("c")],["allinea_d","A destra",allinea("d")],null,
      ["allinea_a","In alto",allinea("a")],["allinea_m","A metà altezza",allinea("m")],["allinea_b","In basso",allinea("b")],
      ...tanti>2?[null,["spazi","Spazi uguali in orizzontale",()=>distribuisci(0)],["spaziV","Spazi uguali in verticale",()=>distribuisci(1)]]:[]]]];
}
const vociScelta=(n,x,y)=>[...vociLink(n,x,y),null,testoScelto()&&["righe","Copia solo il testo",copiaTesto],["tutte","Scegli tutto nella pagina",()=>scegliTutto(n),"Ctrl+A"]];
function vociGruppo(n,x,y){return [vociModifica({n,x,y}),null,...vociDisponi(),...vociScelta(n,x,y),["deseleziona","Deseleziona",()=>scegli(null),"Esc"]]}
function vociOggetto(c,n,x,y,sola){
  const T=c.tipo,testo=T==="riga"||T==="testo"||T==="paragrafo",fermo=bloccata(c)||!!c.altro;
  return [vociModifica({n,x,y},fermo),null,
    testo&&["matita",T==="paragrafo"?"Modifica il paragrafo":"Modifica il testo",()=>scrivi(c),"Invio"],
    sola!==undefined&&["testo","Modifica solo questa riga",()=>{scegli(null);oggetti=oggetti.filter(x=>x!==c);scrivi(prendi(n,"riga",sola))}],
    T==="riga"&&["righe","Fai andare a capo",()=>$("t_paragrafo").onclick()],
    testo&&["grassetto",c.grassetto?"Togli il grassetto":"Grassetto",()=>$("t_grassetto").onclick()],
    testo&&["corsivo",c.corsivo?"Togli il corsivo":"Corsivo",()=>$("t_corsivo").onclick()],
    T==="immagine"&&!c.timbro&&["gomma",$("i_sfondo").checked?"Rimetti lo sfondo":"Togli lo sfondo bianco",()=>$("i_sfondo").click()],
    T==="immagine"&&[c.timbro?"timbro":"immagine",c.timbro?"Cambia il timbro…":"Cambia immagine…",()=>$("i_cambia").onclick()],null,
    ...vociDisponi(c),
    (T==="testo"||T==="immagine")&&ordine.length>1&&["livelli",c.ripeti==="tutte"?"Solo in questa pagina":"Ripeti su tutte le pagine",()=>{$("o_ripeti").value=c.ripeti==="tutte"?"":"tutte";$("o_ripeti").onchange()}],
    ...vociScelta(n,x,y),
    (T==="riga"||T==="figura"||T==="paragrafo"||c.originale!=null)&&cambiato(c)&&["ripristina","Torna all’originale",()=>$("p_originale").onclick()]];
}
function vociFoglio(e,pag,n,x,y){
  const P=doc.pagine[n],R=pag.getBoundingClientRect(),qui={clientX:e.clientX,clientY:e.clientY};
  const punto=v=>[Math.max(0,Math.min(P.w,(v.clientX-R.left)/scala)),Math.max(0,Math.min(P.h,(v.clientY-R.top)/scala))];
  const inizia=(m)=>()=>{impostaModo(m);disegnaNuovo(qui,pag,n,punto,x,y);dispatchEvent(new MouseEvent("mouseup",qui))},sfondo=tutti(n).findLast(o=>o.che>=10);
  return [
    {righe:[["incolla","Incolla",()=>incollaDalMenu({n,x,y,evento:qui}),"Ctrl+V"],["tutte","Scegli tutto",()=>scegliTutto(n),"Ctrl+A",!tutti(n).some(o=>!(o.che>=10))],
      ["annulla","Annulla",()=>$("annulla").onclick(),"Ctrl+Z",$("annulla").disabled],["ripeti","Ripeti",()=>$("ripristina").onclick(),"Ctrl+Y",$("ripristina").disabled]]},null,
    ["testo","Scrivi qui",inizia("testo")],
    ["immagine","Metti un’immagine qui…",()=>{destinazione="nuova";puntoImmagine=qui;$("fileImmagine").click()}],
    ["nota","Metti una nota qui",inizia("nota")],
    ["piu","Aggiungi",[["firma","Firma…",()=>$("btnFirma").onclick()],["timbro","Timbro…",()=>nuovoTimbro(qui)],["qr","QR code…",()=>nuovoQr(qui)],null,["freccia","Freccia",()=>impostaModo("freccia")],["linea","Linea",()=>impostaModo("linea")],
      ["riquadro","Riquadro",()=>impostaModo("riquadro")],["ellisse","Ellisse",()=>impostaModo("ellisse")],["penna","Evidenziatore",()=>impostaModo("evidenzia")],["link","Link",()=>impostaModo("link")],null,
      ["goccia","Filigrana…",()=>$("btnFiligrana").onclick()],["testo","Numeri di pagina",()=>$("btnNumeri").onclick()]]],
    ...vociLink(n,x,y),null,
    P.daLeggere?["lente","Leggi il testo della scansione",rendiRicercabile]:["lente","Seleziona il testo",()=>impostaModo("lente")],
    sfondo&&["livelli","Scegli lo sfondo",()=>prendiGruppo([sfondo])],
    ["cerca","Cerca",[["cerca","Cerca nel PDF…",()=>apriCerca(),"Ctrl+F"],["matita","Trova e sostituisci…",()=>apriCerca(true),"Ctrl+H"]]],
    ["pagina","Pagina",[
      ["destra","Gira a destra",()=>giraPagine([n],90)],["sinistra","Gira a sinistra",()=>giraPagine([n],-90)],["ritaglia","Ritaglia…",()=>{impostaModo("ritaglia");passaTaglio(n)}],null,
      ["duplica","Duplica",()=>duplicaPagine([n])],["bianca","Pagina bianca dopo questa",()=>paginaBianca(n)],["pdf","Pagine di un altro PDF…",()=>scegliAltroPDF(n)],["estrai","Estrai…",()=>apriEstrai([n])],null,
      ["cestino","Elimina",()=>eliminaPagine([n]),"",ordine.length<2]]],null,
    ["zoom","Adatta alla larghezza",()=>{$("zoom").value="larghezza";misura()},"Ctrl+0"],
    ["stampa","Stampa…",stampa,"Ctrl+P"],
    ["scarica","Salva PDF",()=>$("crea").onclick(),"Ctrl+S"]];
}
menuD.addEventListener("toggle",e=>{               // chiuso il menu senza scegliere, si continua a scrivere
  if(e.newState==="closed"&&scrivendo&&document.activeElement===document.body)area.querySelector(".penna")?.focus({preventScroll:true});
});
area.addEventListener("contextmenu",e=>{
  const t=e.target.closest(".penna");
  if(t){                                             // si sta scrivendo: valgono le lettere, non l'oggetto
    const stile=k=>()=>$("t_"+k).onclick();
    menuTesto(e,t,x=>avviso("avviso",x),[null,["grassetto","Grassetto",stile("grassetto")],["corsivo","Corsivo",stile("corsivo")],null,["spunta","Finisci di scrivere",()=>finisciScrittura(),"Esc"]]);return;
  }
  const pag=e.target.closest(".pagina");if(!pag)return;
  finisciScrittura();if(modo==="lente"){menuLente(e,+pag.dataset.n);return}if(modo&&modo!=="seleziona")impostaModo(null);
  const n=+pag.dataset.n,P=doc.pagine[n],R=pag.getBoundingClientRect();sottoMano(null);
  const x=(e.clientX-R.left)/scala,y=(e.clientY-R.top)/scala;
  const dentro=[...gruppo.values()].some(({n:p,r})=>p===n&&x>=r[0]-4&&x<=r[2]+4&&y>=r[1]-4&&y<=r[3]+4)||nelTelaio(e,n,x,y);
  const uno=dentro?null:modo==="seleziona"?sotto(n,x,y,false,true):e.target.closest(".ogg,.zona")?null:sotto(n,x,y,true,false);
  if(uno)prendiGruppo([uno]);
  if(dentro||uno){apriMenu(e,vociGruppo(n,x,y));return}
  // finire di scrivere ridisegna la pagina: cerco di nuovo cosa c'e' sotto il mouse
  const cima=document.elementFromPoint(e.clientX,e.clientY),og=cima?.closest(".ogg"),zona=cima?.closest(".zona");
  let c=og?trova(+og.dataset.uid):null;
  const sola=(c?.tipo==="paragrafo"&&c.par!==null&&!cambiato(c)?paragrafoVero(c):zona?.dataset.tipo==="paragrafo"?P.paragrafi[+zona.dataset.i]:null)?.indici.find(i=>{const r=rettR(n,i);return x>=r[0]-2&&x<=r[2]+2&&y>=r[1]&&y<=r[3]});
  if(!c&&zona)c=prendi(n,zona.dataset.tipo,+zona.dataset.i);
  if(c){scegli(c.uid);apriMenu(e,vociOggetto(c,n,x,y,sola));return}
  scegli(null);apriMenu(e,vociFoglio(e,pag,n,x,y));
});
