// «Modifica PDF»: Taglia, Copia, Incolla e Duplica, per oggetti e pagine. Gli oggetti restano in memoria (e nelle altre schede aperte) cosi'
// come sono; negli appunti di Windows va il testo, o un'immagine, per gli altri programmi. Il lato server e' in pezzi.py.
"use strict";

let appunti=null;                                  // {doc, n, r, voci, testo, immagini, tagliato, volte, scritto, foto}
const uniti=v=>[Math.min(...v.map(r=>r[0])),Math.min(...v.map(r=>r[1])),Math.max(...v.map(r=>r[2])),Math.max(...v.map(r=>r[3]))];
const nonVuoto=r=>{const [a,b,c,d]=r,x=Math.max(0,1-(c-a))/2,y=Math.max(0,1-(d-b))/2;return [a-x,b-y,c+x,d+y]};      // anche una linea ha un'altezza

// ------------------------------------------------------------ che cosa si copia
const unPezzo=(da,vista,rect,resto)=>({tipo:"pezzo",pagina:da,da,codici:[],figure:[],mossi:{},vista:nonVuoto(vista),rect:nonVuoto(rect),...resto});
function testoIntatto(c){                          // spostato si', riscritto no: [righe del PDF, dx, dy]
  if(c.giro)return null;
  const P=doc.pagine[c.pagina],par=c.tipo==="paragrafo",o=par?P.paragrafi[c.par]:originale(c);if(!o)return null;
  const uguale=par?c.testo===o.testo&&c.dim===o.dim&&Math.abs(c.x1-c.x0-o.x1+o.x0)<.5&&JSON.stringify(c.stili)===JSON.stringify(o.stili):CAMPI_RIGA.every(k=>["x","base"].includes(k)||JSON.stringify(c[k])===JSON.stringify(o[k]));
  return uguale?[par?o.indici:[c.indice],(par?c.x0-o.x0:c.x-o.x),c.base-o.base]:null;
}
function testoComEra(c,sempre){                    // la scritta con le sue lettere. Di solito e' meglio un testo da riscrivere, ma non se cambierebbe aspetto
  const t=testoIntatto(c);if(!t)return null;
  const [righe,dx,dy]=t,P=doc.pagine[c.pagina],fisse=disegni.get(doc.id+":"+c.pagina)?.fisse;if(!fisse||righe.some(i=>fisse.has(i)))return null;
  const aspetto=s=>[s.font,s.dim,s.colore,!!s.grassetto,!!s.corsivo].join(),misto=c.tipo==="paragrafo"&&new Set(c.stili.map(aspetto)).size>1;
  if(!sempre&&!misto&&!c.capo&&righe.every(i=>P.righe[i].originale?.presente!==false))return null;
  const r=uniti(righe.map(i=>P.righe[i].rect));return unPezzo(c.pagina,r,r.map((v,i)=>v+(i%2?dy:dx)),{codici:righe.map(i=>"r"+i)});
}
function daCopiare(){
  finisciScrittura();
  const c=scelte1(),cose=gruppo.size?[...gruppo.values()]:c?[{n:c.pagina,k:"ogg",i:c.uid,r:ingombro(c)}]:[],voci=[],ferme=[],testo=testoScelto(),scritte=[];
  const posti=new Map;for(const n of new Set(cose.map(o=>o.n)))tutti(n).forEach((o,i)=>posti.set(chiave(o),i));
  for(const o of cose.toSorted((a,b)=>(posti.get(chiave(a))??0)-(posti.get(chiave(b))??0))){
    if(o.k==="dis"){
      if(gruppoFisso(o)){ferme.push(o);continue}
      const v=voci.find(v=>v.dis&&v.n===o.n)||voci[voci.push({n:o.n,dis:{codici:[],mossi:{}},rr:[]})-1],m=mossiDi(o.n)[o.i];
      v.dis.codici.push(o.i);if(m)v.dis.mossi[o.i]=[...m];v.rr.push(o.r);continue;
    }
    let vera=trova(o.i);if(o.k!=="ogg"){const prima=[...oggetti],n=prossimo;vera=prendi(o.n,o.k,o.i);oggetti=prima;prossimo=n}      // solo per leggerla
    if(!vera||vera.altro||bloccata(vera)){ferme.push(o);continue}
    const riga=vera.tipo==="riga"||vera.tipo==="paragrafo",intero=riga?testoComEra(vera,true):null,x=riga&&testoComEra(vera)||copiaDi(vera);
    if(riga||vera.tipo==="testo")scritte.push(vera);
    delete x.uid;if(x.ripeti)x.ripeti="";voci.push({n:o.n,o:x,intero,vista:vera.tipo==="figura"?originale(vera).rect:null,rr:[ingombro(x)]});
  }
  if(!voci.length)return {ferme};
  const immagini_={};for(const v of voci)if(v.o?.immagine)immagini_[v.o.immagine]={...immagini[v.o.immagine],altra:null};
  return {doc:doc.id,n:voci[0].n,r:uniti(voci.flatMap(v=>v.rr)),voci,testo,immagini:immagini_,scritte:scritte.length===voci.length?scritte.map(c=>({testo:c.testo,font:c.font,dim:c.dim,colore:c.colore,grassetto:c.grassetto,corsivo:c.corsivo})):null,ferme};
}
function avvisoFerme(q,cosa){
  avviso("avviso",q.length===1?`Un oggetto non si può ${cosa}: è una nota, un link o un segno sul testo.`:`${q.length} oggetti non si possono ${cosa}: sono note, link o segni sul testo.`);
}
function mettiNegliAppunti(tagliato){
  const a=daCopiare();if(!a.voci){if(a.ferme.length)avvisoFerme(a.ferme,"copiare");return null}
  appunti=Object.assign(a,{tagliato,volte:{},scritto:false});appunti.pronti=versoAltri(appunti);bottoni();return a;
}
const quantiOggetti=a=>a.voci.reduce((s,v)=>s+(v.dis?v.dis.codici.length:1),0);
function copia(){
  const a=mettiNegliAppunti(false);if(!a)return;const q=quantiOggetti(a);
  if(a.ferme.length)avvisoFerme(a.ferme,"copiare");else avviso("ok",(q===1?"✅ Copiato.":`✅ ${q} oggetti copiati.`)+" Incolla con Ctrl + V: anche in un’altra pagina o in un altro programma.");
}
function taglia(){
  const a=mettiNegliAppunti(true);if(!a)return;const q=quantiOggetti(a);
  for(const o of a.ferme)gruppo.delete(chiave(o));      // quello che non si puo' incollare resta dov'e'
  elimina();if(a.ferme.length)avvisoFerme(a.ferme,"tagliare");else avviso("ok",(q===1?"✂ Tagliato.":`✂ ${q} oggetti tagliati.`)+" Vai dove vuoi, anche in un’altra pagina, e premi Ctrl + V.");
}

// ------------------------------------------------------------ incollare
function comeOggetto(v,n,stesso){                  // la voce degli appunti, pronta per la pagina n
  if(v.dis)return unPezzo(v.n,uniti(v.rr),uniti(v.rr),structuredClone(v.dis));
  if(v.o.tipo==="figura"&&!(stesso&&v.n===n)){const {rect,giro,dietro,sopra,indice}=v.o;return unPezzo(v.n,v.vista,rect,{figure:[indice],...(giro?{giro}:{}),...(dietro?{dietro}:{}),...(sopra?{sopra}:{})})}
  return structuredClone(v.o);
}
function posaVoci(a,n,dx,dy){                      // n nullo: ognuna nella sua pagina. Restituisce quello che ha messo
  const nuove=new Set;
  for(const v of a.voci){
    const qui=n??v.n;
    if(v.dis&&qui===v.n){                          // stessa pagina: sono altre copie degli stessi disegni, una per una
      const d=disegniDi(qui);
      for(const k of v.dis.codici){
        const base=originaleDi(k),m=v.dis.mossi[k];let i=1;while(d.mossi[base+"."+i])i++;
        scriviMossa(d,base+"."+i,perM(mossaDi(m),[1,0,0,1,dx,dy]),pianoDi(m));nuove.add(chiave({n:qui,k:"dis",i:base+"."+i}));
      }
      continue;
    }
    const x=comeOggetto(v,qui,true);x.uid=prossimo++;x.pagina=qui;sposta(x,dx,dy);if(x.tipo==="testo")componi(x);
    oggetti.push(x);if(x.tipo==="figura")prendiFigura(x);nuove.add(chiave({n:qui,k:"ogg",i:x.uid}));
  }
  return nuove;
}
function scegliNuove(nuove){
  const pagine=new Set([...nuove].map(k=>+k.split(":")[0])),v=[];for(const n of pagine)v.push(...tutti(n).filter(o=>nuove.has(chiave(o))));
  if(v.length===1&&v[0].k==="ogg"){scegli(v[0].i);fatto(trova(v[0].i));return}
  scegli(null);for(const o of v)gruppo.set(chiave(o),o);pannelloFiligrana=false;fatto();
}
function duplica(){
  const a=daCopiare();if(!a.voci){if(a.ferme.length)avvisoFerme(a.ferme,"duplicare");return}
  const c=scelte1(),sotto=c&&["riga","paragrafo"].includes(c.tipo)?a.r[3]-a.r[1]+(c.tipo==="riga"?c.dim*.2:6):0;      // una scritta va sotto, non sopra se stessa
  scegliNuove(posaVoci(a,null,sotto?0:12,sotto||12));if(a.ferme.length)avvisoFerme(a.ferme,"duplicare");
}
function parteVisibile(n){                         // del foglio n, in punti
  const p=elPagina(n)?.getBoundingClientRect(),R=area.getBoundingClientRect(),P=doc.pagine[n];if(!p)return [0,0,P.w,P.h];
  return [Math.max(0,(R.left-p.left)/scala),Math.max(0,(R.top-p.top)/scala),Math.min(P.w,(R.right-p.left)/scala),Math.min(P.h,(R.bottom-p.top)/scala)];
}
async function daUnAltroPDF(a){                    // di la' i disegni sono di un altro file: arrivano come immagini, ben definite
  const voci=[],nomi={};let persi=0;
  for(const [k,v] of Object.entries(a.immagini))if(immagini[k]?.src===v.src)nomi[k]=k;else{nomi[k]="i"+numeroImmagine++;immagini[nomi[k]]={...v}}
  for(const v of a.voci){
    const x=comeOggetto(v,-1,false);
    if(x.tipo==="link"&&x.vaiA!=null){persi++;continue}
    if(x.tipo!=="pezzo"){if(x.immagine)x.immagine=nomi[x.immagine];voci.push({n:-1,o:x,rr:v.rr});continue}
    try{
      const f=await inviaAnteprima("/modifica/pezzo",{...x,id:a.doc,zoom:4}),id="i"+numeroImmagine++,[r,q]=[x.rect,x.vista],kx=2*(r[2]-r[0])/(q[2]-q[0]),ky=2*(r[3]-r[1])/(q[3]-q[1]);
      immagini[id]={src:"data:image/png;base64,"+f.img,w:Math.round(f.w*4),h:Math.round(f.h*4),altra:null};
      voci.push({n:-1,rr:v.rr,o:{tipo:"immagine",rect:[r[0]-kx,r[1]-ky,r[2]+kx,r[3]+ky],immagine:id,opacita:100,dietro:!!x.dietro,ripeti:"",...(x.giro?{giro:x.giro}:{})}});
    }catch(_){persi++}
  }
  return {...a,doc:doc.id,n:-1,voci,persi};
}
async function incolla(dove){                      // dove = {n,x,y} dal tasto destro; senza, nella pagina che si vede
  if(!doc||!appunti)return;
  finisciScrittura();if(modo&&modo!=="seleziona")impostaModo(null);
  let a=appunti;const id=doc.id,n=dove?.n??paginaOra(),P=doc.pagine[n];
  if(a.doc!==id){a=await daUnAltroPDF(a);if(doc?.id!==id)return;if(!a.voci.length){avviso("errore","Il PDF da cui avevi copiato non è più aperto: aprilo e copia di nuovo.");return}}
  const [x0,y0,x1,y1]=a.r,l=x1-x0,h=y1-y0;let x,y;
  if(dove?.x!=null)[x,y]=[dove.x,dove.y];
  else{
    const k=appunti.volte[n]??(a.n===n&&!a.tagliato?1:0),v=parteVisibile(n);appunti.volte[n]=k+1;[x,y]=[x0+12*k,y0+12*k];
    if(x+l<v[0]+10||x>v[2]-10||y+h<v[1]+10||y>v[3]-10)[x,y]=[(v[0]+v[2]-l)/2+12*k,(v[1]+v[3]-h)/2+12*k];      // dove si vede
  }
  x=Math.max(0,Math.min(x,P.w-l));y=Math.max(0,Math.min(y,P.h-h));
  scegliNuove(posaVoci(a,n,x-x0,y-y0));const q=quantiOggetti(a);
  avviso(a.persi?"avviso":"ok",a.persi?"Incollato, ma non tutto: "+(a.persi===1?"un oggetto dipende":a.persi+" oggetti dipendono")+" dall’altro PDF.":`📋 ${q===1?"Incollato":q+" oggetti incollati"} a pagina ${posto(n)+1}. Trascina per spostare.`);
}
function incollaTesto(t,dove){                     // copiato da Word, da un sito, da una mail
  finisciScrittura();if(modo)impostaModo(null);
  const n=dove?.n??paginaOra(),P=doc.pagine[n],v=parteVisibile(n),y=dove?.y??v[1]+(v[3]-v[1])*.3,s=stileVicino(n,y);
  t=t.replace(/\r\n?/g,"\n").replace(/\u00a0/g," ").replace(/\s+$/,"").slice(0,20000);
  const lunga=Math.max(...t.split("\n").map(r=>r.length))*s.dim*.56+8,l=Math.max(60,Math.min(lunga,P.w*.8)),x=dove?.x??(v[0]+v[2]-l)/2;
  const c={uid:prossimo++,tipo:"testo",pagina:n,rect:[x,y,x+l,y+10],testo:t,...s,allinea:0,interlinea:1.2,opacita:100,ripeti:""};
  componi(c);dentroPagina(c);oggetti.push(c);scegli(c.uid);fatto(c);avviso("ok","📋 Testo incollato: trascinalo dove vuoi, doppio clic per cambiarlo.");
}

// ------------------------------------------------------------ gli appunti di Windows: per Word e gli altri programmi, e da loro
const pari=t=>(t||"").replace(/\r\n?/g,"\n").trim();
function comeHTML(scritte){
  return scritte.map(c=>c.testo.split("\n").map(r=>`<p style="margin:0;font-family:${CSS[c.font]?.replaceAll('"',"'")||"'"+esc(c.font)+"',Arial"};font-size:${c.dim}pt;color:${c.colore};font-weight:${c.grassetto?700:400};font-style:${c.corsivo?"italic":"normal"}">${esc(r)||"&nbsp;"}</p>`).join("")).join("");
}
async function ritratto(a){
  const R=a.r,mie=a.voci.map(v=>{const x=v.intero?structuredClone(v.intero):comeOggetto(v,-1,false);sposta(x,4-R[0],4-R[1]);if(x.tipo==="testo")componi(x);return x});
  const f=await richiedi("/modifica/ritratto",json({id:a.doc,misura:[R[2]-R[0]+8,R[3]-R[1]+8],oggetti:mie,immagini:Object.fromEntries(Object.entries(a.immagini).map(([k,v])=>[k,v.src]))}));
  if(!f.ok||!(f.headers.get("Content-Type")||"").startsWith("image/png"))throw new Error("Immagine non riuscita.");
  const b=new Blob([await f.arrayBuffer()],{type:"image/png"}),m=await createImageBitmap(b);a.foto=[m.width,m.height];return b;
}
async function versoAltri(a){                      // se non si puo' scrivere negli appunti, qui dentro Incolla funziona lo stesso
  const testo=t=>new Blob([t],{type:"text/plain"});
  try{
    await navigator.clipboard.write([new ClipboardItem(a.scritte?{"text/plain":testo(a.testo),"text/html":new Blob([comeHTML(a.scritte)],{type:"text/html"})}:{"image/png":ritratto(a)})]);
    a.scritto=true;
  }catch(_){}
  if(appunti===a)mandaAppunti();
}
async function nostri(t,foto){                     // negli appunti c'e' ancora quello che avevamo copiato noi?
  if(!appunti)return false;if(!appunti.scritto)return true;
  if(!appunti.foto)return pari(t)===pari(appunti.testo);
  if(pari(t)||!foto.length)return false;
  try{const m=await createImageBitmap(foto[0]);return m.width===appunti.foto[0]&&m.height===appunti.foto[1]}catch(_){return false}
}
async function incollaDagliAppunti(t,foto,dove){
  if(await nostri(t,foto))return incolla(dove);
  if(pari(t))incollaTesto(t,dove);                 // Word manda insieme il testo e la sua fotografia: serve il testo
  else if(foto.length)aggiungiImmagini(foto,dove?.evento);
  else avviso("avviso","Non c’è niente da incollare: prima copia un oggetto, un testo o un’immagine.");
}
async function incollaDalMenu(dove){               // senza tastiera il browser chiede il permesso di leggere gli appunti
  const p=await navigator.permissions?.query({name:"clipboard-read"}).catch(()=>null);
  if(appunti&&p?.state!=="granted")return incolla(dove);
  try{
    let t="";const foto=[];
    for(const x of await navigator.clipboard.read()){
      if(x.types.includes("text/plain"))t+=await (await x.getType("text/plain")).text();
      const i=x.types.find(k=>k.startsWith("image/"));if(i)foto.push(new File([await x.getType(i)],"appunti.png",{type:i}));
    }
    await incollaDagliAppunti(t,foto,dove);
  }catch(_){if(appunti)return incolla(dove);avviso("avviso","Il browser non mi lascia leggere gli appunti: premi Ctrl + V.")}
}
addEventListener("paste",e=>{
  if(!doc||scrivendo||$("dlgFirma").open||document.querySelector(".finestra[open]")||/INPUT|TEXTAREA/.test(document.activeElement?.tagName)&&!["checkbox","range","color"].includes(document.activeElement.type))return;
  e.preventDefault();incollaDagliAppunti(e.clipboardData.getData("text/plain"),[...e.clipboardData.files].filter(x=>x.type.startsWith("image/")));
});
const canale=window.BroadcastChannel?new BroadcastChannel("plico-appunti"):null;      // le altre schede di Plico: niente resta scritto sul computer
function mandaAppunti(){if(canale&&appunti){const {pronti,...a}=appunti;canale.postMessage({appunti:a})}}
if(canale){
  canale.onmessage=({data:d})=>{if(d.chiedo)mandaAppunti();else if(d.appunti){appunti={...d.appunti,volte:{}};bottoni()}};
  canale.postMessage({chiedo:true});
}

// ------------------------------------------------------------ i pezzi incollati, sul foglio
const fotoPezzi=new Map,chiestiPezzi=new Set;
function disegnaPezzo(c,e){
  const {da,codici,figure,mossi,vista:v}=c,q={da,codici,figure,mossi,vista:v,zoom:3},k=doc.id+JSON.stringify(q),src=fotoPezzi.get(k);
  if(src){
    const i=document.createElement("img"),l=v[2]-v[0],h=v[3]-v[1];i.src=src;i.alt="";i.draggable=false;      // la foto comprende 2 punti di margine
    Object.assign(i.style,{position:"absolute",left:-200/l+"%",top:-200/h+"%",width:(l+4)/l*100+"%",height:(h+4)/h*100+"%",maxWidth:"none"});e.append(i);return;
  }
  if(chiestiPezzi.has(k))return;chiestiPezzi.add(k);const id=doc.id;
  posta("/modifica/pezzo",{id,...q}).then(r=>{fotoPezzi.set(k,"data:image/png;base64,"+r.img);if(doc?.id===id)riempi(c.pagina)})
    .catch(x=>{if(doc?.id===id)avviso("errore",esc(x.message))}).finally(()=>chiestiPezzi.delete(k));
}

// ------------------------------------------------------------ pagine: duplicare, copiare, tagliare
let pagineCopiate=null;                            // {doc, q, taglia}
function conLeModifiche(quali){                    // quello che serve al programma per rifarle con le modifiche dentro
  const mie=modifiche().filter(c=>quali.includes(c.pagina)&&!c.ripeti).map(c=>c.tipo==="testo"?{...c,righe:c.righe.map(r=>conNumeri(c,r,c.pagina))}:c),usate=new Set(mie.map(c=>c.immagine).filter(Boolean));
  return {id:doc.id,pagine:quali,oggetti:mie,ritagli:Object.fromEntries(quali.filter(n=>ritagli[n]).map(n=>[n,ritagli[n]])),immagini:Object.fromEntries([...usate].map(i=>[i,immagini[i].src]))};
}
function duplicaPagine(quali,dopo=quali.at(-1)){
  if(!quali.length)return;finisciScrittura();
  return pagineNuove("⏳ Copio "+(quali.length===1?"la pagina…":"le pagine…"),()=>richiedi("/modifica/ruota",json({...conLeModifiche(quali),giro:0})),nuove=>{
    quali.forEach((n,i)=>{doc.viene[nuove[i]]=n});metteDopo(dopo,nuove,quali.length===1?"✅ Pagina copiata.":`✅ ${quali.length} pagine copiate.`);
  });
}
function copiaPagine(q,taglia){
  if(!q.length)return;pagineCopiate={doc:doc.id,q:[...q],taglia};segnaTagliate();
  avviso("ok",(taglia?q.length===1?"✂ Pagina tagliata.":`✂ ${q.length} pagine tagliate.`:q.length===1?"✅ Pagina copiata.":`✅ ${q.length} pagine copiate.`)+" Scegli un’altra pagina e premi Ctrl + V: "+(q.length===1?"andrà":"andranno")+" subito dopo.");
}
const pagineDaIncollare=()=>pagineCopiate?.doc===doc?.id?pagineCopiate.q.filter(n=>ordine.includes(n)):[];
function incollaPagine(dopo){
  const q=pagineDaIncollare();if(!q.length){avviso("avviso","Prima scegli una pagina e premi Ctrl + C.");return}
  if(!pagineCopiate.taglia)return duplicaPagine(q,dopo);
  pagineCopiate=null;segnaTagliate();if(!q.includes(dopo))spostaPagine(q,posto(dopo)+1);
}
function segnaTagliate(){const q=pagineCopiate?.taglia?pagineDaIncollare():[];elencoM.querySelectorAll(".mini").forEach(m=>m.classList.toggle("tagliata",q.includes(+m.dataset.n)))}
elencoM.addEventListener("keydown",e=>{
  if(!(e.ctrlKey||e.metaKey)||e.altKey||posto(+e.target.dataset?.n)<0)return;
  const fai={c:()=>copiaPagine(sceltePagine(),false),x:()=>copiaPagine(sceltePagine(),true),v:()=>incollaPagine(sceltePagine().at(-1)??paginaOra()),d:()=>duplicaPagine(sceltePagine())}[e.key.toLowerCase()];
  if(fai){e.preventDefault();e.stopPropagation();if(!e.repeat)fai()}
});

// ------------------------------------------------------------ stampare con le modifiche fatte
let foglioStampa=null;
function stampa(){
  lavora($("vediPDF"),({blob})=>{
    foglioStampa?.remove();const f=foglioStampa=document.createElement("iframe"),u=URL.createObjectURL(blob);
    f.title="Stampa";f.style.cssText="position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;opacity:0";$("esito").replaceChildren();
    f.onload=()=>setTimeout(()=>{try{f.contentWindow.focus();f.contentWindow.print()}catch(_){open(u,"_blank")}},250);f.src=u;document.body.append(f);
  });
}

// mentre si scrive i pulsanti valgono per le lettere scelte; la tastiera deve restare nel testo
const cheScrive=()=>scrivendo?area.querySelector(".penna"):null;
function pulsante(b,cosa,fai){
  b.addEventListener("mousedown",e=>{if(cheScrive())e.preventDefault()});
  b.onclick=async()=>{const t=cheScrive();if(!t)return fai();const no=await suTesto(t,cosa);if(no)avviso("avviso",no)};
}
for(const [b,cosa,fai] of [["btnTaglia","taglia",taglia],["btnCopia","copia",copia],["btnIncolla","incolla",()=>incollaDalMenu()]])pulsante($(b),cosa,fai);
for(const [cosa,fai] of [["taglia",taglia],["copia",copia]])document.querySelectorAll(`[data-${cosa}]`).forEach(b=>pulsante(b,cosa,fai));
for(const b of [$("duplica"),...document.querySelectorAll("[data-duplica]")])b.onclick=duplica;
for(const k of ["copy","cut"])document.addEventListener(k,()=>{if(scrivendo){appunti=null;bottoni()}});      // le lettere copiate prendono il posto dell'oggetto di prima
