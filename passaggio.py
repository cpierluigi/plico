"""I file che passano da uno strumento all'altro, o dalla pagina iniziale, restando nella stessa scheda (lato pagina: passaggio.js).

Stanno solo in memoria, si ritirano una volta sola e dopo pochi minuti si dimenticano: niente file, niente indirizzi che lo contengano.
"""
import secrets
import threading
import time

DURATA = 600              # secondi
POSTI = 40                # dalla pagina iniziale ne partono anche tanti insieme
MASSIMO = 640 * 1024 * 1024   # in tutto: di piu' sono passaggi mai ritirati, si buttano i piu' vecchi
_attesa = {}
_blocco = threading.Lock()


def _pulisci():
    ora = time.monotonic()
    for c in [c for c, (_, _, quando) in _attesa.items() if ora - quando > DURATA]:
        del _attesa[c]


def lascia(nome, dati):
    if not dati:
        raise ValueError("File vuoto.")
    with _blocco:
        _pulisci()
        while _attesa and (len(_attesa) >= POSTI or len(dati) + sum(len(d) for _, d, _ in _attesa.values()) > MASSIMO):
            del _attesa[next(iter(_attesa))]
        codice = secrets.token_hex(16)
        _attesa[codice] = (nome, dati, time.monotonic())
    return {"codice": codice}


def ritira(codice):
    """(nome, file); None se non c'e' piu'."""
    with _blocco:
        _pulisci()
        r = _attesa.pop(codice, None) if isinstance(codice, str) else None
    return r and r[:2]
