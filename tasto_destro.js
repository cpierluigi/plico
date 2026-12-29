// Il menu del tasto destro, uguale in tutte le pagine: icone, sottomenu, pulsanti in alto, tastiera e aspetto.
"use strict";

// le altre icone le aggiunge ogni pagina, in ICONE
const ICONE_MENU={
  taglia:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8.500 7.700 20 17M8.500 16.300 20 7M12.300 10.700l1.500 1.200"/>',
  incolla:'<path d="M9 5H6a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-3"/><rect x="9" y="3" width="6" height="4" rx="1"/><path d="M9 12h6M9 16h4"/>',
  duplica:'<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1M15 12v6M12 15h6"/>',
  righe:'<path d="M5 6h14M5 10.500h14M5 15h9M5 19.500h6"/>',avanti:'<path d="m9 6 6 6-6 6"/>',piu:'<path d="M12 5v14M5 12h14"/>',
  deseleziona:'<path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M9 9l6 6M15 9l-6 6"/>',
  stampa:'<path d="M7 8V3h10v5M7 17H4V8h16v9h-3M7 14h10v7H7z"/>',pagina:'<path d="M6 3h8l5 5v13H6zM14 3v5h5"/>',
  grande:'<path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"/>',piccolo:'<path d="M20 10h-6V4M14 10l6-6M4 14h6v6M10 14l-6 6"/>',
  spazi:'<path d="M4 4v16M20 4v16M9 8h6v8H9z"/>',spaziV:'<path d="M4 4h16M4 20h16M8 9h8v6H8z"/>',
  vuota:'',spunta:'<path d="m5 12.500 4.500 4.500L19 7.500"/>',
  copia:'<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>',cerca:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 5 5"/>',
  matita:'<path d="m4 20 1-5L16 4l4 4L9 19zM13.500 6.500l4 4"/>',zoom:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 5 5M8.500 11h5M11 8.500v5"/>',
  segnalibro:'<path d="M6 3h12v18l-6-5-6 5z"/>',occhio:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.500v.1"/>',
  gira:'<path d="M20 11a8 8 0 1 0-2 6M20 5v6h-6"/>',scansione:'<path d="M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 9h8M8 12h8M8 15h5"/>',meno:'<path d="M5 12h14"/>',
  sopra:'<path d="M12 20V5M6 11l6-6 6 6"/>',sotto:'<path d="M12 4v15M6 13l6 6 6-6"/>',tutte:'<rect x="4" y="4" width="16" height="16" rx="2" stroke-dasharray="3 3"/><path d="m8.500 12 2.500 2.500 4.500-5"/>',
  allinea_s:'<path d="M4 3v18M8 7h12v3H8zM8 14h7v3H8z"/>',allinea_c:'<path d="M12 3v18M5 7h14v3H5zM8 14h8v3H8z"/>',allinea_d:'<path d="M20 3v18M4 7h12v3H4zM9 14h7v3H9z"/>',allinea_a:'<path d="M3 4h18M7 8v12h3V8zM14 8v7h3V8z"/>',allinea_m:'<path d="M3 12h18M7 5v14h3V5zM14 8v8h3V8z"/>',allinea_b:'<path d="M3 20h18M7 4v12h3V4zM14 9v7h3V9z"/>',
  assistente:'<path d="M11 4l1.900 5.100L18 11l-5.100 1.900L11 18l-1.900-5.100L4 11l5.100-1.900zM18 15.500l.8 2.200 2.200.8-2.200.8-.8 2.200-.8-2.200-2.200-.8 2.200-.8z"/>'};
const disegnoIcona=n=>'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">'+(ICONE_MENU[n]??ICONE[n])+"</svg>";
{const stile=document.createElement("style");stile.textContent=`
  #menuDestro { position:fixed; inset:auto; margin:0; padding:5px; min-width:270px; max-height:94vh; overflow:auto; border:1px solid #cfd5e4; border-radius:10px; background:#fff; color:#243452; box-shadow:0 10px 34px #1b1f4a33; }
  #menuDestro button { display:flex; width:100%; align-items:center; gap:10px; text-align:left; background:none; border:0; border-radius:6px; margin:0; padding:6px 9px; font:500 .86rem "Segoe UI",sans-serif; color:inherit; }
  #menuDestro button:is(:hover,:focus-visible):enabled { background:#e6f7f1; outline:0; }
  #menuDestro button span { flex:1; }
  #menuDestro .ico { width:17px; height:17px; color:#007d74; }
  #menuDestro kbd { font:.76rem "Segoe UI",sans-serif; color:#6a7390; }
  #menuDestro button:disabled { opacity:.38; }
  #menuDestro kbd .ico { display:block; width:14px; height:14px; color:#8a93ab; }
  #menuDestro [aria-expanded=true] { background:#e6f7f1; }
  #menuDestro .pulsantiera { display:grid; grid-auto-flow:column; grid-auto-columns:1fr; gap:2px; }
  #menuDestro .pulsantiera button { flex-direction:column; gap:4px; padding:8px 6px 6px; font-size:.74rem; font-weight:500; text-align:center; white-space:nowrap; }
  #menuDestro .pulsantiera .ico { width:20px; height:20px; }
  #menuDestro .sottomenu { display:block; position:fixed; padding:5px; min-width:190px; max-height:94vh; overflow:auto; border:1px solid #cfd5e4; border-radius:10px; background:#fff; box-shadow:0 10px 34px #1b1f4a33; animation:apreMenu .12s ease-out; }
  @keyframes apreMenu { from { opacity:0; transform:translateX(-4px); } }
  @media (prefers-reduced-motion:reduce) { #menuDestro .sottomenu { animation:none; } }
  #menuDestro hr { border:0; border-top:1px solid #e3e6f0; margin:4px 6px; }
`;document.head.append(stile)}

// voci = [icona, scritta, funzione o voci del sottomenu, tasti, spenta]; {righe:[…]} i pulsanti in alto; null una riga di separazione
const menuD=document.createElement("div");menuD.id="menuDestro";menuD.popover="auto";menuD.setAttribute("role","menu");document.body.append(menuD);
const inOrdineMenu=voci=>voci.filter(v=>v!==false&&v!==undefined).filter((v,i,a)=>v||i&&i<a.length-1&&a[i-1]);
function chiudiSotto(){menuD.querySelector(".sottomenu")?.remove();menuD.querySelectorAll("[aria-expanded=true]").forEach(b=>b.setAttribute("aria-expanded","false"))}
function apriSotto(b,voci,entra){
  if(b.getAttribute("aria-expanded")==="true"){if(entra)menuD.querySelector(".sottomenu button:enabled")?.focus();return}
  chiudiSotto();b.setAttribute("aria-expanded","true");
  const s=document.createElement("div");s.className="sottomenu";s.setAttribute("role","menu");s.setAttribute("aria-label",b.children[1].textContent);riempiMenu(s,voci);menuD.append(s);
  const r=b.getBoundingClientRect(),l=s.offsetWidth,h=s.offsetHeight,destra=r.right+2+l<innerWidth-4;
  s.style.left=(destra?r.right+2:Math.max(4,r.left-l-2))+"px";s.style.top=Math.max(4,Math.min(r.top-6,innerHeight-h-6))+"px";
  if(entra)s.querySelector("button:enabled")?.focus({preventScroll:true});
}
function riempiMenu(dove,voci){
  let attesa;
  for(const v of inOrdineMenu(voci)){
    if(!v){dove.append(document.createElement("hr"));continue}
    if(v.righe){
      const fila=document.createElement("div");fila.className="pulsantiera";
      for(const [icona,nome,fai,tasti,spenta] of v.righe){
        const b=document.createElement("button");b.setAttribute("role","menuitem");b.disabled=!!spenta;b.title=nome+(tasti?" · "+tasti:"");b.innerHTML=disegnoIcona(icona)+"<span></span>";b.children[1].textContent=nome;
        b.onclick=()=>{menuD.hidePopover();fai()};b.onmouseenter=chiudiSotto;fila.append(b);
      }
      dove.append(fila);continue;
    }
    const b=document.createElement("button"),figli=Array.isArray(v[2])?v[2]:null;b.setAttribute("role","menuitem");b.disabled=!!v[4];
    b.innerHTML=disegnoIcona(v[0])+"<span></span><kbd></kbd>";b.children[1].textContent=v[1];b.children[2].textContent=v[3]||"";
    if(figli){
      b.setAttribute("aria-haspopup","menu");b.setAttribute("aria-expanded","false");b.children[2].innerHTML=disegnoIcona("avanti");
      b.onclick=()=>apriSotto(b,figli,true);b.onmouseenter=()=>{clearTimeout(attesa);attesa=setTimeout(()=>b.isConnected&&b.matches(":hover")&&apriSotto(b,figli),120)};
      b.apri=()=>apriSotto(b,figli,true);
    }else{
      b.onclick=()=>{menuD.hidePopover();v[2]()};
      if(dove===menuD)b.onmouseenter=()=>{clearTimeout(attesa);attesa=setTimeout(()=>b.matches(":hover")&&chiudiSotto(),120)};
    }
    dove.append(b);
  }
}
function apriMenu(e,voci){
  e.preventDefault();menuD.replaceChildren();riempiMenu(menuD,voci);
  if(!menuD.matches(":popover-open"))menuD.showPopover();
  menuD.style.left=Math.max(4,Math.min(e.clientX,innerWidth-menuD.offsetWidth-6))+"px";
  menuD.style.top=Math.max(4,Math.min(e.clientY,innerHeight-menuD.offsetHeight-6))+"px";
  menuD.querySelector("button:enabled")?.focus({preventScroll:true});
}

// ------------------------------------------------------------ mentre si scrive: taglia, copia e incolla le lettere scelte
function segnoTesto(t){                            // che cosa e' selezionato in t, e come rimetterlo dopo che il menu ha preso la tastiera
  if("selectionStart" in t){const a=t.selectionStart,b=t.selectionEnd;return {pieno:b>a,rimetti(){t.focus({preventScroll:true});t.setSelectionRange(a,b)}}}
  const s=getSelection(),r=s.rangeCount&&t.contains(s.anchorNode)?s.getRangeAt(0).cloneRange():null;
  return {pieno:!!r&&!r.collapsed,rimetti(){t.focus({preventScroll:true});if(r){s.removeAllRanges();s.addRange(r)}}};
}
function tuttoTesto(t){t.focus({preventScroll:true});if(t.select)t.select();else getSelection().selectAllChildren(t)}
async function suTesto(t,cosa,segno=segnoTesto(t)){      // restituisce la spiegazione se non si puo'
  segno.rimetti();
  if(cosa==="taglia"&&!segno.pieno)return "Prima seleziona le parole da tagliare.";
  if(cosa!=="incolla"){
    if(!segno.pieno)tuttoTesto(t);                 // senza una selezione si copia tutto il testo
    const ok=document.execCommand(cosa==="taglia"?"cut":"copy");if(!segno.pieno)segno.rimetti();
    return ok?"":"Il browser non mi lascia usare gli appunti: premi Ctrl + "+(cosa==="taglia"?"X.":"C.");
  }
  let x;try{x=await navigator.clipboard.readText()}catch(_){return "Il browser non mi lascia leggere gli appunti: premi Ctrl + V."}
  if(!x)return "Negli appunti non c’è testo da incollare.";
  if(!t.isConnected)return "Il testo si è chiuso: fai doppio clic e incolla di nuovo.";
  segno.rimetti();if(t.metti)t.metti(x);else document.execCommand("insertText",false,t.tagName==="INPUT"?x.replace(/\s*[\r\n]+\s*/g," "):x.replace(/\r\n?/g,"\n"));
  return "";
}
function menuTesto(e,t,dillo,altre=[]){
  const segno=segnoTesto(t),fai=cosa=>async()=>{const no=await suTesto(t,cosa,segno);if(no)dillo(no)},vuoto=!("value" in t?t.value:t.textContent);
  apriMenu(e,[{righe:[["taglia","Taglia",fai("taglia"),"Ctrl+X",!segno.pieno],["copia","Copia",fai("copia"),"Ctrl+C",vuoto],["incolla","Incolla",fai("incolla"),"Ctrl+V"]]},null,
    ["tutte","Seleziona tutto il testo",()=>tuttoTesto(t),"Ctrl+A",vuoto],...altre.map(v=>v&&[v[0],v[1],()=>{segno.rimetti();v[2]()},...v.slice(3)])]);
}

menuD.oncontextmenu=e=>e.preventDefault();
menuD.onscroll=chiudiSotto;
menuD.onkeydown=e=>{
  const ora=document.activeElement,sotto=ora?.closest(".sottomenu"),dove=sotto||menuD,fila=ora?.closest(".pulsantiera");
  const v=[...dove.querySelectorAll("button:enabled")].filter(b=>sotto||!b.closest(".sottomenu")),k=v.indexOf(ora);e.stopPropagation();
  const vai=i=>{e.preventDefault();if(!sotto)chiudiSotto();v[(i+v.length)%v.length]?.focus()};
  if(e.key==="Escape"){e.preventDefault();if(sotto){const b=menuD.querySelector("[aria-expanded=true]");chiudiSotto();b?.focus()}else menuD.hidePopover()}
  else if(e.key==="ArrowLeft"&&sotto){e.preventDefault();const b=menuD.querySelector("[aria-expanded=true]");chiudiSotto();b?.focus()}
  else if(e.key==="ArrowRight"&&ora?.apri){e.preventDefault();ora.apri()}
  else if(fila&&e.key==="ArrowRight")vai(k+1);
  else if(fila&&e.key==="ArrowLeft")vai(k-1);
  else if(e.key==="ArrowDown")vai(fila?v.findIndex((b,i)=>i>k&&!b.closest(".pulsantiera")):k+1);
  else if(e.key==="ArrowUp")vai(k-1);
  else if(e.key==="Home")vai(0);
  else if(e.key==="End")vai(-1);
};
