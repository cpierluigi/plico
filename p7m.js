// File .p7m (firmati): ogni strumento riceve il documento che sta dentro la busta (lato server: busta.py).
// Leggi e la pagina iniziale li tengono interi, perche' si vedono anche le firme; negli altri strumenti si cambia il file prima che la pagina lo veda.
(() => {
  "use strict";
  const da = new WeakMap();                                       // documento tirato fuori -> { id, nome, originale, pdf }
  const e = f => /\.p7m$/i.test(f.name);
  async function sbuccia(originale) {
    const r = await fetch("/p7m", { method: "POST", body: originale, headers: { "Content-Type": "application/octet-stream", "X-Anonimizzatore": "1", "X-Nome": encodeURIComponent(originale.name) } });
    if (!r.headers.has("X-Info")) throw new Error((await r.json()).errore || "Non riesco ad aprirlo.");
    return { r, info: JSON.parse(decodeURIComponent(r.headers.get("X-Info"))) };
  }
  async function apri(originale) {
    const { r, info } = await sbuccia(originale);
    const f = new File([await r.blob()], decodeURIComponent(r.headers.get("X-Nome-File")), { type: info.pdf ? "application/pdf" : "" });
    da.set(f, { ...info, nome: originale.name, originale });
    return f;
  }
  // il programma si e' riavviato e non ha piu' la busta: gliela si rimanda
  const rinnova = async b => { const { r, info } = await sbuccia(b.originale); await r.body?.cancel(); b.id = info.id; };
  window.p7mPDF = { e, apri, rinnova, busta: f => da.get(f) };

  async function apriTutti(file) {
    const fuori = new DataTransfer(), errori = [];
    for (const f of file) try { fuori.items.add(e(f) ? await apri(f) : f); }
      catch (x) { errori.push(x instanceof TypeError ? "Il programma non risponde: è ancora aperto?" : x.message); }
    if (errori.length) alert(errori.join("\n"));
    return fuori;
  }
  addEventListener("DOMContentLoaded", () => {
    for (const i of document.querySelectorAll('input[type=file][accept*=".pdf"]')) i.accept += ",.p7m";
  });
  if (["/", "/leggi"].includes(location.pathname)) return;
  addEventListener("change", async v => {
    const i = v.target;
    if (i.type !== "file" || ![...i.files].some(e)) return;
    v.stopImmediatePropagation();
    const pronti = await apriTutti([...i.files]);
    if (!pronti.files.length) return void (i.value = "");
    i.files = pronti.files; i.dispatchEvent(new Event("change", { bubbles: true }));
  }, true);
  addEventListener("drop", async v => {
    const file = [...v.dataTransfer?.files || []], dove = v.target;
    if (!file.some(e)) return;
    v.preventDefault(); v.stopImmediatePropagation();
    const pronti = await apriTutti(file);
    // anche senza file: la zona toglie il bordo di quando ci si trascina sopra
    dove.dispatchEvent(pronti.files.length ? new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: pronti }) : new DragEvent("dragleave", { bubbles: true, dataTransfer: pronti }));
  }, true);
})();
