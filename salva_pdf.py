"""Salvataggio sicuro dei PDF creati dal programma.

Perche' serve: MuPDF 1.28 (PyMuPDF 2.3) ha un difetto. Se un documento appena modificato
(cancellazione dei dati, unione di pagine...) viene salvato con garbage>=2, cioe' rinumerando
gli oggetti, alcuni riferimenti possono finire sull'oggetto sbagliato: per esempio il profilo
colore (ICC) del logo in alto punta a un'altra immagine. MuPDF il file lo legge lo stesso,
altri lettori PDF no, e mostrano «Si è verificato un errore su questa pagina».

Come si evita: 1) primo salvataggio SENZA rinumerare (garbage=1 toglie gia' gli oggetti non
usati, quindi anche il testo cancellato); 2) riapro quel file e lo compatto: su un file appena
aperto la rinumerazione e' corretta; 3) controllo i riferimenti e, se qualcosa non torna, uso
il primo salvataggio o riparo il difetto conosciuto (file gia' rovinati in ingresso).
"""
import io
import re


class Scaduto(ValueError):
    """Il server non ha piu' il PDF (un'ora di pausa, o programma riavviato): la pagina lo rimanda da sola (bozze.js)."""
    def __init__(self):
        super().__init__("Il file caricato è scaduto (dura un'ora): caricalo di nuovo.")


class ServePassword(ValueError):
    """La pagina chiede la password e rimanda il PDF aperto (password.js)."""


def apri(dati, nome=None):
    """Apre un PDF con messaggi chiari in italiano: file rovinato o non PDF, password, nessuna pagina."""
    import pymupdf
    chi = f"«{nome}»" if nome else "Il file"
    try:
        doc = pymupdf.open(stream=dati, filetype="pdf")
        if not doc.needs_pass and len(doc):
            doc.load_page(len(doc) - 1)                       # l'elenco delle pagine puo' essere rovinato
    except Exception:
        raise ValueError(f"{chi} non è un PDF valido oppure è rovinato: aprilo, salvalo di nuovo come PDF e riprova.")
    if doc.needs_pass:
        doc.close()
        raise ServePassword(f"{chi} è protetto da password: riaprilo e scrivi la password.")
    if len(doc) == 0:
        doc.close()
        raise ValueError(f"{chi} non contiene pagine.")
    return doc


def _elenco(doc, chiave):
    """I riferimenti di un elenco del catalogo, scritto li' o in un oggetto a parte."""
    tipo, v = doc.xref_get_key(doc.pdf_catalog(), chiave)
    if tipo == "xref":
        v = doc.xref_object(int(v.split()[0]), compressed=True)
    return re.findall(_RIF, v) if tipo in ("array", "xref") else []


def livelli_del_pdf(doc):
    """[(oggetto, nome, acceso)] come dice il file. get_ocgs di PyMuPDF dice «acceso» anche per livelli che nel file sono spenti."""
    spenti, accesi = set(_elenco(doc, "OCProperties/D/OFF")), set(_elenco(doc, "OCProperties/D/ON"))
    base = doc.xref_get_key(doc.pdf_catalog(), "OCProperties/D/BaseState")[1] != "/OFF"
    return [(int(x), doc.xref_get_key(int(x), "Name")[1], x not in spenti if base else x in accesi) for x in _elenco(doc, "OCProperties/OCGs")
            if 0 < int(x) < doc.xref_length()]


def _distingui_livelli(doc):
    """Il salvataggio fonde gli oggetti identici: di due livelli omonimi, uno acceso e uno spento, ne resterebbe uno solo.
    A quelli spenti che hanno un omonimo acceso si aggiunge un numero."""
    import pymupdf
    livelli = livelli_del_pdf(doc)
    accesi, tutti = {nome for _, nome, a in livelli if a}, {nome for _, nome, _ in livelli}
    for x, nome, acceso in livelli:
        if not acceso and nome in accesi:
            nuovo = next(f"{nome} ({k})" for k in range(2, 100_000) if f"{nome} ({k})" not in tutti)
            tutti.add(nuovo)
            doc.xref_set_key(x, "Name", pymupdf.get_pdf_str(nuovo))


def copia_pagine(uscita, sorgente, **quali):
    """insert_pdf, ma i livelli restano: senza, quello che nel PDF era spento diventerebbe visibile."""
    import pymupdf
    inizio, livelli = uscita.xref_length(), livelli_del_pdf(sorgente)
    if not livelli:
        uscita.insert_pdf(sorgente, **quali)
        return
    # due livelli possono avere lo stesso nome: durante la copia il nome e' il loro numero
    segno = {f"livello-{x}": (x, nome, acceso) for x, nome, acceso in livelli}
    try:
        for k, (x, _, _) in segno.items():
            sorgente.xref_set_key(x, "Name", f"({k})")
        uscita.insert_pdf(sorgente, **quali)
    finally:
        for x, nome, _ in livelli:
            sorgente.xref_set_key(x, "Name", pymupdf.get_pdf_str(nome))
    nuovi = [x for x in range(inizio, uscita.xref_length()) if uscita.xref_get_key(x, "Type")[1] == "/OCG"]
    if not nuovi:
        return
    tutti = _elenco(uscita, "OCProperties/OCGs") + [str(x) for x in nuovi]
    spenti = _elenco(uscita, "OCProperties/D/OFF")
    for x in nuovi:
        _, nome, acceso = segno.get(uscita.xref_get_key(x, "Name")[1], (0, "", True))
        uscita.xref_set_key(x, "Name", pymupdf.get_pdf_str(nome))
        if not acceso:
            spenti.append(str(x))
    scrivi = lambda v: "[" + " ".join(f"{x} 0 R" for x in v) + "]"
    if uscita.xref_get_key(uscita.pdf_catalog(), "OCProperties/D")[0] == "null":
        uscita.xref_set_key(uscita.pdf_catalog(), "OCProperties", f"<</OCGs{scrivi(tutti)}/D<</OFF{scrivi(spenti)}/Order{scrivi(tutti)}>>>>")
    else:
        uscita.xref_set_key(uscita.pdf_catalog(), "OCProperties/OCGs", scrivi(tutti))
        uscita.xref_set_key(uscita.pdf_catalog(), "OCProperties/D/OFF", scrivi(spenti))


def sana(doc, nome=None):
    """Lo stesso PDF senza gli oggetti mancanti o scritti male che nessuna pagina usa: i lettori li ignorano,
    ma chi passa in rassegna tutto il file ci si ferma sopra."""
    dati = scrivi(doc, garbage=1)
    doc.close()
    return apri(dati, nome)


_RIF = r"(\d+)\s+0\s+R"


def _oggetto(doc, x):
    try:
        if 0 < x < doc.xref_length():
            return doc.xref_object(x, compressed=True)
    except Exception:
        pass
    return None


def _e_icc(doc, x):
    o = _oggetto(doc, x)
    return o is not None and doc.xref_is_stream(x) and re.search(r"/N\s*\d", o) is not None \
        and "/Subtype/Image" not in o and "/Subtype/Form" not in o


def _e_immagine(doc, x):
    o = _oggetto(doc, x)
    return o is not None and doc.xref_is_stream(x) and "/Subtype/Image" in o


def _e_xobject(doc, x):
    o = _oggetto(doc, x)
    return o is not None and doc.xref_is_stream(x) and re.search(r"/Subtype\s*/(Image|Form|PS)", o) is not None


def _e_font(doc, x):
    o = _oggetto(doc, x)
    return o is not None and "/Type/Font" in o.replace(" ", "")


def _dizionario(testo, chiave):
    """Il contenuto del dizionario diretto /chiave<< ... >> (con i dizionari annidati)."""
    m = re.search(r"/" + chiave + r"\s*<<", testo)
    if not m:
        return None
    i, livello = m.end(), 1
    while i < len(testo) and livello:
        if testo.startswith("<<", i):
            livello += 1; i += 2
        elif testo.startswith(">>", i):
            livello -= 1; i += 2
        else:
            i += 1
    return testo[m.end():i - 2]


def problemi(doc):
    """Elenco (oggetto, descrizione) dei riferimenti che puntano a un oggetto del tipo sbagliato."""
    trovati = []
    for x in range(1, doc.xref_length()):
        o = _oggetto(doc, x)
        if not o:
            continue
        for m in re.finditer(r"/ICCBased\s+" + _RIF, o):
            if not _e_icc(doc, int(m.group(1))):
                trovati.append((x, f"profilo colore {m.group(1)} non valido"))
        for m in re.finditer(r"/SMask\s+" + _RIF, o):
            if not _e_immagine(doc, int(m.group(1))):
                trovati.append((x, f"maschera {m.group(1)} non valida"))
        for chiave, giusto, nome in (("XObject", _e_xobject, "oggetto grafico"), ("Font", _e_font, "carattere")):
            d = _dizionario(o, chiave)
            if d:
                for m in re.finditer(r"/[^\s/<>\[\]()]+\s+" + _RIF, d):
                    if not giusto(doc, int(m.group(1))):
                        trovati.append((x, f"{nome} {m.group(1)} non valido"))
    return trovati


def _ripara(doc):
    """Ripara il difetto conosciuto: gruppo di trasparenza con profilo colore sbagliato.
    Il profilo del gruppo e' facoltativo: tolto quello, la pagina si vede uguale."""
    riparati = 0
    for x in range(1, doc.xref_length()):
        o = _oggetto(doc, x)
        if not o or "/Group" not in o:
            continue
        m = re.search(r"/CS\s*\[\s*/ICCBased\s+" + _RIF + r"\s*\]", o)
        if m and not _e_icc(doc, int(m.group(1))):
            doc.xref_set_key(x, "Group/CS", "null")
            riparati += 1
    return riparati


class _Blocco(io.BytesIO):
    """Il PDF scritto in memoria da MuPDF tutto insieme: vedi scrivi()."""
    def __init__(self):
        from pymupdf import mupdf
        super().__init__()
        self.buffer = mupdf.fz_new_buffer(1 << 20)
        self.uscita = mupdf.FzOutput(self.buffer)


def scrivi(doc, **opzioni):
    """Come doc.tobytes(), ma fino a 15 volte piu' veloce nei documenti lunghi: tobytes passa a Python pochi byte per volta,
    milioni di volte. Se una versione nuova di PyMuPDF cambia questa parte, si torna a tobytes."""
    import pymupdf
    nuova = getattr(pymupdf, "JM_new_output_fileptr", None)
    if nuova is None:
        return doc.tobytes(**opzioni)
    if not hasattr(nuova, "di_prima"):
        def scegli(dove):
            return dove.uscita if isinstance(dove, _Blocco) else nuova(dove)
        scegli.di_prima = nuova
        pymupdf.JM_new_output_fileptr = scegli
    dove = _Blocco()
    doc.save(dove, **opzioni)
    dati = pymupdf.mupdf.fz_buffer_extract_copy(dove.buffer)
    return dati if dati[:1024].find(b"%PDF-") >= 0 else doc.tobytes(**opzioni)


def salva(doc, **opzioni):
    """Restituisce i byte del PDF. opzioni = quelle di tobytes per il salvataggio finale
    (garbage=4 e deflate=True se non indicate)."""
    import pymupdf
    opzioni.setdefault("garbage", 4)
    opzioni.setdefault("deflate", True)
    _distingui_livelli(doc)
    primo = scrivi(doc, garbage=1, deflate=True)
    candidati = []
    with pymupdf.open(stream=primo, filetype="pdf") as d:
        candidati.append(scrivi(d, **opzioni))
    candidati.append(primo)
    for dati in candidati:
        with pymupdf.open(stream=dati, filetype="pdf") as d:
            if not problemi(d):
                return dati
    # anche il primo salvataggio ha riferimenti sbagliati: il file arrivava gia' rovinato
    with pymupdf.open(stream=candidati[0], filetype="pdf") as d:
        _ripara(d)
        return scrivi(d, **opzioni)
