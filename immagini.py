"""PDF <-> immagini, tutto su questo PC.
- da_pdf: ogni pagina diventa un'immagine JPG o PNG (zip se le pagine sono piu' di una)
- a_pdf:  le foto (gia' raddrizzate nella pagina web) diventano un PDF, una per pagina
"""
import io
import zipfile

QUALITA = {"schermo": 110, "buona": 200, "stampa": 300}
A4 = (595.28, 841.89)


def da_pdf(nome, dati, qualita="buona", formato="jpg"):
    import salva_pdf
    doc = salva_pdf.apri(dati, nome)
    try:
        return da_documento(doc, nome.rsplit(".", 1)[0], qualita, formato)
    finally:
        doc.close()


def da_documento(doc, base, qualita="buona", formato="jpg", sola=None):
    """Le pagine di un PDF aperto; sola = il posto dell'unica pagina che serve."""
    dpi = QUALITA.get(qualita, 200)
    formato = "png" if formato == "png" else "jpg"
    if sola is None and len(doc) > 500:
        raise ValueError("Il PDF ha più di 500 pagine: dividilo prima con 📑 Pagine.")
    cifre = len(str(len(doc)))

    def immagine(p):
        pix = p.get_pixmap(dpi=dpi, alpha=False)
        return pix.tobytes("png") if formato == "png" else pix.tobytes("jpg", jpg_quality=90)

    if len(doc) == 1 or sola is not None:
        n = 0 if len(doc) == 1 else min(len(doc) - 1, max(0, sola))
        dati_out, nome_out, mime = immagine(doc[n]), f"{base}{f'_pagina_{n + 1:0{cifre}d}' if len(doc) > 1 else ''}.{formato}", "image/png" if formato == "png" else "image/jpeg"
    else:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:      # jpg/png sono gia' compressi
            for n, p in enumerate(doc, 1):
                z.writestr(f"{base}_pagina_{n:0{cifre}d}.{formato}", immagine(p))
        dati_out, nome_out, mime = buf.getvalue(), f"{base}_immagini.zip", "application/zip"
    return dati_out, nome_out, mime, {"pagine": len(doc), "dpi": dpi, "dimensione": len(dati_out)}


FOGLI = {"a4": A4, "a3": (841.89, 1190.55), "a5": (419.53, 595.28), "lettera": (612, 792)}


def bianco(formato="a4", orizzontale=False, pagine=1):
    """Un PDF nuovo con [pagine] fogli bianchi."""
    import pymupdf
    import salva_pdf
    try:
        n = int(pagine)
    except (TypeError, ValueError):
        n = 0
    if not 1 <= n <= 300:
        raise ValueError("Scegli da 1 a 300 pagine.")
    w, h = FOGLI.get(formato, A4)
    if orizzontale:
        w, h = h, w
    doc = pymupdf.open()
    for _ in range(n):
        doc.new_page(width=w, height=h)
    dati = salva_pdf.salva(doc)
    doc.close()
    return dati, {"pagine": n, "dimensione": len(dati)}


def a_pdf(immagini, pagina="a4"):
    """immagini = lista di bytes JPG/PNG. pagina: 'a4' (foto adattata a un foglio A4, con margine) o 'foto'."""
    import pymupdf
    if not immagini:
        raise ValueError("Aggiungi almeno una foto.")
    doc = pymupdf.open()
    for dati in immagini:
        img = pymupdf.open(stream=dati, filetype="jpg" if dati[:2] == b"\xff\xd8" else "png")
        larg, alt = img[0].rect.width, img[0].rect.height
        img.close()
        if pagina == "foto":
            # pagina grande come la foto, ma con il lato lungo di un A4 (cosi' si stampa bene)
            s = A4[1] / max(larg, alt)
            p = doc.new_page(width=larg * s, height=alt * s)
            p.insert_image(p.rect, stream=dati)
        else:
            w, h = A4 if alt >= larg else (A4[1], A4[0])     # foglio in verticale o in orizzontale come la foto
            p = doc.new_page(width=w, height=h)
            m = 18
            p.insert_image(pymupdf.Rect(m, m, w - m, h - m), stream=dati, keep_proportion=True)
    n = len(doc)
    import salva_pdf              # salvataggio in due passi (vedi salva_pdf.py)
    out = salva_pdf.salva(doc)
    doc.close()
    return out, {"pagine": n, "dimensione": len(out)}
