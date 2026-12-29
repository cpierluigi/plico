"""Quello che si aggiunge con «Modifica PDF» (testi, immagini, forme, note…) resta modificabile anche dopo aver salvato.

Ogni oggetto aggiunto sta in un pezzo di comandi tutto suo, che comincia con una riga di commento: dentro c'e' com'era fatto.
All'apertura i pezzi riconosciuti si tolgono dalla pagina e tornano oggetti da spostare e cambiare.
- Un commento non cambia l'aspetto del PDF, e se un altro programma riscrive la pagina (o cancella davvero una parte) sparisce
  insieme a quello che descriveva: non resta mai nel file un testo che non si vede piu'.
- L'impronta dei comandi dice se qualcuno li ha toccati: allora restano normale contenuto della pagina.
- Quello che all'apertura non si puo' riprendere perde la sua descrizione al primo salvataggio (dimentica).
"""
import base64
import hashlib
import io
import json
import math
import re
import uuid
import zlib

import timbri

SEGNO, CATALOGO = b"%Plico1 ", "PlicoAggiunte"
TIPI = {"testo", "immagine", "evidenzia", "riquadro", "ellisse", "linea", "tratto", "filigrana"}
NOTE = {"segna", "nota"}
_COMMENTO = re.compile(re.escape(SEGNO) + rb"[A-Za-z0-9+/=]*\r?\n?")
_TESTO = {"font", "dim", "colore", "opacita"}
SERVE = {"testo": _TESTO | {"testo", "righe", "allinea", "interlinea"}, "filigrana": _TESTO - {"dim"} | {"testo", "grandezza", "angolo"}, "immagine": {"opacita"},
         "evidenzia": {"colore"}, "riquadro": {"colore", "spessore"}, "ellisse": {"colore", "spessore"}, "linea": {"colore", "spessore", "punti"},
         "tratto": {"colore", "spessore", "punti"}, "segna": {"colore"}, "nota": {"colore"}}
_NOMI = re.compile(rb"/([^\s/<>\[\]()]+)")


def nuovo_gruppo():
    return uuid.uuid4().hex[:12]


def _foglio(p):
    return [round(float(v), 1) for v in (*p.cropbox, *p.mediabox, p.rotation)]


def _impronta(b):
    return hashlib.md5(b.strip()).hexdigest()


def _chiudi(dati):
    return base64.b64encode(zlib.compress(json.dumps(dati, ensure_ascii=False).encode(), 9))


def _apri(b):
    try:
        dati = json.loads(zlib.decompress(base64.b64decode(b, validate=True), bufsize=1 << 16))
        return dati if isinstance(dati, dict) and isinstance(dati.get("c"), dict) else None
    except (ValueError, zlib.error):
        return None


def _numero(v):
    return isinstance(v, (int, float)) and math.isfinite(v) and abs(v) < 1e6


def _buono(c):
    """Il file puo' averlo scritto chiunque: si riprende solo un oggetto fatto come quelli della pagina web."""
    def lista(v, vale, minimo=0):
        return isinstance(v, list) and minimo <= len(v) <= 20000 and all(vale(x) for x in v)
    coppia = lambda q: lista(q, _numero, 2) and len(q) == 2
    tipo = c.get("tipo")
    if tipo not in SERVE or SERVE[tipo] - set(c) or tipo != "filigrana" and not (lista(c.get("rect"), _numero, 4) and len(c["rect"]) == 4):
        return False
    for k, v in c.items():
        if k in ("colore", "riempi", "timbroColore"):
            bene = v is None and k == "riempi" or isinstance(v, str) and re.fullmatch("#[0-9a-fA-F]{6}", v)
        elif k == "rect":
            bene = True
        elif k == "punti":
            bene = lista(v, coppia, 2)
        elif k == "righe":
            bene = lista(v, lambda x: isinstance(x, str))
        elif k in ("testo", "font", "timbro"):
            bene = isinstance(v, str)
        elif k in ("dim", "opacita", "allinea", "interlinea", "spessore", "grandezza", "angolo", "giro", "punta", "passo", "prima"):
            bene = _numero(v)
        else:
            bene = v is None or isinstance(v, (str, bool)) or _numero(v)
        if not bene:
            return False
    return True


def metti(p, c, disegna, gruppo=None, casa=True, prima=b"", dietro=False):
    """Chiama disegna() e raccoglie i comandi che ha aggiunto in un pezzo solo, tra «prima» (un giro…) e il suo ripristino.
    gruppo: l'oggetto si potra' riprendere; e' lo stesso in tutte le pagine in cui si ripete. casa: questa e' la sua pagina."""
    doc = p.parent
    vecchi = p.get_contents()
    disegna()
    tutti = p.get_contents()
    nuovi = [x for x in tutti if x not in vecchi]
    if not nuovi:
        return
    corpo = b"q " + prima + b"\n" + b"\n".join(doc.xref_stream(x) or b"" for x in nuovi) + b"\nQ\n"
    testa = b""
    if gruppo and c.get("tipo") in TIPI:
        dati = {"c": {k: v for k, v in c.items() if k not in ("uid", "pagina", "immagine")}, "h": _impronta(corpo), "k": gruppo, "casa": casa, "f": _foglio(p)}
        testa = SEGNO + _chiudi(dati) + b"\n"
        doc.xref_set_key(doc.pdf_catalog(), CATALOGO, "1")
    x = doc.get_new_xref()
    doc.update_object(x, "<<>>")
    doc.update_stream(x, testa + corpo)
    vecchi = [v for v in tutti if v not in nuovi]
    in_ordine = [x, *vecchi] if dietro else [*vecchi, x]
    doc.xref_set_key(p.xref, "Contents", "[" + " ".join(f"{v} 0 R" for v in in_ordine) + "]")


def segna_nota(p, a, c, gruppo):
    """Lo stesso per sottolineature, barrature e note, che sono annotazioni."""
    import pymupdf
    doc = p.parent
    dati = {"c": {k: v for k, v in c.items() if k not in ("uid", "pagina", "testo")}, "k": gruppo, "f": _foglio(p), "r": doc.xref_get_key(a.xref, "Rect")[1]}
    doc.xref_set_key(a.xref, "PlicoOggetto", pymupdf.get_pdf_str(_chiudi(dati).decode()))
    doc.xref_set_key(doc.pdf_catalog(), CATALOGO, "1")


def _immagine(doc, p, corpo):
    """L'immagine disegnata da quei comandi, come la vuole la pagina web; None se non si puo'."""
    import pymupdf
    from oggetti import _Risorse
    m = re.search(rb"/(\S+)\s+Do\b", corpo)
    x = _Risorse(doc, p.xref).oggetto(m[1]) if m else 0
    if not x or doc.xref_get_key(x, "Subtype")[1] != "/Image":
        return None
    d = doc.extract_image(x)
    if d and d["ext"] in ("jpeg", "png") and not d.get("smask") and d.get("colorspace") == 3:
        return f"data:image/{d['ext']};base64," + base64.b64encode(d["image"]).decode(), d["width"], d["height"]
    k = pymupdf.Pixmap(doc, x)
    if k.colorspace is None or k.colorspace.n != 3:
        k = pymupdf.Pixmap(pymupdf.csRGB, k)
    if d and d.get("smask"):
        m = pymupdf.Pixmap(doc, d["smask"])
        if (m.width, m.height) != (k.width, k.height):
            from PIL import Image
            grigi = Image.frombytes("L", (m.width, m.height), m.samples).resize((k.width, k.height))
            m = pymupdf.Pixmap(pymupdf.csGRAY, k.width, k.height, grigi.tobytes(), False)
        k = pymupdf.Pixmap(pymupdf.Pixmap(k, 0) if k.alpha else k, m)
    return "data:image/png;base64," + base64.b64encode(k.tobytes("png")).decode(), k.width, k.height


def _trova(doc):
    """[(pagina, comandi o annotazione, dati, corpo)] di tutti gli oggetti ancora intatti."""
    out = []
    for n in range(len(doc)):
        p = doc[n]
        foglio = _foglio(p)
        for x in p.get_contents():
            b = doc.xref_stream(x) or b""
            if not b.startswith(SEGNO):
                continue
            riga, _, corpo = b.partition(b"\n")
            dati = _apri(riga[len(SEGNO):].strip())
            if dati and dati.get("h") == _impronta(corpo) and dati.get("f") == foglio and dati["c"].get("tipo") in TIPI and _buono(dati["c"]):
                out.append((n, x, dati, corpo))
        for a in p.annots() or []:
            t, v = doc.xref_get_key(a.xref, "PlicoOggetto")
            dati = _apri(v.encode("latin-1", "replace")) if t == "string" else None
            if dati and dati.get("f") == foglio and dati.get("r") == doc.xref_get_key(a.xref, "Rect")[1] and dati["c"].get("tipo") in NOTE and _buono(dati["c"]):
                if dati["c"]["tipo"] == "nota":
                    dati["c"]["testo"] = a.info.get("content") or ""
                out.append((n, a, dati, None))
    return out


def _alleggerisci(doc, p, via):
    """Toglie dalle risorse della pagina caratteri e immagini che usavano solo i pezzi tolti: altrimenti resterebbero nel file."""
    from oggetti import _Risorse
    resta = {n for x in p.get_contents() for n in _NOMI.findall(doc.xref_stream(x) or b"")}
    nomi = {n for corpo in via for n in _NOMI.findall(corpo)} - resta
    dove = _Risorse(doc, p.xref).posto
    if not nomi or not dove:
        return
    x, dentro = dove
    mie = doc.get_new_xref()                               # risorse solo di questa pagina: le altre possono usare le stesse
    doc.update_object(mie, doc.xref_get_key(x, "Resources")[1] if dentro else doc.xref_object(x, compressed=True))
    for tipo in ("Font", "XObject", "ExtGState"):
        t, v = doc.xref_get_key(mie, tipo)
        if t == "xref":
            doc.xref_set_key(mie, tipo, doc.xref_object(int(v.split()[0]), compressed=True))
        elif t != "dict":
            continue
        for n in nomi & set(_NOMI.findall(doc.xref_get_key(mie, tipo)[1].encode("latin-1", "replace"))):
            if doc.xref_get_key(mie, f"{tipo}/{n.decode('latin-1')}")[0] == "xref":
                doc.xref_set_key(mie, f"{tipo}/{n.decode('latin-1')}", "null")
    doc.xref_set_key(p.xref, "Resources", f"{mie} 0 R")


def riprendi(doc):
    """Toglie dalle pagine gli oggetti aggiunti e li restituisce: {"oggetti", "filigrana", "immagini"}, None se non ce ne sono."""
    if not aveva(doc) or doc.get_sigflags() == 3:
        return None
    gruppi = {}
    for voce in _trova(doc):
        gruppi.setdefault(voce[2]["k"], []).append(voce)
    tot, oggetti, filigrana, immagini, tolti, messe = len(doc), [], None, {}, {}, {}
    for voci in gruppi.values():
        c, pagine = dict(voci[0][2]["c"]), sorted({v[0] for v in voci})
        if len(pagine) != len(voci) or c["tipo"] == "filigrana" and filigrana:
            continue
        # un oggetto ripetuto si riprende solo se c'e' in tutte le pagine in cui doveva stare
        ripeti = c.get("ripeti") if c["tipo"] in ("testo", "immagine") else None
        casa = next((v for v in voci if v[2].get("casa")), voci[0])
        if c["tipo"] != "filigrana" and pagine != {"tutte": list(range(tot)), "dopo": list(range(casa[0], tot))}.get(ripeti, [casa[0]]):
            continue
        c = dict(casa[2]["c"])
        if c["tipo"] == "immagine" and not timbri.e_un_timbro(c):      # un timbro la pagina web se lo ridisegna
            presa = _immagine(doc, doc[casa[0]], casa[3])
            if not presa:
                continue
            nome = messe.setdefault(presa[0], f"r{len(messe)}")
            immagini[nome] = {"src": presa[0], "w": presa[1], "h": presa[2]}
            c["immagine"] = nome
        if c["tipo"] == "filigrana":
            filigrana = {**c, "tipo": "testo", "pagine": "tutte" if len(pagine) == tot else pagine}
        else:
            oggetti.append({**c, "pagina": casa[0]})
        for n, x, _, corpo in voci:
            tolti.setdefault(n, []).append((x, corpo))
    if not tolti:
        return None
    for n, voci in tolti.items():
        p = doc[n]
        note = {x.xref for x, corpo in voci if corpo is None}
        for x in note:
            p.delete_annot(next(a for a in p.annots() if a.xref == x))
        via = {x: corpo for x, corpo in voci if corpo is not None}
        if via:
            doc.xref_set_key(p.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in p.get_contents() if x not in via) + "]")
            p = doc.reload_page(p)
            _alleggerisci(doc, p, via.values())
    return {"oggetti": oggetti, "filigrana": filigrana, "immagini": immagini}


def aveva(doc):
    """Vero se il PDF aperto aveva oggetti aggiunti qui: anche solo toglierli e' una modifica."""
    return doc.xref_get_key(doc.pdf_catalog(), CATALOGO)[1] == "1"


def dimentica(doc):
    """Gli oggetti aggiunti diventano normale contenuto delle pagine (Pulisci, Anonimizza e quello che «Modifica» non ha ripreso)."""
    if doc.xref_get_key(doc.pdf_catalog(), CATALOGO)[0] == "null":
        return
    for p in doc:
        for x in p.get_contents():
            b = doc.xref_stream(x) or b""
            if SEGNO in b:                                 # un altro programma puo' aver riunito i pezzi
                doc.update_stream(x, _COMMENTO.sub(b"", b))
        for a in p.annot_xrefs():
            if doc.xref_get_key(a[0], "PlicoOggetto")[0] != "null":
                doc.xref_set_key(a[0], "PlicoOggetto", "null")
    doc.xref_set_key(doc.pdf_catalog(), CATALOGO, "null")
