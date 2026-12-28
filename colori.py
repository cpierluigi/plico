"""I colori veri delle scritte: nero da stampa, CMYK, tinte piatte (Pantone). A schermo sono tutti RGB, ma in tipografia no:
una riga riscritta in RGB non uscirebbe uguale alle vicine. Qui si trova il comando con cui il PDF colora una riga, per riusarlo.

Una tinta e' (spazio, valori, comando): spazio come sta scritto nel PDF, None per i comandi g, rg e k.
"""
import hashlib
import re
from collections import namedtuple

NERO = (None, (0.0,), b"g")                                # senza un comando di colore si scrive in nero
Vero = namedtuple("Vero", "rgb tinta")                     # un colore da usare al posto di (r, g, b)
_DISPOSITIVI = {"/DeviceGray", "/DeviceRGB", "/DeviceCMYK", "/G", "/RGB", "/CMYK"}
_RGB_SCRITTO = re.compile(rb"(?m)^[\d. ]+ RG\n[\d. ]+ rg\n")


def cambia(tinta, op, a, risorse):
    """La tinta dopo un comando di colore per il riempimento. None: non la so rifare (sfumature, comandi strani)."""
    if op in (b"g", b"rg", b"k"):
        n = {b"g": 1, b"rg": 3, b"k": 4}[op]
        return (None, tuple(a[-n:]), op) if len(a) >= n else None
    if op == b"cs":
        nome = a[-1].decode("latin-1") if a and isinstance(a[-1], bytes) else ""
        spazio = "/" + nome if "/" + nome in _DISPOSITIVI else risorse.spazio(a[-1]) if nome and nome != "Pattern" else None
        return (spazio, None, b"scn") if spazio else None
    if op in (b"sc", b"scn"):
        buoni = tinta and tinta[0] and a and all(isinstance(x, float | int) for x in a)
        return (tinta[0], tuple(a), b"scn") if buoni else None
    return tinta


def _numeri(valori):
    return b" ".join((b"%.6f" % v).rstrip(b"0").rstrip(b".") or b"0" for v in valori)


def _comando(tinta, p):
    """Il comando per la pagina p, che se serve impara lo spazio di colore."""
    import oggetti
    spazio, valori, op = tinta
    if spazio is None:
        return _numeri(valori) + b" " + op
    if spazio not in _DISPOSITIVI:
        nome = "Plico" + hashlib.md5(spazio.encode()).hexdigest()[:8]
        oggetti._Risorse(p.parent, p.xref).metti_spazio(nome, spazio)
        spazio = "/" + nome
    return spazio.encode("latin-1") + b" cs " + _numeri(valori) + b" scn"


def _a_schermo(p, comandi):
    """Che colore si vede con ognuno: lo dice MuPDF disegnandoli davvero, al posto del contenuto della pagina, che poi torna com'era."""
    doc = p.parent
    prima, x = doc.xref_get_key(p.xref, "Contents"), doc.get_new_xref()
    doc.update_object(x, "<<>>")
    q = p.cropbox
    doc.update_stream(x, b"\n".join(b"q %s %.3f %.3f 1 1 re f Q" % (c, q.x0 + 2, q.y0 + 2) for c in comandi))
    try:
        doc.xref_set_key(p.xref, "Contents", f"{x} 0 R")
        visti = [d["fill"] for d in p.get_drawings() if d.get("fill")]
    finally:
        doc.xref_set_key(p.xref, "Contents", prima[1])
        doc.update_stream(x, b"")                            # nessuno la usa piu': al salvataggio sparisce
    return visti if len(visti) == len(comandi) else [None] * len(comandi)


def tinte(p, righe, quali):
    """{indice: tinta} per le righe di modifica._righe indicate: solo quelle di cui sono sicuro.
    Su un PDF rovinato nessuna: la riga si riscrive lo stesso, in RGB."""
    try:
        return _tinte(p, righe, quali)
    except Exception:
        return {}


def _tinte(p, righe, quali):
    import oggetti
    quali = [k for k in quali if 0 <= k < len(righe)]
    if not quali:
        return {}
    corse = oggetti.corse_con_tinte(p)
    candidate = {}
    for k in quali:
        r = righe[k]
        sue = [(x > r["x"] + 1, abs(x - r["x"]), t) for (x, y), (a, b), t in corse
               if a > 0 and abs(b) < 1e-3 * a and abs(y - r["base"]) < .45 * r["dim"] and x < r["rect"][2]]
        candidate[k] = list(dict.fromkeys(t for _, _, ts in sorted(sue, key=lambda v: v[:2]) for t in ts if t and t[1] is not None))
    tutte = list(dict.fromkeys(t for v in candidate.values() for t in v))
    if not tutte:
        return {}
    visti = dict(zip(tutte, _a_schermo(p, [_comando(t, p) for t in tutte])))
    out = {}
    for k, v in candidate.items():
        voluto = [int(righe[k]["colore"][i:i + 2], 16) for i in (1, 3, 5)]
        for t in v:
            if visti[t] and all(abs(c * 255 - w) < 2 for c, w in zip(visti[t], voluto)):
                out[k] = t
                break
    return out


def _percento(v):
    return f"{round(100 * v, 1):g}".replace(".", ",") + "%"


def descrivi(doc, tinta):
    """Il colore da stampa in parole; "" se e' un normale RGB."""
    spazio, valori, op = tinta
    n = {b"g": 1, b"rg": 3, b"k": 4}.get(op) or {"/DeviceGray": 1, "/G": 1, "/DeviceCMYK": 4, "/CMYK": 4}.get(spazio, 0)
    if not n:
        testo = doc.xref_object(int(spazio.split()[0]), compressed=True) if re.fullmatch(r"\d+ 0 R", spazio) else spazio
        nome = lambda t: re.sub(r"#([0-9a-fA-F]{2})", lambda m: chr(int(m[1], 16)), t)
        if m := re.match(r"\[\s*/Separation\s*/([^\s/\[\]<>()]+)", testo):
            return f"tinta piatta «{nome(m[1])}» {_percento(valori[0])}"
        if m := re.match(r"\[\s*/DeviceN\s*\[([^\]]*)\]", testo):
            nomi = [nome(x) for x in re.findall(r"/([^\s/]+)", m[1])]
            return "tinte piatte " + ", ".join(f"«{a}» {_percento(v)}" for a, v in zip(nomi, valori))
        if m := re.match(r"\[\s*/ICCBased\s*(\d+) 0 R", testo):
            n = int(doc.xref_get_key(int(m[1]), "N")[1] or 0)
    if n == 4 and len(valori) == 4:
        return "CMYK " + " / ".join(_percento(v)[:-1] for v in valori)
    if n == 1:
        return "solo nero " + _percento(1 - valori[0])
    return ""


def scrivi(tw, p, colore, **altro):
    """TextWriter.write_text che accetta anche un colore Vero."""
    if not isinstance(colore, Vero):
        return tw.write_text(p, color=colore, **altro)
    tw.write_text(p, color=colore.rgb, **altro)
    comando = _comando(colore.tinta, p) + b"\n"             # adesso, e non prima: togliendo le righe le risorse si ripuliscono
    doc, x = p.parent, p.get_contents()[-1]
    nuovo, quanti = _RGB_SCRITTO.subn(lambda _: comando, doc.xref_stream(x), count=1)
    if quanti:
        doc.update_stream(x, nuovo)
