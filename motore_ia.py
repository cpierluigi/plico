"""Installa ed elimina l'intelligenza artificiale di Anonimizza, dalla sua pagina: PyTorch, Privacy Filter e il modello.

Pesa oltre 3 GB e serve solo li': l'installazione del programma non la comprende. Uno scaricamento interrotto riprende da dov'era;
ogni file si confronta con l'impronta pubblicata su Hugging Face, e il modello va al suo posto solo quando e' intero.
"""
import hashlib
import importlib
import importlib.metadata as md
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import cartella_dati
import ia

SITO, REPO = "https://huggingface.co", "openai/privacy-filter"
FILE = ("config.json", "dtypes.json", "model.safetensors", "viterbi_calibration.json")
PESO_MODELLO, PESO_LIBRERIE = 2_800_000_000, 900_000_000          # sul disco, piu' o meno
TORCH = ("torch", "--index-url", "https://download.pytorch.org/whl/cpu")
SEMPRE = {"pip", "setuptools", "wheel", "packaging", "numpy"}      # non si tolgono mai con l'IA

_lock = threading.Lock()
_fermo = threading.Event()
_pip = None                      # il pip al lavoro, da chiudere se si annulla
_vuoto = {"in_corso": False, "passo": 0, "fatto": 0, "totale": 0, "velocita": 0, "errore": None}      # passo: 1 motore, 2 modello, 3 controllo dei file
_stato = dict(_vuoto)


class Errore(Exception):
    """Un problema gia' spiegato in italiano."""


class Annullato(Exception):
    pass


def stato():
    manca = not ia.installata()
    r = {**_stato, "installata": not manca}
    if manca:
        r.update(gia=_parziale(), libero=_libero(ia.MODELLO), serve=_serve())
    return r


# ------------------------------------------------------------ spazio
def _area():
    return ia.MODELLO.with_name("modello_scaricamento")


def _parziale():
    try:
        return sum(p.stat().st_size for p in _area().iterdir() if p.is_file())
    except OSError:
        return 0


def _libero(dove):
    dove = Path(dove)
    while not dove.exists() and dove != dove.parent:
        dove = dove.parent
    try:
        return shutil.disk_usage(dove).free
    except OSError:
        return None


def _serve():
    return (0 if ia.modello_intero() else max(0, PESO_MODELLO - _parziale())) + (0 if ia.librerie() else PESO_LIBRERIE)


def _controlla_spazio():
    libero = _libero(ia.MODELLO)
    if libero is not None and libero < _serve() + 500_000_000:
        gb = lambda n: f"{n / 1e9:.1f}".replace(".", ",")
        raise Errore(f"Sul disco non c'è abbastanza spazio: servono circa {gb(_serve() + 500_000_000)} GB e ne sono liberi {gb(libero)}.")


# ------------------------------------------------------------ il modello
def _apri(url, da=0):
    h = {"User-Agent": "plico-locale", **({"Range": f"bytes={da}-"} if da else {})}
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30)


def _integro(p, voce):
    """L'impronta e' quella pubblicata? SHA-256 per il file grande, quella di Git per i piccoli."""
    if voce.get("lfs"):
        h, atteso = hashlib.sha256(), voce["lfs"]["sha256"]
    else:
        h, atteso = hashlib.sha1(b"blob %d\0" % p.stat().st_size), voce["blobId"]
    with open(p, "rb") as f:
        while pezzo := f.read(4 << 20):
            if _fermo.is_set():
                raise Annullato
            h.update(pezzo)
    return h.hexdigest() == atteso


def _scarica_file(url, dest, voce, avanza):
    parte, prove = dest.with_name(dest.name + ".parte"), 0
    while True:
        da = parte.stat().st_size if parte.exists() else 0
        if da >= voce["size"]:
            break
        try:
            with _apri(url, da) as r, open(parte, "ab" if da and r.status == 206 else "wb") as f:
                while pezzo := r.read(1 << 18):
                    if _fermo.is_set():
                        raise Annullato
                    f.write(pezzo)
                    avanza(f.tell())
                    prove = 0
        except OSError:                          # e' caduta la linea: si riprova da dov'era
            pass
        if parte.exists() and parte.stat().st_size >= voce["size"]:
            break
        prove += 1
        if prove > 5:
            raise Errore("La connessione a internet si è interrotta. Quello che ho già scaricato resta: premi Riprendi.")
        if _fermo.wait(prove):
            raise Annullato
    avanza(voce["size"], True)
    if not _integro(parte, voce):
        parte.unlink()
        raise Errore("Il file scaricato è rovinato: premi Riprendi per scaricarlo di nuovo.")
    parte.replace(dest)


def scarica_modello(area, avanza=lambda fatto, totale, controllo: None):
    """Scarica nella cartella «area» l'ultimo modello pubblicato, riprendendo da quello che c'e' gia'."""
    try:
        with _apri(f"{SITO}/api/models/{REPO}?blobs=true") as r:
            info = json.loads(r.read())
    except OSError:
        raise Errore("Non riesco a scaricare: controlla la connessione a internet.") from None
    voci = {v["rfilename"][9:]: v for v in info["siblings"] if v["rfilename"].startswith("original/")}
    if not set(FILE) <= set(voci):
        raise Errore("Il modello pubblicato è cambiato: serve una versione più nuova di Plico.")
    area.mkdir(parents=True, exist_ok=True)
    segno = area / "versione.txt"
    if not segno.exists() or segno.read_text() != info["sha"]:       # pezzi di un'altra versione: non si mescolano
        for p in area.iterdir():
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        segno.write_text(info["sha"])
    totale, prima = sum(voci[n]["size"] for n in FILE), 0
    for nome in FILE:
        if not (area / nome).exists():
            _scarica_file(f"{SITO}/{REPO}/resolve/{info['sha']}/original/{nome}", area / nome, voci[nome],
                          lambda n, controllo=False: avanza(prima + n, totale, controllo))
        prima += voci[nome]["size"]
    segno.unlink()
    return area


# ------------------------------------------------------------ le librerie
def _chiudi_pip():
    if _pip and _pip.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(_pip.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)


def _esegui_pip(*argomenti, avanza=None):
    global _pip
    python = Path(sys.executable).with_name("python.exe")
    with tempfile.TemporaryDirectory(prefix="plico_pip_", ignore_cleanup_errors=True) as t:      # se si annulla non restano pezzi in giro
        _pip = p = subprocess.Popen([str(python if python.exists() else sys.executable), "-m", "pip", "--disable-pip-version-check", *map(str, argomenti)], cwd=t,
                                    env={**os.environ, "TEMP": t, "TMP": t, "PYTHONUTF8": "1"}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        if _fermo.is_set():                      # annullato proprio adesso
            _chiudi_pip()
        ultima = ""
        for riga in p.stdout:
            riga = riga.decode("utf-8", "replace").strip()
            if m := re.fullmatch(r"Progress (\d+) of (\d+)", riga):
                if avanza and int(m[2]) > 20_000_000:
                    avanza(int(m[1]), int(m[2]))
            elif riga:
                ultima = riga if "ERROR" in riga or "ERROR" not in ultima else ultima
        codice = p.wait()
        p.stdout.close()
    if _fermo.is_set():
        raise Annullato
    if codice:
        print("pip:", ultima)
        raise Errore("Non riesco a installare il motore dell'IA: controlla la connessione a internet e riprova." if re.search("connection|resolve|timed out|matching", ultima, re.I)
                     else f"Non riesco a installare il motore dell'IA ({ultima[:160]}).")


def _metti_librerie(avanza):
    a_meta = ia.SEGNO.exists()                   # un'installazione interrotta: PyTorch si rimette per intero
    ia.SEGNO.write_text("Installazione dell'IA non finita: Anonimizza la riprende.\n", encoding="utf-8")
    versione = tuple(int(x) for x in re.findall(r"\d+", md.version("pip"))[:2])
    pip = ["install", "--no-cache-dir", *(["--progress-bar", "raw"] if versione >= (24, 1) else [])]
    if a_meta:
        _esegui_pip(*pip, "--ignore-installed", "--no-deps", *TORCH, avanza=avanza)
    _esegui_pip(*pip, *TORCH, avanza=avanza)
    isolato = ["--no-build-isolation"] if os.environ.get("ANON_PORTATILE") else []      # il Python portatile usa gli attrezzi che ha dentro
    _esegui_pip(*pip, *isolato, *(["--force-reinstall", "--no-deps"] if a_meta else []), ia.QUI / "privacy-filter")
    if a_meta:
        _esegui_pip(*pip, *isolato, ia.QUI / "privacy-filter")
    ia.SEGNO.unlink()
    importlib.invalidate_caches()


def _solo_ia():
    """Le librerie che servono soltanto all'IA: PyTorch, Privacy Filter e quello che nessun altro usa."""
    nome = lambda s: re.sub(r"[-_.]+", "-", re.match(r"[\w.-]+", s)[0]).lower()
    usa = {nome(d.metadata["Name"]): {nome(x) for x in d.requires or [] if not re.search(r"extra\s*==", x)} for d in md.distributions()}
    via, coda = set(), ["torch", "opf"]
    while coda:
        n = coda.pop()
        if n in usa and n not in via and n not in SEMPRE:
            via.add(n)
            coda += usa[n]
    while serve := {n for n in via - {"torch", "opf"} if any(n in usa[altro] for altro in usa.keys() - via)}:
        via -= serve
    return sorted(via)


# ------------------------------------------------------------ dalla pagina
def installa():
    """Parte in sottofondo; a che punto e' lo dice stato()."""
    with _lock:
        if _stato["in_corso"]:
            return
        if ia.installata():
            return ia.carica()
        _controlla_spazio()
        _fermo.clear()
        _stato.update(_vuoto, in_corso=True, passo=1)
    threading.Thread(target=_lavora, daemon=True).start()


def _lavora():
    tempi = []

    def avanza(fatto, totale, controllo=False):
        ora = time.monotonic()
        if tempi and fatto < tempi[-1][1]:       # e' cominciato un altro file
            tempi.clear()
        tempi.append((ora, fatto))
        while ora - tempi[0][0] > 8:
            tempi.pop(0)
        passati = ora - tempi[0][0]
        _stato.update(fatto=fatto, totale=totale, velocita=round((fatto - tempi[0][1]) / passati) if passati > 1 else 0, **({"passo": 3} if controllo and fatto >= totale * .9 else {}))
    errore = None
    try:
        if not ia.librerie():
            _metti_librerie(avanza)
        if not ia.modello_intero():
            _stato.update(passo=2, fatto=0, totale=0, velocita=0)
            tempi.clear()
            pronta = scarica_modello(_area(), avanza)
            _togli_modello(ia.MODELLO)           # se c'era, era a meta'
            pronta.rename(ia.MODELLO)
    except Annullato:
        pass
    except Errore as e:
        errore = str(e)
    except PermissionError:
        errore = "Non ho il permesso di scrivere nella cartella del programma, oppure un file è in uso."
    except Exception as e:
        errore = f"Qualcosa è andato storto ({type(e).__name__}: {e})."
    importlib.invalidate_caches()
    if ia.installata():
        ia.carica()                              # prima di dire «finito»: la pagina passa subito a «Preparo l'IA»
    _stato.update(_vuoto, errore=errore)


def annulla():
    """Ferma l'installazione. Quello che c'e' del modello resta, per riprendere."""
    _fermo.set()
    _chiudi_pip()


def _togli_modello(cartella):
    for nome in FILE:
        (cartella / nome).unlink(missing_ok=True)
    try:
        cartella.rmdir()                         # se dentro c'e' altro, resta
    except OSError:
        pass


def elimina():
    """Toglie modello e librerie dell'IA, anche i pezzi di uno scaricamento a meta'."""
    with _lock:
        if _stato["in_corso"]:
            raise Errore("L'installazione è in corso: prima annullala.")
        if not ia.spegni():
            raise Errore("C'è un'analisi in corso: elimina l'IA quando ha finito.")
        _fermo.clear()
        dati = cartella_dati.cartella()
        for c in {ia.MODELLO, ia.QUI / "modello" if ia.MODELLO == dati / "modello" else ia.MODELLO}:      # sul NAS ce n'e' uno la' e una copia qui
            _togli_modello(c)
        shutil.rmtree(_area(), ignore_errors=True)
        shutil.rmtree(dati / "vocabolario", ignore_errors=True)
        try:
            if da_togliere := _solo_ia():
                _esegui_pip("uninstall", "-y", *da_togliere)
        finally:
            ia.SEGNO.unlink(missing_ok=True)
            importlib.invalidate_caches()
        _stato.update(_vuoto)
