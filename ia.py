"""Il modello di intelligenza artificiale (OpenAI Privacy Filter), che serve solo ad Anonimizza.

Occupa piu' di 3 GB di memoria: si carica quando serve e si spegne quando non serve piu'. Vive in un processo a parte, perche' solo
la fine di un processo restituisce davvero tutta la memoria. Con quel processo si parla per righe JSON: un testo, i dati trovati.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import cartella_dati

QUI = Path(__file__).resolve().parent


def _dove():
    """Di solito accanto al programma. Se il programma e' sul NAS e li' il modello non c'e', con i dati di questo PC: dalla rete e' lento."""
    if "ANONIMIZZATORE_MODELLO" in os.environ:
        return Path(os.environ["ANONIMIZZATORE_MODELLO"])
    accanto = QUI / "modello"
    return cartella_dati.cartella() / "modello" if str(QUI).startswith("\\\\") and not (accanto / "config.json").exists() else accanto


MODELLO = _dove()
SEGNO = Path(sys.prefix) / "plico_ia_a_meta.txt"      # c'e' mentre motore_ia.py installa le librerie: se resta, sono a meta'
PAGINA_CHIUSA = 150         # secondi senza notizie dalla pagina (una scheda nascosta si fa viva anche solo una volta al minuto)
SENZA_LAVORO = 15 * 60      # secondi con la pagina aperta ma senza analisi

_lock = threading.RLock()   # lo stato qui sotto
_uno = threading.Lock()     # un testo alla volta
_processo = None            # quello con il modello, anche mentre si carica
_stato = {"caricato": False, "in_corso": False, "provato": False, "errore": None}
_chiesto = False            # lo vuole chi usa il programma (e non solo la prova dopo un aggiornamento)
_lavori = 0                 # analisi in corso: finche' ce n'e' una non si spegne
_visto = _usato = 0.0       # ultima notizia dalla pagina, ultima analisi


def modello_intero():
    return (MODELLO / "config.json").exists() and (MODELLO / "model.safetensors").exists()


def librerie():
    return not SEGNO.exists() and all(importlib.util.find_spec(x) for x in ("torch", "opf"))


def installata():
    """Modello e librerie ci sono? Li mette e li toglie motore_ia.py, dalla pagina di Anonimizza."""
    return modello_intero() and librerie()


def stato():
    """«pronto»: il modello funziona (lo legge aggiorna.py). «caricato»: e' in memoria (lo legge la pagina)."""
    with _lock:
        s = {**_stato, "in_corso": _stato["in_corso"] and _chiesto}
        return {**s, "pronto": s["caricato"] or s["provato"]}


def pagina_aperta():
    global _visto
    _visto = time.monotonic()


def carica(prova=False):
    """Lo carica, una volta sola. Dopo un aggiornamento (prova) lo carica, guarda se funziona e, se nessuno l'ha chiesto, lo spegne."""
    global _chiesto, _usato
    pagina_aperta()
    with _lock:
        _chiesto = _chiesto or not prova
        if _stato["caricato"] or _stato["in_corso"]:
            return
        if not installata():                     # aggiorna.py riconosce questa frase: non e' un guasto
            _stato["errore"] = "Manca il modello: installa l'IA da Anonimizza (gli altri strumenti funzionano lo stesso)."
            return
        _stato.update(in_corso=True, errore=None)
        _usato = time.monotonic()
    threading.Thread(target=_avvia, daemon=True).start()


def _avvia():
    global _processo
    p = None
    try:
        with _lock:
            if not _stato["in_corso"]:
                return                           # spento nel frattempo
            p = _processo = subprocess.Popen([sys.executable, "-X", "utf8", str(QUI / "ia.py"), str(MODELLO)], cwd=QUI, stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        riga = p.stdout.readline()
        errore = json.loads(riga)["errore"] if riga else "Il modello si è chiuso da solo: forse la memoria del computer non basta."
    except (OSError, ValueError) as e:
        errore = f"{type(e).__name__}: {e}"
    with _lock:
        if _processo is not p:
            return                               # spento mentre si caricava
        _stato.update(in_corso=False, errore=errore, provato=errore is None, caricato=errore is None)
        if errore or not _chiesto:
            spegni()
        if errore:
            print("\n  ERRORE nel caricare il modello:", errore, "\n")
        elif _stato["caricato"]:
            threading.Thread(target=_guardia, args=(p,), daemon=True).start()


def spegni(anche_al_lavoro=False):
    """Chiude il processo e libera la memoria. Dice di no se c'e' un'analisi in corso."""
    global _processo, _chiesto
    with _lock:
        if _lavori and not anche_al_lavoro:
            return False
        p, _processo, _chiesto = _processo, None, False
        _stato.update(caricato=False, in_corso=False)
    if p:
        try:
            p.stdin.close()                      # finite le righe esce da solo; se sta ancora caricando, lo chiudo io
            p.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            p.kill()
            p.wait()
        p.stdout.close()
    return True


def _guardia(p):
    """Spegne il modello quando la pagina e' chiusa o nessuno lo usa da un po'."""
    while True:
        time.sleep(min(5, PAGINA_CHIUSA / 4))
        with _lock:
            if _processo is not p:
                return
            ora = time.monotonic()
            if p.poll() is not None or not _lavori and (ora - _visto > PAGINA_CHIUSA or ora - _usato > SENZA_LAVORO):
                spegni(anche_al_lavoro=p.poll() is not None)
                return


def prenota():
    """Prima di un'analisi: vero se il modello c'e', e finche' non si chiama libera() non si spegne."""
    global _lavori
    with _lock:
        if not _stato["caricato"]:
            return False
        _lavori += 1
        return True


def libera():
    global _lavori, _usato
    with _lock:
        _lavori -= 1
        _usato = time.monotonic()


def cerca(testo):
    """I dati personali di un testo: {"text": …, "detected_spans": [{"label", "start", "end"}…]}."""
    with _uno:
        p = _processo
        try:
            p.stdin.write(json.dumps(testo).encode() + b"\n")
            p.stdin.flush()
            r = json.loads(p.stdout.readline())
        except (AttributeError, OSError, ValueError):
            raise RuntimeError("il modello si è chiuso (forse la memoria del computer non basta)") from None
    if "errore" in r:
        raise RuntimeError(r["errore"])
    return r


# ------------------------------------------------------------ il processo con il modello
def _vocabolario():
    """Il vocabolario del modello (3,5 MB) sta con i dati del programma: nella cartella temporanea, dove lo mette la libreria,
    Windows prima o poi lo cancella, e senza internet il modello non partirebbe piu'."""
    qui = cartella_dati.cartella() / "vocabolario"
    if "TIKTOKEN_CACHE_DIR" not in os.environ:
        prima = Path(tempfile.gettempdir()) / "data-gym-cache"
        if prima.is_dir() and not qui.is_dir():
            shutil.copytree(prima, qui)
        os.environ["TIKTOKEN_CACHE_DIR"] = str(qui)


def _servi(cartella):
    entra, esce = sys.stdin.buffer, os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                                # quello che scrivono le librerie non si mescola alle risposte

    def rispondi(r):
        esce.write(json.dumps(r).encode() + b"\n")
        esce.flush()
    try:
        _vocabolario()
        from opf import OPF
        modello = OPF(model=cartella, device="cpu")
        modello.redact("Prova di avvio: Mario Rossi, mario@example.com")      # lo scalda
    except Exception as e:                       # mostrato nella pagina
        return rispondi({"errore": f"{type(e).__name__}: {e}"})
    rispondi({"errore": None})
    for riga in entra:
        try:
            r = modello.redact(json.loads(riga)).to_dict()
            rispondi({"text": r["text"], "detected_spans": [{k: s[k] for k in ("label", "start", "end")} for s in r["detected_spans"]]})
        except Exception as e:
            rispondi({"errore": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    _servi(sys.argv[1])
