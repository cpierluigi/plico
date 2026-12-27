"""Lettura comoda: il testo di un PDF in una colonna sola, con titoli, elenchi, tabelle e immagini, da leggere a schermo.

Parte dal Word di esporta.py, che ha gia' ricostruito paragrafi, colonne e tabelle, e ne fa un HTML semplice e sicuro:
solo i segni scritti qui, mai quello che arriva dal PDF.
"""
import base64
import io
import re
from collections import Counter
from html import escape

MAX_IMMAGINE = 6 * 1024 * 1024
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_EMU = 12700                                              # in un punto


def _paragrafi(contenitore):
    from docx.table import Table
    for x in contenitore.iter_inner_content():
        if isinstance(x, Table):
            for riga in x.rows:
                for c in riga.cells:
                    yield from _paragrafi(c)
        else:
            yield x


def _dimensione(run):
    return run.font.size.pt if run.font.size else 0


def _corpo(documento):
    """La grandezza del testo normale: quella con piu' lettere."""
    conto = Counter()
    for p in _paragrafi(documento):
        for r in p.runs:
            conto[_dimensione(r)] += len(r.text.strip())
    return conto.most_common(1)[0][0] if conto else 0


def _figure(p):
    """Le immagini del paragrafo, senza fregi, linee e sfondi grandi quanto la pagina."""
    fuori = []
    for d in p._p.iter(_WP + "anchor", _WP + "inline"):
        misura = d.find(_WP + "extent")
        w, h = (int(misura.get(k)) / _EMU for k in ("cx", "cy")) if misura is not None else (0, 0)
        if min(w, h) < 40 or w * h > 595 * 842 * .85:
            continue
        for b in d.iter(_A + "blip"):
            parte = p.part.related_parts.get(b.get(_R + "embed"))
            if parte is not None and len(parte.blob) <= MAX_IMMAGINE and parte.content_type in ("image/png", "image/jpeg"):
                fuori.append(f'<img alt="" width="{w:.0f}" src="data:{parte.content_type};base64,{base64.b64encode(parte.blob).decode()}">')
    return fuori


def _scritte(p):
    pezzi = []
    for r in p.runs:
        testo = escape(" ".join(r.text.replace("\t", " ").splitlines()) if r.text.strip() else " " if r.text else "")
        if not testo:
            continue
        for segno, acceso in (("b", r.bold), ("i", r.italic), ("sup", r.font.superscript), ("sub", r.font.subscript)):
            if acceso and testo.strip():
                testo = f"<{segno}>{testo}</{segno}>"
        pezzi.append(testo)
    return "".join(pezzi).strip()


def _titolo(p, corpo):
    """0 se non e' un titolo, altrimenti quanto e' importante (2 o 3)."""
    runs = [r for r in p.runs if r.text.strip()]
    testo = p.text.strip()
    if not runs or not corpo or len(testo) > 160 or not any(c.isalpha() for c in testo):
        return 0
    grande = min(_dimensione(r) for r in runs) / corpo
    if grande >= 1.35:
        return 2
    return 3 if grande >= 1.12 or (all(r.bold for r in runs) and len(testo) < 90 and testo[-1] not in ".;,") else 0


def _continua(prima, dopo):
    """La frase va avanti nel paragrafo dopo: il Word tiene le righe com'erano sul foglio, qui servono intere."""
    a, b = (re.sub(r"<[^>]+>", "", x).strip() for x in (prima, dopo))
    if not a or not b or a[-1] in ".!?:;…»”" or not b[0].isalpha():
        return False
    return b[0].islower() or a[-1] == "," or (len(a) > 70 and a[-1].islower() and not a.isupper())


def _unisci(blocchi):
    fuori = []
    for b in blocchi:
        if fuori and b.startswith("<p>") and fuori[-1].startswith("<p>") and _continua(fuori[-1], b):
            prima, dopo = fuori[-1][3:-4], b[3:-4]
            # «ela-» + «borare» torna una parola; «italo-» + «Francese» tiene il trattino
            spezzata = re.search(r"[a-zà-ú]-$", prima) and re.match(r"[a-zà-ú]", dopo)
            fuori[-1] = f"<p>{prima[:-1] + dopo if spezzata else prima + ' ' + dopo}</p>"
        else:
            fuori.append(b)
    return fuori


def _blocchi(contenitore, corpo):
    from docx.table import Table
    fuori = []
    for x in contenitore.iter_inner_content():
        if not isinstance(x, Table):
            fuori += _figure(x)
            testo = _scritte(x)
            if testo:
                segno = "p" if not (t := _titolo(x, corpo)) else f"h{t}"
                fuori.append(f"<{segno}>{testo}</{segno}>")
            continue
        righe, affiancate = [], False
        for riga in x.rows:
            celle, viste = [], set()
            for c in riga.cells:                              # una cella unita compare piu' volte
                if c._tc not in viste:
                    viste.add(c._tc)
                    celle.append(_blocchi(c, corpo))
            affiancate = affiancate or any(len(c) > 4 for c in celle)
            righe.append(celle)
        if affiancate or len(righe) * max(map(len, righe), default=0) < 2:     # colonne della pagina: prima tutta una, poi l'altra
            fuori += [b for celle in righe for c in celle for b in c]
        else:
            fuori.append("<table>" + "".join("<tr>" + "".join(f"<td>{''.join(c)}</td>" for c in celle) + "</tr>"
                                             for celle in righe if any(celle)) + "</table>")
    return fuori


_STILE = """body{margin:0;background:#f4f5f8;color:#1f2937;font:18px/1.6 Georgia,"Times New Roman",serif}
main{max-width:760px;margin:0 auto;padding:40px 28px 64px;background:#fff;box-sizing:border-box;min-height:100vh;overflow-wrap:anywhere}
h2,h3{font-family:"Segoe UI",Arial,sans-serif;line-height:1.25;margin:1.6em 0 .5em}h2{font-size:1.5rem}h3{font-size:1.15rem}
p{margin:0 0 1em}img{display:block;max-width:100%;height:auto;margin:1.4em auto}
table{border-collapse:collapse;display:block;max-width:100%;overflow-x:auto;margin:1.4em 0;font-size:.9em}td{border:1px solid #cbd4e4;padding:6px 10px;vertical-align:top}td p{margin:0}
@media print{body,main{background:#fff}main{padding:0;max-width:none}}"""


def pagina_web(doc, titolo):
    """Un file .html solo, immagini comprese: si apre in ogni browser e si legge bene anche sul telefono."""
    corpo, info = html(doc)
    return ('<!DOCTYPE html>\n<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{escape(titolo)}</title><style>{_STILE}</style></head><body><main>\n{corpo}\n</main></body></html>\n"), info


def html(doc):
    """(HTML del testo, informazioni di esporta.word)."""
    import docx
    import esporta
    dati, info = esporta.word(doc)
    d = docx.Document(io.BytesIO(dati))
    blocchi = _blocchi(d, _corpo(d))
    if not blocchi:
        raise ValueError("In questo PDF non c'è testo da leggere.")
    return "\n".join(_unisci(blocchi)), info
