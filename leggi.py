"""Leggi: il lettore di PDF. Mostra le pagine senza cambiare niente nel file.

Il PDF resta in memoria qui (un'ora dall'ultimo uso); la pagina web chiede una pagina alla volta, quindi non ci sono limiti
sul numero di pagine. Coordinate in punti, origine in alto a sinistra, pagina gia' raddrizzata, come in modifica.py.
"""
import io
import time
import uuid
from importlib.util import find_spec

import busta
import compila
import controlla
import firme
import originali
from modifica import _blocco_pdf, _pagina, _semplice, _serializza_pdf, _trova

DURATA = 3600
MAX_COMODA = 300         # pagine: la lettura comoda ricostruisce i paragrafi di tutto il documento
MAX_TROVATI = 2000
PAUSA = .6               # secondi: poi la ricerca restituisce quello che ha e la pagina chiede il seguito
file_caricati = {}       # id -> {"nome", "pdf", "caricato", "doc" (aperto alla prima richiesta)}


def _chiudi(info):
    doc = info.pop("doc", None)
    if doc is not None:
        doc.close()


def _pulisci_vecchi():
    for k in [k for k, v in file_caricati.items() if time.time() - v["caricato"] > DURATA]:
        _chiudi(file_caricati.pop(k))


def _info(id_):
    import salva_pdf
    info = file_caricati.get(id_)
    if info is None:
        raise salva_pdf.Scaduto()
    info["caricato"] = time.time()
    return info


def _doc(id_):
    """Il documento da mostrare. Resta aperto: con un PDF lungo riaprirlo a ogni pagina sarebbe lento."""
    import salva_pdf
    info = _info(id_)
    if "doc" not in info:
        info["doc"] = salva_pdf.apri(info["pdf"], info["nome"])
        if info.get("risposte"):
            compila.applica(info["doc"], info["modulo"], info["risposte"])
    return info["doc"]


@_serializza_pdf
def modulo(id_):
    """I campi da compilare (vedi compila.py)."""
    info = _info(id_)
    if "modulo" not in info:
        doc = _doc(id_)
        for n in range(len(doc)):                # i posti dei campi si leggono sul foglio gia' dritto, come si vede
            if doc.is_form_pdf and doc[n].rotation:
                _pagina(doc, n)
        info["modulo"] = compila.leggi(doc)
    return info["modulo"]


@_serializza_pdf
def rispondi(id_, valori):
    """Le risposte date finora, tutte: il foglio le mostra e il file resta quello di partenza. Restituisce le pagine da ridisegnare."""
    campi, info = modulo(id_), _info(id_)
    nuove = compila.pulisci(campi, valori)
    pagine = compila.applica(_doc(id_), campi, nuove, info.get("risposte"))
    info["risposte"] = nuove
    return {"pagine": pagine}


@_serializza_pdf
def compilato(id_, blocca=False):
    """Il PDF con le risposte."""
    import salva_pdf
    info = _info(id_)
    with salva_pdf.apri(info["pdf"], info["nome"]) as doc:
        compila.finale(doc, modulo(id_), info.get("risposte") or {}, blocca)
        return salva_pdf.salva(doc)


def controlli(id_, cosa):
    """Accessibilita' o tipografia (vedi controlla.py), sul documento com'e' ora. Non tiene fermo il lettore per tutto il tempo."""
    doc = _doc(id_)
    return controlla.tipografia(doc) if cosa == "tipografia" else controlla.accessibilita(doc, _info(id_)["doc"].permissions)


@_serializza_pdf
def corretto(id_, richiesta):
    """La copia con titolo, lingua e descrizioni; se c'e' un modulo compilato, con le risposte."""
    import salva_pdf
    info = _info(id_)
    with salva_pdf.apri(info["pdf"], info["nome"]) as doc:
        controlla.correggi(doc, richiesta)
        if info.get("risposte"):
            compila.finale(doc, modulo(id_), info["risposte"], False)
        return salva_pdf.salva(doc)


def _indice(doc):
    """[[livello, titolo, pagina], …]; un indice rovinato non impedisce di leggere."""
    try:
        return [[int(v[0]), " ".join(str(v[1]).split())[:300] or "…", int(v[2]) - 1] for v in doc.get_toc()[:5000] if 0 < int(v[2]) <= len(doc)]
    except Exception:
        return []


@_serializza_pdf
def carica(nome, dati, id_=None, id_busta=None):
    """id_busta: il PDF viene da un .p7m gia' aperto (busta.py), e le firme stanno li'."""
    import salva_pdf
    _pulisci_vecchi()
    buste = busta.buste(id_busta) if id_busta else []
    if not nome.lower().endswith(".pdf"):
        raise ValueError(f"«{nome}»: qui si aprono solo i PDF.")
    doc = salva_pdf.apri(dati, nome)
    fogli = []
    for n in range(len(doc)):
        try:
            r = doc[n].rect
            fogli.append([round(max(r.width, 1), 2), round(max(r.height, 1), 2)])
        except Exception:                        # una pagina rovinata: le altre si leggono
            fogli.append([595, 842])
    meta = doc.metadata or {}
    id_ = id_ or uuid.uuid4().hex[:12]
    if id_ in file_caricati:
        _chiudi(file_caricati[id_])
    file_caricati[id_] = {"nome": nome, "pdf": dati, "primo": dati, "caricato": time.time(), "doc": doc, "buste": buste}
    return {"id": id_, "nome": nome, "pagine": fogli, "indice": _indice(doc), "peso": len(dati), "firmato": bool(buste) or firme.presenti(doc),
            "proprieta": {k: str(meta.get(v) or "")[:500] for k, v in (("titolo", "title"), ("autore", "author"), ("argomento", "subject"), ("creato", "creationDate"), ("programma", "creator"))}}


def solo_firme(id_busta):
    """Un .p7m che non contiene un PDF: non c'e' niente da mostrare, ma le firme si controllano lo stesso."""
    _pulisci_vecchi()
    id_ = uuid.uuid4().hex[:12]
    file_caricati[id_] = {"nome": "", "pdf": None, "caricato": time.time(), "buste": busta.buste(id_busta)}
    return {"id": id_}


def firme_digitali(id_):
    """Chi ha firmato e se il documento e' cambiato dopo (vedi firme.py)."""
    import salva_pdf
    info = _info(id_)
    fuori = firme.controlla_buste(info["buste"])
    if info["pdf"] is not None:
        with _blocco_pdf:
            doc = _doc(id_)
        fuori += firme.controlla(doc, info["pdf"], lambda dati: salva_pdf.apri(dati, info["nome"]), _blocco_pdf)
    info["prove"] = [f.pop("prova", None) for f in fuori]
    for f, prova in zip(fuori, info["prove"]):
        f["verificabile"] = prova is not None
    return fuori


def identita_firme(id_):
    """Con internet, solo quando l'utente lo chiede: chi ha firmato e' davvero lui? (vedi identita.py)"""
    import identita
    if "prove" not in _info(id_):
        firme_digitali(id_)
    return identita.verifica(_info(id_)["prove"])


def immagine(id_, n, zoom):
    """La pagina n come JPEG, con annotazioni e campi compilati."""
    foglio = _disegna(id_, n, zoom)
    if isinstance(foglio, bytes):
        return foglio
    # PyMuPDF a fare il JPEG ci mette dieci volte il tempo del disegno, e scorrendo si vedeva. Pillow e' molto piu' svelto,
    # e lavora fuori dal blocco: intanto si disegna la pagina dopo
    from PIL import Image
    f = io.BytesIO()
    Image.frombuffer("RGB", foglio[:2], foglio[3], "raw", "RGB", foglio[2], 1).save(f, "JPEG", quality=90)
    return f.getvalue()


@_serializza_pdf
def _disegna(id_, n, zoom):
    """(larghezza, altezza, byte per riga, punti); se manca Pillow, direttamente il JPEG."""
    import pymupdf
    p = _pagina(_doc(id_), n)
    z = min(max(float(zoom), .05), 6, 3400 / max(p.rect.width, p.rect.height, 1))
    foglio = p.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
    if not find_spec("PIL"):
        return foglio.tobytes("jpg", jpg_quality=90)
    return foglio.width, foglio.height, foglio.stride, foglio.samples


def _link(p):
    """[[x0, y0, x1, y1, dove, altezza], …]: dove = un indirizzo web o di posta, oppure il numero di una pagina."""
    from pymupdf.utils import getLinkDict
    out, voce, fine = [], p.first_link, time.time() + 1      # non get_links(): con decine di migliaia di link si ferma per minuti
    while voce and len(out) < 3000 and time.time() < fine:
        x, voce = getLinkDict(voce, p.parent), voce.next
        r = x["from"]
        if r.is_empty:
            continue
        if x["kind"] == 2 and str(x.get("uri", "")).lower().startswith(("http://", "https://", "mailto:")):
            dove, y = x["uri"], None
        elif x["kind"] in (1, 4) and isinstance(x.get("page"), int) and 0 <= x["page"] < len(p.parent):
            dove, y = x["page"], round(x["to"].y, 1) if x.get("to") else None
        else:                                    # file sul disco e programmi: un lettore non li apre
            continue
        out.append([*(round(v, 2) for v in r), dove, y])
    return out


@_serializza_pdf
def testo(id_, n):
    """Quello che sta sopra l'immagine: parole da selezionare [[parola, x0, y0, x1, y1, riga], …] e link."""
    import ricercabile
    p = _pagina(_doc(id_), n)
    parole, riga, prima = [], -1, None
    for x0, y0, x1, y1, w, blocco, linea, _ in p.get_text("words")[:20000]:
        if (blocco, linea) != prima:
            riga, prima = riga + 1, (blocco, linea)
        w = w.replace("\xad", "-")                # molti PDF scrivono cosi' il trattino: si vede, ma copiandolo sparirebbe
        parole.append([w, round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2), riga])
    try:
        link = _link(p)
    except Exception:                            # link rovinati: il testo si legge lo stesso
        link = []
    return {"parole": parole, "link": link, "daLeggere": not parole and ricercabile.da_leggere(p)}


def _a_pezzi(id_, da, fai):
    """Le pagine da «da» in poi, finche' non passa troppo tempo: cosi' le altre richieste non restano ferme."""
    doc, fine = _doc(id_), time.time() + PAUSA
    n = max(0, int(da or 0))
    while n < len(doc):
        try:
            basta = fai(_pagina(doc, n), n)
        except Exception:                        # pagina rovinata
            basta = False
        n += 1
        if basta or time.time() > fine:
            break
    return n if n < len(doc) else None


@_serializza_pdf
def cerca(id_, cosa, da=0):
    """{"trovati": [[pagina, [riquadri], riga di testo], …], "segue": pagina da cui continuare o null}."""
    cosa, trovati = "".join(_semplice(c) for c in " ".join(str(cosa or "").split())[:200]), []

    def fai(p, n):
        posti = _trova(p, cosa)
        parole = p.get_text("words") if posti and len(trovati) < 500 else []
        for riquadri in posti:
            q = riquadri[0] if riquadri else [0, 0, 0, 0]
            meta = (q[1] + q[3]) / 2                         # le parole intere vicine, sulla stessa riga
            intorno = [w[4] for w in parole if w[1] < meta < w[3] and w[2] > q[0] - 110 and w[0] < q[2] + 190]
            trovati.append([n, [[round(v, 2) for v in r] for r in riquadri], " ".join(intorno)[:160]])
        return len(trovati) >= MAX_TROVATI
    return {"segue": _a_pezzi(id_, da, fai) if cosa else None, "trovati": trovati}


@_serializza_pdf
def scansioni(id_, da=0):
    """Le pagine fotografate, senza testo."""
    import ricercabile
    pagine = []
    return {"segue": _a_pezzi(id_, da, lambda p, n: ricercabile.da_leggere(p) and pagine.append(n)), "pagine": pagine}


@_serializza_pdf
def riconosci(id_, n):
    """Legge una pagina fotografata. Si parte sempre dal file com'e': quello aperto puo' avere pagine gia' raddrizzate."""
    import ricercabile
    import salva_pdf
    info = _info(id_)
    with salva_pdf.apri(info["pdf"], info["nome"]) as doc:
        if not 0 <= int(n) < len(doc):
            raise ValueError("Pagina inesistente.")
        return {"righe": ricercabile.leggi(doc[int(n)])}


@_serializza_pdf
def rendi_ricercabile(id_, letto):
    """Il PDF con il testo delle scansioni, invisibile: da qui in poi si legge questo."""
    import ricercabile
    import salva_pdf
    info = _info(id_)
    with salva_pdf.apri(info["pdf"], info["nome"]) as doc:
        parole = ricercabile.scrivi(doc, {int(n): righe for n, righe in dict(letto or {}).items()})
        dati = salva_pdf.salva(doc)
    _chiudi(info)
    info["pdf"] = dati
    return dati, {"parole": parole}


def pagine_di_testo(id_, da=None, a=None):
    """([(pagina contata da 1, testo), …], quante pagine ha il documento), per l'assistente."""
    quante = len(_doc(id_))
    try:
        da, a = int(da or 1), int(a or quante)
    except (TypeError, ValueError):
        da = 0
    if not 1 <= da <= a <= quante:
        raise ValueError(f"Pagine non valide: il documento va da 1 a {quante}.")

    def una(n):
        with _blocco_pdf:                        # una alla volta: intanto il lettore continua a mostrare le pagine
            try:
                return _pagina(_doc(id_), n - 1).get_text("text", sort=True)
            except Exception:                    # pagina rovinata
                return ""
    return [(n, una(n)) for n in range(da, a + 1)], quante


def anonimizzato_altrove(id_):
    """Vero se di questo PDF e' stata fatta una copia anonimizzata, e qui c'e' l'originale."""
    info = _info(id_)
    for quale in ("primo", "pdf"):               # prima e dopo aver letto le scansioni
        dati, fatte = info[quale], info.setdefault("impronte", {})
        if quale not in fatte or fatte[quale][0] is not dati:
            fatte[quale] = (dati, originali.impronte(dati))
        if originali.e_un_originale(fatte[quale][1]):
            return True
    return False


def segnaposto(id_):
    """I dati nascosti all'assistente, uguali per tutta la conversazione su questo documento."""
    return _info(id_).setdefault("segnaposto", {})


@_serializza_pdf
def comoda(id_):
    """Solo testo, immagini e tabelle, in una colonna."""
    import lettura
    import salva_pdf
    info = _info(id_)
    with salva_pdf.apri(info["pdf"], info["nome"]) as doc:
        if len(doc) > MAX_COMODA:
            raise ValueError(f"La lettura comoda arriva a {MAX_COMODA} pagine e questo PDF ne ha {len(doc)}: dividilo prima con «Pagine».")
        return lettura.html(doc)[0]


def pdf(id_):
    """Quello da stampare o da passare alle altre pagine: con le risposte, se c'e' un modulo compilato."""
    info = _info(id_)
    return compilato(id_) if info.get("risposte") else info["pdf"]
