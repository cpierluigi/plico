"""«Copia» e «Incolla» di quello che c'e' gia' nel PDF: solo gli oggetti scelti di una pagina, da mettere su un'altra o in un altro programma.

La pagina web manda un «pezzo»: {da: pagina del file di partenza, codici: quelli di oggetti.py, figure: indici delle immagini,
mossi: dove sono adesso (mosse.py), vista: la parte del foglio che occupano, rect: dove vanno}. Resta fatto di linee e di lettere:
ingrandito non si sgrana. Del resto della pagina non viene copiato niente, neanche nascosto.
"""
import base64
import re

ORLO = 2                                                     # quanto si prende intorno: lo spessore delle linee esce dal riquadro


def _numeri(v, quanti):
    import math
    v = [float(x) for x in v or []]
    if len(v) != quanti or not all(math.isfinite(x) and abs(x) < 1e6 for x in v):
        raise ValueError("Quello che hai copiato non è valido: copialo di nuovo.")
    return v


def isola(m, id_, q):
    """(documento, numero di pagina) con solo gli oggetti del pezzo q. m = il modulo modifica."""
    import mosse
    import oggetti
    doc = m._apri(id_)
    p = m._pagina(doc, q.get("da", -1))
    m._niente_in_sospeso(p)
    scelti = {str(k) for k in q.get("codici") or [] if re.fullmatch(r"[dgr]\d{1,9}(\.\d{1,5})?", str(k))}
    info = m._figure(p) if q.get("figure") else []
    scelti |= set(oggetti.immagini(p, [info[int(n)]["rect"] for n in q.get("figure") or [] if 0 <= int(n) < len(info)]))
    mossi = {k: v for k, v in (q.get("mossi") or {}).items() if k in scelti}
    trovati, _, _, corse = oggetti._leggi_pagina(p)
    if trovati is None:
        raise ValueError("Questa pagina ha troppi disegni per copiarne solo una parte.")
    basi = {k.split(".")[0] for k in scelti}
    righe = m._righe(p) if any(k[0] == "r" for k in basi) else []
    via = [f"d{n}" for n in range(len(trovati)) if f"d{n}" not in scelti]
    via += [k for k in basi if k[0] in "gr" and k not in scelti]                 # e' scelta solo una sua copia
    restano = set()
    for tipo, linee in (("g", oggetti._girate(p)), ("r", oggetti._dritte(righe))):
        for quali, sue in oggetti._gruppi(linee, corse):
            if any(f"{tipo}{k}" in basi for k in quali):
                restano |= sue
    testi = oggetti.testi_mossi(p, mossi, righe, via)
    posti = mosse.istanze(mossi, via)
    p = oggetti._riscrivi(p, {int(k[1:]) for k in via if k[0] == "d" and k not in posti}, {int(k[1:]): v for k, v in posti.items() if k[0] == "d"},
                          corse_via=set(range(len(corse))) - restano)
    p = oggetti.sposta_testi(p, testi)
    p.clean_contents(sanitize=True)                          # tiene solo caratteri e immagini che servono: il resto non deve seguire il pezzo
    return doc, p.number


def _con_orlo(q):
    """(parte da prendere, dove metterla), con un po' di margine."""
    import pymupdf
    v, r = _numeri(q.get("vista"), 4), _numeri(q.get("rect") or q.get("vista"), 4)
    kx, ky = (r[2] - r[0]) / max(v[2] - v[0], .01), (r[3] - r[1]) / max(v[3] - v[1], .01)
    return (pymupdf.Rect(v[0] - ORLO, v[1] - ORLO, v[2] + ORLO, v[3] + ORLO),
            pymupdf.Rect(r[0] - ORLO * kx, r[1] - ORLO * ky, r[2] + ORLO * kx, r[3] + ORLO * ky))


def metti(m, id_, p, q):
    """Disegna il pezzo q sulla pagina p di un altro documento."""
    vista, dove = _con_orlo(q)
    doc, n = isola(m, id_, q)
    foglio = doc[n].rect
    dentro = vista & foglio                                  # quello che esce dal foglio non si puo' prendere: il resto non si deforma
    if dentro.is_empty or dove.is_empty:
        return
    kx, ky = dove.width / vista.width, dove.height / vista.height
    dove = type(dove)(dove.x0 + (dentro.x0 - vista.x0) * kx, dove.y0 + (dentro.y0 - vista.y0) * ky,
                      dove.x1 - (vista.x1 - dentro.x1) * kx, dove.y1 - (vista.y1 - dentro.y1) * ky)
    p.show_pdf_page(dove, doc, n, clip=dentro, keep_proportion=False)


def foto(m, id_, q):
    """Il pezzo come immagine trasparente, per mostrarlo sul foglio mentre lo si sposta. Comprende l'orlo."""
    import pymupdf
    vista = _con_orlo({**q, "rect": None})[0]
    doc, n = isola(m, id_, q)
    z = max(.2, min(m._num(q.get("zoom"), .3, 6, 2.5), 2400 / max(vista.width, vista.height, 1)))
    # su una pagina vuota grande come il pezzo: quello che sporge dal foglio resta al suo posto
    with pymupdf.open() as d:
        p = d.new_page(width=max(vista.width, 1), height=max(vista.height, 1))
        dentro = vista & doc[n].rect
        if not dentro.is_empty:
            p.show_pdf_page(dentro + (-vista.x0, -vista.y0, -vista.x0, -vista.y0), doc, n, clip=dentro, keep_proportion=False)
        pix = p.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=True)
    return {"img": base64.b64encode(pix.tobytes("png")).decode(), "w": vista.width, "h": vista.height}


def ritratto(m, id_, r):
    """Quello che e' stato copiato, come immagine PNG su fondo bianco da incollare in un altro programma.
    r["oggetti"]: come per crea, con le misure gia' contate dall'angolo di un foglio di r["misura"] punti."""
    import pymupdf
    larga, alta = _numeri(r.get("misura"), 2)
    with pymupdf.open() as d:
        d.new_page(width=max(larga, 4), height=max(alta, 4))
        vuoto = m.carica("copia.pdf", d.tobytes())["id"]
    try:
        doc = m._costruisci(vuoto, {"oggetti": [{**c, "pagina": 0} for c in r.get("oggetti") or []], "immagini": r.get("immagini"), "sorgente": id_})[0]
        z = min(300 / 72, 4000 / max(larga, alta, 1))
        return doc[0].get_pixmap(matrix=pymupdf.Matrix(z, z)).tobytes("png")
    finally:
        m.file_caricati.pop(vuoto, None)
