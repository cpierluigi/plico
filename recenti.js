// I PDF recenti: nome, punto di lettura e segnalibri, solo in questo browser. Li usano la pagina iniziale e Leggi.
const memoria = {
  acceso: () => localStorage.getItem("leggi_ricorda") !== "no",
  async deposito(modo, fai) {
    const db = await (this.db ||= new Promise((ok, ko) => {
      const r = indexedDB.open("plico-leggi", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("recenti", { keyPath: "impronta" });
      r.onsuccess = () => ok(r.result); r.onerror = () => ko(r.error);
    }));
    return new Promise((ok, ko) => {
      const t = db.transaction("recenti", modo), r = fai(t.objectStore("recenti"));
      t.oncomplete = () => ok(r?.result); t.onerror = t.onabort = () => ko(t.error);
    });
  },
  prendi(k) { return this.deposito("readonly", d => d.get(k)).catch(() => null); },
  async tutti() { return (await this.deposito("readonly", d => d.getAll()).catch(() => null) || []).sort((a, b) => b.quando - a.quando); },
  async metti(v) {
    if (!this.acceso()) return;
    await this.deposito("readwrite", d => d.put(v)).catch(() => {});
    for (const x of (await this.tutti()).slice(30)) await this.togli(x.impronta);
  },
  togli(k) { return this.deposito("readwrite", d => d.delete(k)).catch(() => {}); },
  svuota() { return this.deposito("readwrite", d => d.clear()).catch(() => {}); }
};
async function impronta(f) {
  const b = new Uint8Array(await crypto.subtle.digest("SHA-256", await f.arrayBuffer()));
  return [...b.slice(0, 16)].map(x => x.toString(16).padStart(2, "0")).join("");
}
const quandoDetto = t => {
  const g = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(t).setHours(0, 0, 0, 0)) / 864e5);
  return g < 1 ? "oggi" : g === 1 ? "ieri" : g < 7 ? g + " giorni fa" : new Date(t).toLocaleDateString("it-IT");
};
/** Dove si era arrivati e quando. Dalla pagina iniziale un PDF puo' essere passato ad altri strumenti senza essere mai stato letto. */
const puntoDetto = v => (v.pagine ? `Pagina ${v.pagina + 1} di ${v.pagine} · ` : "") + quandoDetto(v.quando) +
  (v.segnalibri?.length ? ` · ${v.segnalibri.length} segnalibr${v.segnalibri.length === 1 ? "o" : "i"}` : "");
/** Il file di un recente, da chiedere durante un clic. Se non si puo', un errore gia' scritto per chi legge. */
async function fileRecente(v) {
  const come = { mode: "read" };
  try {
    if (await v.maniglia.queryPermission(come) !== "granted" && await v.maniglia.requestPermission(come) !== "granted")
      throw Object.assign(new Error("Senza il permesso del browser non posso aprire il file."), { classe: "avviso" });
    return await v.maniglia.getFile();
  } catch (e) {
    if (e.name === "NotFoundError") throw new Error(`«${v.nome}» non è più dov’era: è stato spostato, rinominato o cancellato. Cercalo e trascinalo qui.`);
    throw e;
  }
}
