"""Un PDF che passa da uno strumento all'altro restando nella stessa scheda (lato pagina: passaggio.js).

Sta solo in memoria, si ritira una volta sola e dopo pochi minuti si dimentica: niente file, niente indirizzi che lo contengano.
"""
import secrets
import threading
import time

DURATA = 600              # secondi
POSTI = 4                 # piu' di cosi' sono passaggi mai ritirati
_attesa = {}
_blocco = threading.Lock()


def _pulisci():
    ora = time.monotonic()
    for c in [c for c, (_, _, quando) in _attesa.items() if ora - quando > DURATA]:
        del _attesa[c]


def lascia(nome, dati):
    if not dati:
        raise ValueError("PDF vuoto.")
    with _blocco:
        _pulisci()
        while len(_attesa) >= POSTI:
            del _attesa[next(iter(_attesa))]
        codice = secrets.token_hex(16)
        _attesa[codice] = (nome, dati, time.monotonic())
    return {"codice": codice}


def ritira(codice):
    """(nome, PDF); None se non c'e' piu'."""
    with _blocco:
        _pulisci()
        r = _attesa.pop(codice, None) if isinstance(codice, str) else None
    return r and r[:2]
