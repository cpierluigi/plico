"""Quali PDF sono stati anonimizzati: l'assistente di Leggi non ne manda mai fuori l'originale, solo la copia.

Di ogni originale resta soltanto un'impronta (SHA-256), da cui il documento non si puo' ricostruire: dei byte, del testo e, se e' una
scansione, delle immagini. Cosi' si riconosce anche salvato di nuovo, senza password o con il testo riconosciuto.
"""
import hashlib
import json
import threading

import cartella_dati

MASSIMO = 3000            # impronte: le piu' vecchie si dimenticano
POCO_TESTO = 40           # caratteri: sotto, il documento e' una scansione
_blocco = threading.Lock()


def _file():
    return cartella_dati.cartella() / "originali.json"


def _lette():
    try:
        d = json.loads(_file().read_text(encoding="utf-8"))
        return [x for x in d if isinstance(x, str)] if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def impronte(dati):
    """{"byte", "testo", "immagini"}: quelle che si riescono a fare."""
    import salva_pdf
    from modifica import _blocco_pdf
    fuori = {"byte": hashlib.sha256(dati).hexdigest()}
    try:
        with _blocco_pdf, salva_pdf.apri(dati) as doc:
            testo = "".join("".join(p.get_text("text").split()) for p in doc)
            foto = [hashlib.sha256(doc.extract_image(x)["image"]).digest() for x in dict.fromkeys(i[0] for p in doc for i in p.get_images())]
    except Exception:                            # rovinato: restano i byte
        return fuori
    if len(testo) >= POCO_TESTO:
        fuori["testo"] = hashlib.sha256(b"testo" + testo.encode("utf-8", "replace")).hexdigest()
    if foto:
        fuori["immagini"] = hashlib.sha256(b"immagini" + b"".join(foto)).hexdigest()
    return fuori


def ricorda(originale, copia):
    """Da chiamare quando la copia anonimizzata e' pronta."""
    prima, dopo = impronte(originale), impronte(copia)
    if "testo" in prima:
        prima.pop("immagini", None)              # con il testo le immagini possono essere solo un logo, che c'e' anche altrove
    nuove = [v for v in prima.values() if v not in dopo.values()]
    with _blocco:
        tutte = [v for v in _lette() if v not in nuove] + nuove
        p = _file()
        p.parent.mkdir(parents=True, exist_ok=True)
        provvisorio = p.with_suffix(".tmp")
        provvisorio.write_text(json.dumps(tutte[-MASSIMO:]), encoding="utf-8")
        provvisorio.replace(p)


def e_un_originale(trovate):
    """trovate: le impronte di un PDF, come le fa impronte()."""
    return bool(set(trovate.values()) & set(_lette()))
