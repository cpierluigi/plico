// «Modifica PDF»: ingrandire, ruotare, duplicare, distribuire e portare avanti o dietro. Vale per quello che c'e' gia' nel PDF e per
// quello che si aggiunge. Il lato server e' in mosse.py: «mossi» = {codice: [dx,dy]} o {codice: [a,b,c,d,e,f,piano]}; «d12.1» e' una copia.
"use strict";

// ------------------------------------------------------------ trasformazioni del foglio (y verso il basso)
const FERMA=[1,0,0,1,0,0];
const perM=(m,n)=>[m[0]*n[0]+m[1]*n[2],m[0]*n[1]+m[1]*n[3],m[2]*n[0]+m[3]*n[2],m[2]*n[1]+m[3]*n[3],m[4]*n[0]+m[5]*n[2]+n[4],m[4]*n[1]+m[5]*n[3]+n[5]];
const puntoM=(m,x,y)=>[m[0]*x+m[2]*y+m[4],m[1]*x+m[3]*y+m[5]];
function giroM(gradi,x,y){
  const a=gradi*Math.PI/180,c=+Math.cos(a).toFixed(9),s=+Math.sin(a).toFixed(9);return [c,s,-s,c,x-c*x+s*y,y-s*x-c*y];
}
const scalaM=(k,x,y)=>[k,0,0,k,x-k*x,y-k*y];
function cassaM(m,[a,b,c,d]){
  const v=[[a,b],[c,b],[a,d],[c,d]].map(p=>puntoM(m,...p)),x=v.map(p=>p[0]),y=v.map(p=>p[1]);
  return [Math.min(...x),Math.min(...y),Math.max(...x),Math.max(...y)];
}
const gradiPuliti=g=>{g=((g%360)+360)%360;g=+g.toFixed(1);return g>=360?0:g};

// ------------------------------------------------------------ oggetti del PDF: dove stanno adesso
const mossaDi=v=>v?v.length===2?[1,0,0,1,...v]:v.slice(0,6):FERMA, pianoDi=v=>v?.[6]||0;
const originaleDi=k=>k.split(".")[0];
function scriviMossa(d,k,m,piano){                 // il semplice spostamento resta scritto corto
  m=m.map((v,i)=>+v.toFixed(i<4?6:2));
  const solo=m[0]===1&&!m[1]&&!m[2]&&m[3]===1&&!piano;
  if(solo&&!m[4]&&!m[5]&&!k.includes("."))delete d.mossi[k];else d.mossi[k]=solo?[m[4],m[5]]:[...m,piano];
}
function disegniQui(n){                            // con le copie, dal piu' basso al piu' alto
  const lista=disegni.get(doc.id+":"+n)||[],mossi=mossiDi(n),via=new Set(tolti(n).codici),per=new Map(lista.map(d=>[d[0],d]));
  const uno=(d,k)=>({n,k:"dis",i:k,r:cassaM(mossaDi(mossi[k]),d.slice(1,5)),che:d[5],piano:pianoDi(mossi[k])});
  const v=lista.filter(d=>!via.has(d[0])&&d[5]%10!==7).map(d=>uno(d,d[0]));
  for(const k of Object.keys(mossi))if(k.includes(".")&&per.has(originaleDi(k)))v.push(uno(per.get(originaleDi(k)),k));
  return v.sort((a,b)=>a.piano-b.piano);
}

// ------------------------------------------------------------ oggetti della pagina: giro e misura
const siGira=c=>!["segna","nota","link","cancella"].includes(c.tipo);
const pernoDi=c=>c.tipo==="riga"?[c.x,c.base]:c.tipo==="paragrafo"?[c.x0,c.base]:c.tipo==="testo"?[c.rect[0],c.rect[1]]:[(c.rect[0]+c.rect[2])/2,(c.rect[1]+c.rect[3])/2];
const ingombro=c=>c.giro?cassaM(giroM(c.giro,...pernoDi(c)),rettangoloDi(c)):rettangoloDi(c);
function giraCSS(e,c,r){                           // r = il rettangolo dell'elemento, senza giro
  if(!c.giro){e.style.transform="";return}
  const [x,y]=pernoDi(c),m=c.tipo==="riquadro"||c.tipo==="ellisse"?null:[(x-r[0])*scala,(y-r[1])*scala];
  e.style.transformOrigin=m?`${m[0]}px ${m[1]}px`:"50% 50%";e.style.transform=`rotate(${c.giro}deg)`;
}
function giraOggetto(c,gradi,x,y){                 // intorno a un punto del foglio
  const m=giroM(gradi,x,y);
  if(c.tipo==="linea"){mettiEstremi(c,...estremi(c).map(p=>puntoM(m,...p)));return}
  if(c.tipo==="tratto"){
    const [a,b,l,h]=[c.rect[0],c.rect[1],c.rect[2]-c.rect[0],c.rect[3]-c.rect[1]],{colore,spessore}=c;
    const t=trattoDa(c.pagina,c.punti.map(([u,v])=>puntoM(m,a+u*l,b+v*h)),spessore);c.rect=t.rect;c.punti=t.punti;Object.assign(c,{colore,spessore});return;
  }
  const p=pernoDi(c),q=puntoM(m,...p);sposta(c,q[0]-p[0],q[1]-p[1]);
  const g=gradiPuliti((c.giro||0)+gradi);if(g)c.giro=g;else delete c.giro;
}
function scalaOggetto(c,k,x,y){
  const X=v=>x+(v-x)*k,Y=v=>y+(v-y)*k,d=v=>+(v*k).toFixed(2);
  if(c.tipo==="nota"){const r=c.rect;sposta(c,X(r[0])-r[0],Y(r[1])-r[1]);return}
  if(c.tipo==="riga"){c.x=X(c.x);c.base=Y(c.base);c.dim=d(c.dim);c.giustifica=false;return}
  if(c.tipo==="paragrafo"){
    c.x0=X(c.x0);c.x1=X(c.x1);c.base=Y(c.base);c.passo*=k;c.rientro*=k;for(const s of c.stili)s.dim=d(s.dim);
    if(c.capo)c.capo={...c.capo,x:X(c.capo.x)};c.spinge=false;componi(c);c.alta=c.alta0=c.rect[3]-c.rect[1];return;
  }
  c.rect=c.rect.map((v,i)=>i%2?Y(v):X(v));
  if(c.tipo==="testo"){c.dim=d(c.dim);componi(c)}else if(c.spessore)c.spessore=d(c.spessore);
}
function tieniAngolo(c,prima){                     // allargato un oggetto girato, l'angolo in alto a sinistra resta dov'era
  if(!c.giro||c.tipo==="testo"||c.tipo==="paragrafo")return;
  const centro=r=>[(r[0]+r[2])/2,(r[1]+r[3])/2],a=puntoM(giroM(c.giro,...centro(prima)),prima[0],prima[1]),b=puntoM(giroM(c.giro,...centro(c.rect)),c.rect[0],c.rect[1]);
  c.rect=c.rect.map((v,i)=>v+a[i%2]-b[i%2]);
}

// ------------------------------------------------------------ il gruppo scelto
function cassaGruppo(voci=[...gruppo.values()]){
  const v=voci.map(o=>o.r);return [Math.min(...v.map(r=>r[0])),Math.min(...v.map(r=>r[1])),Math.max(...v.map(r=>r[2])),Math.max(...v.map(r=>r[3]))];
}
const gruppoFisso=o=>fermo(o)||o.k==="dis"&&o.che%10===4;     // le annotazioni si spostano e si ingrandiscono, ma non si girano
function trasformaGruppo({gradi=0,k=1,x,y}){
  sciogliGruppo();let ferme=0;const m=gradi?giroM(gradi,x,y):scalaM(k,x,y);
  for(const o of gruppo.values()){
    if(fermo(o)||gradi&&gruppoFisso(o)){ferme++;continue}
    if(o.k==="dis"){
      const d=disegniDi(o.n),v=d.mossi[o.i];scriviMossa(d,o.i,perM(mossaDi(v),m),pianoDi(v));pulisciDisegni(d);continue;
    }
    const c=trova(o.i);if(!c)continue;
    if(gradi&&!siGira(c)){ferme++;continue}
    if(gradi)giraOggetto(c,gradi,x,y);else scalaOggetto(c,k,x,y);
  }
  rileggiGruppo();fatto();
  if(ferme)avviso("avviso",ferme===1?"Un oggetto è rimasto com'era: annotazioni, link e alcune scritte girate non si possono ruotare.":`${ferme} oggetti sono rimasti com'erano: annotazioni, link e alcune scritte girate non si possono ruotare.`);
}
function rileggiGruppo(){                          // i riquadri dopo un cambiamento
  for(const n of new Set([...gruppo.values()].map(o=>o.n))){
    const qui=new Map(tutti(n).map(o=>[chiave(o),o]));
    for(const [k,o] of gruppo)if(o.n===n){const v=qui.get(k);if(v)gruppo.set(k,v);else gruppo.delete(k)}
  }
}
const scelte1=()=>{const c=trova(scelto);return gruppo.size?null:c};
function ruota(gradi){
  finisciScrittura();const c=scelte1();
  if(c){if(siGira(c)&&!bloccata(c)){const r=rettangoloDi(c),g=giroM(c.giro||0,...pernoDi(c));giraOggetto(c,gradi,...puntoM(g,(r[0]+r[2])/2,(r[1]+r[3])/2));fatto(c)}return}
  if(gruppo.size){const r=cassaGruppo();trasformaGruppo({gradi,x:(r[0]+r[2])/2,y:(r[1]+r[3])/2})}
}
function ridimensionaGruppo(k){if(!gruppo.size)return;const r=cassaGruppo();trasformaGruppo({k,x:(r[0]+r[2])/2,y:(r[1]+r[3])/2})}

function copiaDi(c){                               // una riga del PDF copiata diventa un testo aggiunto
  let x;
  if(c.tipo==="riga"||c.tipo==="paragrafo"){
    const r=rettangoloDi(c);x={uid:0,tipo:"testo",pagina:c.pagina,rect:[r[0],r[1],r[2]+2,r[3]],testo:c.testo,font:c.font,dim:c.dim,colore:c.colore,grassetto:c.grassetto,corsivo:c.corsivo,allinea:c.allinea%3||0,
      interlinea:c.tipo==="riga"?1.2:+(c.passo/c.dim).toFixed(2),opacita:100,ripeti:"",...(c.giro?{giro:c.giro}:{})};componi(x);
  }else{x=structuredClone(c);for(const k of ["originale","nuovo","via"])delete x[k];if(c.tipo==="figura"){x.copia=true;x.via=false}}
  x.uid=prossimo++;return x;
}
function duplica(){
  finisciScrittura();const c=scelte1();
  if(c){
    if(c.altro||bloccata(c))return;
    const x=copiaDi(c),riga=c.tipo==="riga"||c.tipo==="paragrafo",r=rettangoloDi(c);
    sposta(x,riga?0:12,riga?(c.tipo==="riga"?c.dim*1.4:r[3]-r[1]+6):12);dentroPagina(x);oggetti.push(x);if(x.tipo==="figura")prendiFigura(x);scegli(x.uid);fatto(x);return;
  }
  if(!gruppo.size)return;
  sciogliGruppo();const nuove=new Set;let ferme=0;
  for(const o of gruppo.values()){
    if(o.k!=="dis"){const c=trova(o.i);if(!c||c.altro){ferme++;continue}const x=copiaDi(c);sposta(x,12,12);oggetti.push(x);nuove.add(chiave({n:o.n,k:"ogg",i:x.uid}));continue}
    if(gruppoFisso(o)){ferme++;continue}
    const d=disegniDi(o.n),v=d.mossi[o.i],base=originaleDi(o.i);let i=1;while(d.mossi[base+"."+i])i++;
    const k=base+"."+i;scriviMossa(d,k,perM(mossaDi(v),[1,0,0,1,12,12]),pianoDi(v));nuove.add(chiave({n:o.n,k:"dis",i:k}));
  }
  const pagine=new Set([...gruppo.values()].map(o=>o.n));gruppo.clear();
  for(const n of pagine)for(const o of tutti(n))if(nuove.has(chiave(o)))gruppo.set(chiave(o),o);
  fatto();if(ferme)avviso("avviso",ferme===1?"Un oggetto non si può duplicare: è una nota, un link o un segno sul testo.":ferme+" oggetti non si possono duplicare: sono note, link o segni sul testo.");
}

function mettiPiano(c,piano){                      // davanti: per ultimo e sopra tutto; dietro: sotto anche a quello che c'era gia'
  if(!siGira(c))return false;
  oggetti=oggetti.filter(x=>x!==c);if(piano>0){oggetti.push(c);delete c.dietro;c.sopra=true}else{oggetti.unshift(c);c.dietro=true;delete c.sopra}
  if(c.tipo==="immagine")c.dietro=!!c.dietro;return true;
}
function piano(p){
  finisciScrittura();const c=scelte1();let ferme=0;
  if(c){if(!mettiPiano(c,p))return;fatto(c)}
  else if(gruppo.size){
    sciogliGruppo();const v=[...gruppo.values()];if(p<0)v.reverse();          // fra loro restano nello stesso ordine
    for(const o of v){
      if(o.k!=="dis"){const c=trova(o.i);if(!c||!mettiPiano(c,p))ferme++;continue}
      if(gruppoFisso(o)){ferme++;continue}
      const d=disegniDi(o.n),k=o.i,m=mossaDi(d.mossi[k]);delete d.mossi[k];scriviMossa(d,k,m,p);
    }
    rileggiGruppo();fatto();
  }else return;
  avviso("ok",p>0?"⬆ Portato in primo piano.":"⬇ Portato in fondo, sotto a quello che c'è nella pagina."+(doc.pagine[paginaOra()].scansione?" In una scansione potrebbe non vedersi più: Ctrl + Z.":""));
}
function distribuisci(o){                          // stesso spazio fra gli oggetti; o = 0 in orizzontale, 1 in verticale
  sciogliGruppo();const per=new Map();for(const v of gruppo.values())if(!fermo(v))per.set(v.n,[...per.get(v.n)||[],v]);
  for(const v of per.values()){
    if(v.length<3)continue;
    v.sort((a,b)=>a.r[o]+a.r[o+2]-b.r[o]-b.r[o+2]);
    const spazio=(v.at(-1).r[o+2]-v[0].r[o]-v.reduce((t,x)=>t+x.r[o+2]-x.r[o],0))/(v.length-1);let qui=v[0].r[o];
    for(const x of v){const l=x.r[o+2]-x.r[o],d=qui-x.r[o];spostaVoce(x,o?0:d,o?d:0);qui+=l+spazio}
  }
  fatto();
}

// ------------------------------------------------------------ sostituire un'immagine del PDF
const immagineScelta=()=>{                         // la foto scelta, comunque sia fatta nel PDF
  const c=scelte1();if(c)return c.tipo==="figura"?c:null;
  const o=gruppo.size===1?[...gruppo.values()][0]:null;return o&&(o.k==="figura"||o.k==="dis"&&o.che%10===2)?o:null;
};
function chiediSostituta(){if(!immagineScelta())return;finisciScrittura();destinazione="sostituisci";$("fileImmagine").click()}
function sostituisciImmagine(id){                  // la nuova sta tutta dentro il posto di quella di prima
  let v=immagineScelta();if(!v)return;
  if(v.k==="figura")v=prendi(v.n,"figura",v.i);
  const r=v.tipo?v.rect:v.r,n=v.tipo?v.pagina:v.n,m=immagini[id],k=Math.min((r[2]-r[0])/m.w,(r[3]-r[1])/m.h),l=m.w*k,h=m.h*k,x=(r[0]+r[2]-l)/2,y=(r[1]+r[3]-h)/2;
  const c={uid:prossimo++,tipo:"immagine",pagina:n,rect:[x,y,x+l,y+h],immagine:id,opacita:100,dietro:!!v.dietro,ripeti:"",...(v.giro?{giro:v.giro}:{})};
  if(v.copia)oggetti=oggetti.filter(o=>o!==v);
  else if(v.tipo)v.via=true;
  else{const d=disegniDi(n);if(!v.i.includes("."))d.codici.push(v.i);delete d.mossi[v.i]}
  oggetti.push(c);scegli(c.uid);fatto(c);avviso("ok","🖼 Immagine sostituita. Quella di prima non resta nel file. Per rimetterla: Ctrl + Z.");
}
const bloccata=c=>c.tipo==="figura"&&!originale(c).sposta;

// ------------------------------------------------------------ maniglie: angolo per la misura, cerchietto in alto per il giro
function manigliaGiro(alto){                         // vicino al bordo del foglio non ci starebbe: va sotto
  const m=document.createElement("i");m.className="gira"+(alto*scala<30?" sotto":"");m.title="Trascina per ruotare. Con Maiusc: a passi di 15 gradi.";return m;
}
function corniceGruppo(n){                         // intorno a tutto quello che e' scelto in questa pagina
  const v=[...gruppo.values()];if(!v.length||v.some(o=>o.n!==n)||v.every(fermo))return null;
  const e=document.createElement("div"),m=document.createElement("i"),r=cassaGruppo(v);e.className="telaio";m.className="maniglia";m.title="Trascina per ingrandire o ridurre";
  posa(e,[r[0]-3,r[1]-3,r[2]+3,r[3]+3]);e.append(m);if(!v.every(gruppoFisso))e.append(manigliaGiro(r[1]));return e;
}
const angolo=(c,p)=>Math.atan2(p[1]-c[1],p[0]-c[0])*180/Math.PI;
function trascinaCornice(e,n){
  const pag=elPagina(n),el=pag.querySelector(".telaio"),gira=e.target.classList.contains("gira"),r=cassaGruppo(),centro=[(r[0]+r[2])/2,(r[1]+r[3])/2],R=pag.getBoundingClientRect();
  const punto=v=>[(v.clientX-R.left)/scala,(v.clientY-R.top)/scala],a0=angolo(centro,punto(e)),et=document.createElement("b");let gradi=0,k=1;el.append(et);
  const muovi=v=>{
    const p=punto(v);
    if(gira){gradi=angolo(centro,p)-a0;gradi=((gradi+540)%360)-180;gradi=v.shiftKey?Math.round(gradi/15)*15:Math.round(gradi);el.style.transform=`rotate(${gradi}deg)`;et.textContent=gradi+"°"}
    else{const l=Math.max(r[2]-r[0],1),h=Math.max(r[3]-r[1],1);k=Math.max(.05,Math.min(20,((p[0]-r[0])*l+(p[1]-r[1])*h)/(l*l+h*h)));posa(el,[r[0]-3,r[1]-3,r[0]+l*k+3,r[1]+h*k+3]);et.textContent=Math.round(k*100)+"%"}
  };
  const su=()=>{
    removeEventListener("mousemove",muovi);removeEventListener("mouseup",su);et.remove();el.style.transform="";
    if(gira&&gradi)trasformaGruppo({gradi,x:centro[0],y:centro[1]});else if(!gira&&Math.abs(k-1)>.005)trasformaGruppo({k,x:r[0],y:r[1]});else segna(n);
  };
  addEventListener("mousemove",muovi);addEventListener("mouseup",su);
}
function trascinaGiro(e,c){                        // un oggetto solo: gira mentre si trascina
  const R=elPagina(c.pagina).getBoundingClientRect(),punto=v=>[(v.clientX-R.left)/scala,(v.clientY-R.top)/scala],r=rettangoloDi(c),centro=puntoM(giroM(c.giro||0,...pernoDi(c)),(r[0]+r[2])/2,(r[1]+r[3])/2);
  const a0=angolo(centro,punto(e)),partenza=structuredClone(c);let ora=0;
  const muovi=v=>{
    let g=angolo(centro,punto(v))-a0;const da=partenza.giro||0;g=v.shiftKey?Math.round((g+da)/15)*15-da:Math.round(g);
    if(!v.shiftKey){const t=gradiPuliti(g+da),dritto=[0,90,180,270,360].find(q=>Math.abs(q-t)<3);if(dritto!==undefined)g+=dritto-t}      // si ferma volentieri quando e' dritto
    ora=g;for(const k of Object.keys(c))if(!(k in partenza))delete c[k];Object.assign(c,structuredClone(partenza));if(g)giraOggetto(c,g,...centro);riempi(c.pagina);mostraGiro(c);
  };
  const su=()=>{removeEventListener("mousemove",muovi);removeEventListener("mouseup",su);if(ora)fatto(c)};
  addEventListener("mousemove",muovi);addEventListener("mouseup",su);
}

// ------------------------------------------------------------ pannelli
const conGiro=c=>siGira(c)&&!["linea","tratto"].includes(c.tipo);
function mostraGiro(c){if(document.activeElement!==$("o_giro"))$("o_giro").value=c.giro||0}
function pannelloTrasforma(c){                     // un oggetto solo
  const si=siGira(c)&&!bloccata(c);$("g_giro").hidden=!si;$("o_giro").parentElement.hidden=!conGiro(c);$("g_piano").hidden=!si;$("g_foto").hidden=c.tipo!=="figura"||bloccata(c);mostraGiro(c);
}
function pannelloTrasformaGruppo(){
  const v=[...gruppo.values()],pochi=n=>v.filter(o=>!fermo(o)).length<n;
  $("gr_foto").hidden=!immagineScelta();document.querySelectorAll("[data-distribuisci]").forEach(b=>b.disabled=pochi(3));
  document.querySelectorAll("#gr_misura button").forEach(b=>b.disabled=pochi(1));document.querySelectorAll("#gr_piano button").forEach(b=>b.disabled=v.every(gruppoFisso));
}
document.querySelectorAll("[data-gira]").forEach(b=>b.onclick=()=>ruota(+b.dataset.gira));
document.querySelectorAll("[data-scala]").forEach(b=>b.onclick=()=>ridimensionaGruppo(+b.dataset.scala));
document.querySelectorAll("[data-piano]").forEach(b=>b.onclick=()=>piano(+b.dataset.piano));
document.querySelectorAll("[data-distribuisci]").forEach(b=>b.onclick=()=>distribuisci(+b.dataset.distribuisci));
document.querySelectorAll("[data-duplica]").forEach(b=>b.onclick=duplica);
document.querySelectorAll("[data-sostituisci]").forEach(b=>b.onclick=chiediSostituta);
$("o_giro").onchange=()=>{const c=scelte1(),v=+$("o_giro").value;if(c&&Number.isFinite(v))ruota(v-(c.giro||0))};

function vociTrasforma(c){                         // per il menu del tasto destro; senza c: per il gruppo
  const uno=c?siGira(c)&&!bloccata(c):![...gruppo.values()].every(gruppoFisso);if(!uno)return [];
  return [immagineScelta()&&["immagine","Sostituisci l'immagine…",chiediSostituta],["destra","Ruota a destra",()=>ruota(90)],["sinistra","Ruota a sinistra",()=>ruota(-90)],
    ["davanti","Porta in primo piano",()=>piano(1)],["dietro","Porta in fondo",()=>piano(-1)]];
}
Object.assign(ICONE,{davanti:'<path d="M4 9V5a1 1 0 0 1 1-1h9a1 1 0 0 1 1 1v3M8 14v-4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1zM14 17v-5M11.500 14l2.500-2.500 2.500 2.500"/>',
  dietro:'<path d="M20 15v4a1 1 0 0 1-1 1h-9a1 1 0 0 1-1-1v-3M4 5a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1zM10 7v5M7.500 9.500 10 12l2.500-2.500"/>'});
document.querySelectorAll("[data-ico]").forEach(b=>b.insertAdjacentHTML("afterbegin",'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">'+ICONE[b.dataset.ico]+"</svg>"));

// ------------------------------------------------------------ quello che era stato aggiunto la volta scorsa (riprese.py)
function rimettiAggiunte(r){
  if(!r)return 0;
  const nomi={};for(const [k,v] of Object.entries(r.immagini)){nomi[k]="i"+numeroImmagine++;immagini[nomi[k]]={...v,altra:null}}
  oggetti=r.oggetti.map(c=>({...c,uid:prossimo++,...(c.immagine?{immagine:nomi[c.immagine]}:{})}));filigrana=r.filigrana;
  for(const c of oggetti)if(c.firma&&!elencoFirme.includes(c.immagine))elencoFirme.push(c.immagine);
  return oggetti.length+!!filigrana;
}
