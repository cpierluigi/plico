"""Da PDF a PowerPoint (.pptx): una diapositiva per pagina, in locale e senza librerie in piu'.

La pagina la legge esporta.py, come per Word: qui i paragrafi diventano caselle di testo, le tabelle restano tabelle
e foto e disegni sono immagini, tutto al suo posto e da spostare o riscrivere.
"""
import io
import re
import zipfile
from xml.sax.saxutils import escape, quoteattr

import esporta

_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_SPAZI = f'xmlns:a="{_A}" xmlns:r="{_R}" xmlns:p="{_P}"'
_TIPO = "application/vnd.openxmlformats-officedocument.presentationml."
_VUOTO = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
          '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')


def _emu(v):
    return round(v * 12700)


def _pulito(t):
    return escape(re.sub(r"[\x00-\x08\x0b-\x1f\ufffe\uffff\ud800-\udfff]", "", t))


def _pieno(colore):
    return f'<a:solidFill><a:srgbClr val="{colore}"/></a:solidFill>'


class _Pagina:
    """Le forme di una diapositiva. k, dx, dy portano i punti della pagina PDF in quelli della diapositiva."""

    def __init__(self, k, dx, dy):
        self.k, self.dx, self.dy, self.forme, self.foto = k, dx, dy, [], []

    def _posto(self, x0, y0, x1, y1, segno="a"):
        return (f'<{segno}:xfrm><a:off x="{_emu(x0 * self.k + self.dx)}" y="{_emu(y0 * self.k + self.dy)}"/>'
                f'<a:ext cx="{max(1, _emu((x1 - x0) * self.k))}" cy="{max(1, _emu((y1 - y0) * self.k))}"/></{segno}:xfrm>')

    def _nome(self, cosa):
        n = len(self.forme) + 2
        return f'<p:cNvPr id="{n}" name="{cosa} {n - 1}"/>'

    def figura(self, g):
        x0, y0, x1, y1, dati = g
        self.foto.append(dati)
        self.forme.append(f'<p:pic><p:nvPicPr>{self._nome("Figura")}<p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId{len(self.foto) + 1}"/>'
                          f'<a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>{self._posto(x0, y0, x1, y1)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')

    # ---- testo
    def _corsa(self, testo, st):
        dim = max(100, min(400000, round(st[1] * self.k * 100)))
        segni = "".join(f' {k}="{v}"' for k, v, c in (("b", 1, st[3]), ("i", 1, st[4]), ("u", "sng", st[5]), ("baseline", 30000 if st[6] > 0 else -25000, st[6])) if c)
        carattere = "".join(f"<a:{t} typeface={quoteattr(_pulito(st[0]))}/>" for t in ("latin", "ea", "cs"))
        return f'<a:r><a:rPr lang="it-IT" sz="{dim}"{segni}>{_pieno(f"{st[2]:06X}")}{carattere}</a:rPr><a:t>{_pulito(testo)}</a:t></a:r>'

    def _paragrafo(self, q, sinistra, come="l", sopra=0, passo=None):
        rientro = primo = 0
        if come == "l":
            rientro, primo = max(0, q.sinistra - sinistra), q.prima[0].x0 - q.sinistra
            primo = primo if rientro + primo >= -.5 else -rientro
        misure = f' marL="{_emu(rientro * self.k)}" indent="{_emu(primo * self.k)}"'
        passo = passo or _passo(q)
        corse = "".join(self._corsa(t, st) for t, st in _parti(q))
        return (f'<a:p><a:pPr{misure} algn="{come}"><a:lnSpc><a:spcPts val="{max(100, min(158400, round(passo * self.k * 100)))}"/></a:lnSpc>'
                f'<a:spcBef><a:spcPts val="{max(0, min(158400, round(sopra * self.k * 100)))}"/></a:spcBef><a:buNone/></a:pPr>{corse}</a:p>')

    def casella(self, paragrafi):
        """Paragrafi uno sotto l'altro, con lo stesso margine sinistro."""
        x0 = min(r[0].x0 for q in paragrafi for r in q.righe)
        x1 = max(r[-1].x1 for q in paragrafi for r in q.righe)
        n = len(paragrafi) == 1 and len(paragrafi[0].righe) == 1
        y, dentro, alto = None, [], 0
        for q in paragrafi:
            passo = _passo(q)
            cima = q.basi[0] - .8 * passo
            if y is None:
                y = alto = cima
            dentro.append(self._paragrafo(q, x0, sopra=max(0, cima - y)))
            y = max(y, cima) + passo * len(q.righe)
        # un filo di posto in piu': i caratteri di PowerPoint non sono larghi esattamente come quelli del PDF
        largo = x1 + max(4, .035 * (x1 - x0))
        self.forme.append(f'<p:sp><p:nvSpPr>{self._nome("Testo")}<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr>{self._posto(x0, alto, largo, y)}'
                          f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr><p:txBody><a:bodyPr wrap="{"none" if n else "square"}" lIns="0" tIns="0" rIns="0" bIns="0">'
                          f'<a:noAutofit/></a:bodyPr><a:lstStyle/>{"".join(dentro)}</p:txBody></p:sp>')

    def testi(self, elementi, largo):
        for b in esporta._blocchi(elementi, largo):
            if b[0] == "colonne":
                self.testi(b[1], largo)
                self.testi(b[2], largo)
                continue
            testo = [e for e in b[1] if not isinstance(e, esporta._Tabella)]
            if not testo:
                continue
            destra, insieme = max(z.x1 for z in testo), []
            for q in esporta._paragrafi(testo, destra):
                if len(q.prima) > 1 and not q.elenco:            # voci incolonnate sulla stessa riga: ognuna per conto suo
                    if insieme:
                        self.casella(insieme)
                        insieme = []
                    for z in q.prima:
                        self.casella([esporta._Par([z])])
                    continue
                if insieme and not _segue(insieme, q):
                    self.casella(insieme)
                    insieme = []
                insieme.append(q)
            if insieme:
                self.casella(insieme)

    # ---- tabelle
    def tabella(self, t):
        nr, nc = len(t.ys) - 1, len(t.xs) - 1
        dove = {(r, c): k for k in t.celle for r in range(k[0], k[2] + 1) for c in range(k[1], k[3] + 1)}
        righe = []
        for r in range(nr):
            celle = []
            for c in range(nc):
                k = dove.get((r, c))
                if k is None:
                    celle.append('<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr sz="100"/></a:p></a:txBody><a:tcPr marL="0" marR="0" marT="0" marB="0"><a:noFill/></a:tcPr></a:tc>')
                    continue
                r0, c0, r1, c1 = k
                attr = "".join(f' {n}="{v}"' for n, v, si in (("rowSpan", r1 - r0 + 1, r == r0 and r1 > r0), ("gridSpan", c1 - c0 + 1, c == c0 and c1 > c0),
                                                              ("hMerge", 1, c > c0), ("vMerge", 1, r > r0)) if si)
                celle.append(self._cella(t.celle[k], attr, t.xs[c0], t.xs[c1 + 1], t.ys[r0], t.ys[r1 + 1], (r, c) == (r0, c0)))
            righe.append(f'<a:tr h="{max(1, _emu((t.ys[r + 1] - t.ys[r]) * self.k))}">{"".join(celle)}</a:tr>')
        griglia = "".join(f'<a:gridCol w="{max(1, _emu((b - a) * self.k))}"/>' for a, b in zip(t.xs, t.xs[1:]))
        self.forme.append(f'<p:graphicFrame><p:nvGraphicFramePr>{self._nome("Tabella")}<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
                          f'{self._posto(t.x0, t.alto, t.x1, t.basso, "p")}<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
                          f'<a:tbl><a:tblPr/><a:tblGrid>{griglia}</a:tblGrid>{"".join(righe)}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')

    def _cella(self, d, attr, x0, x1, y0, y1, prima):
        dentro, giro, centro, margine, cima = [], 0, False, 0, 0
        if prima and d["pezzi"]:
            giro = next((z.dir for z in d["pezzi"] if z.dir), 0)
            if giro:
                for z in sorted((z for z in d["pezzi"] if z.dir), key=lambda z: z.x0 if giro == 90 else -z.x0):
                    dentro.append(f'<a:p><a:pPr algn="ctr"/>{self._corsa(*z.parti[0])}</a:p>')
                centro = True
            else:
                pezzi = d["pezzi"]
                a, b = min(z.alto for z in pezzi) - y0, y1 - max(z.basso for z in pezzi)
                centro = a > 2 and abs(a - b) < max(2.2, .14 * (y1 - y0))
                sinistra = min(z.x0 for z in pezzi)
                gruppi = esporta._paragrafi(pezzi, x1 - max(.5, min(sinistra - x0, x1 - max(z.x1 for z in pezzi), 8)))
                come = [_verso(q, x0, x1, d.get("come")) for q in gruppi]
                margine = max(0, sinistra - x0) if "l" in come else 0
                y = None
                for q, c in zip(gruppi, come):
                    passo = min(_passo(q), max(q.dim, (y1 - y0) / max(1, len(q.righe))))
                    su = q.basi[0] - .8 * passo
                    if y is None:
                        y, cima = su, 0 if centro else max(0, su - y0)
                    dentro.append(self._paragrafo(q, sinistra, c, max(0, su - y), passo))
                    y = max(y, su) + passo * len(q.righe)
        linee = "".join(f'<a:{n} w="{_emu(d[k][0] * self.k)}">{_pieno(d[k][1])}</a:{n}>' if d[k] else f'<a:{n} w="0"><a:noFill/></a:{n}>'
                        for k, n in (("sx", "lnL"), ("dx", "lnR"), ("su", "lnT"), ("giu", "lnB")))
        fondo = _pieno(d["fondo"]) if d["fondo"] else "<a:noFill/>"
        gira = f' vert="{"vert270" if giro == 90 else "vert"}"' if giro else ""
        return (f'<a:tc{attr}><a:txBody><a:bodyPr/><a:lstStyle/>{"".join(dentro) or "<a:p><a:endParaRPr sz=" + chr(34) + "100" + chr(34) + "/></a:p>"}</a:txBody>'
                f'<a:tcPr marL="{_emu(margine * self.k)}" marR="0" marT="{_emu(cima * self.k)}" marB="0"{gira} anchor="{"ctr" if centro else "t"}">{linee}{fondo}</a:tcPr></a:tc>')

    def xml(self):
        return _XML + f'<p:sld {_SPAZI}><p:cSld><p:spTree>{_VUOTO}{"".join(self.forme)}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'


def _passo(q):
    n = len(q.righe)
    return (q.basi[-1] - q.basi[0]) / (n - 1) if n > 1 else 1.2 * q.dim


def _parti(q):
    """Il testo del paragrafo; le tabulazioni degli elenchi diventano spazi fissi davanti alla voce."""
    parti = esporta._Word.parti(None, q)
    stile = next(p[1] for p in parti if p != "\t")
    return [("\t", stile) if p == "\t" else p for p in parti]


def _segue(insieme, q):
    """Il paragrafo sta nella stessa casella di quelli prima: stesso margine, poco spazio, grandezza simile."""
    p = insieme[-1]
    vuoto = q.basi[0] - p.basi[-1]
    return min(abs(q.prima[0].x0 - p.prima[0].x0), abs(q.sinistra - p.sinistra)) < 2 and 0 < vuoto < 2.2 * max(p.dim, q.dim) and abs(p.dim - q.dim) < 3


def _verso(q, x0, x1, fissato):
    if fissato:
        return "r" if fissato == "right" else "l"
    a, b = min(r[0].x0 for r in q.righe) - x0, x1 - max(r[-1].x1 for r in q.righe)
    if len(q.prima) > 1:
        return "l"
    if a > 4 and abs(a - b) < max(2, .03 * (x1 - x0)):
        return "ctr"
    return "r" if b < 9 and a > b + 5 and len(q.righe) == 1 else "l"


def powerpoint(doc, avanti=None):
    esporta._fissa(doc)
    conto = {"pagine": len(doc), "tabelle": 0, "scansioni": [], "vuote": []}
    pagine, misura = [], None
    for n in range(len(doc)):
        if avanti:
            avanti(n)
        pag = esporta._leggi(doc, n)
        conto["tabelle"] += len(pag["tabelle"])
        if pag["scansione"]:
            (conto["scansioni"] if pag["pezzi"] or pag["tabelle"] else conto["vuote"]).append(n + 1)
        if misura is None:                                       # PowerPoint ha una misura sola, fra 1 e 56 pollici
            g = min(4032 / max(pag["w"], pag["h"]), max(1, 72 / min(pag["w"], pag["h"])))
            misura = (pag["w"] * g, pag["h"] * g)
        k = min(misura[0] / pag["w"], misura[1] / pag["h"])
        p = _Pagina(k, (misura[0] - pag["w"] * k) / 2, (misura[1] - pag["h"] * k) / 2)
        for g in pag["figure"]:
            p.figura(g)
        for t in pag["tabelle"]:
            p.tabella(t)
        p.testi(pag["pezzi"] + pag["tabelle"], pag["w"])
        pagine.append(p)
    return _pacchetto(pagine, misura), conto


# ---------------------------------------------------------------- il file .pptx

def _legami(voci):
    return _XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(
        f'<Relationship Id="rId{i}" Type="{_R}/{tipo}" Target="{dove}"/>' for i, (tipo, dove) in enumerate(voci, 1)) + "</Relationships>"


def _tema():
    colori = "".join(f'<a:{n}><a:srgbClr val="{v}"/></a:{n}>' for n, v in (
        ("dk1", "000000"), ("lt1", "FFFFFF"), ("dk2", "243452"), ("lt2", "F1F3FA"), ("accent1", "007D74"), ("accent2", "1F5FBF"), ("accent3", "C2451E"),
        ("accent4", "167A48"), ("accent5", "7A5AA6"), ("accent6", "B8860B"), ("hlink", "1F5FBF"), ("folHlink", "7A5AA6")))
    lettere = "".join(f'<a:{n}><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:{n}>' for n in ("majorFont", "minorFont"))
    pieno = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    return (_XML + f'<a:theme xmlns:a="{_A}" name="Bianco"><a:themeElements><a:clrScheme name="Bianco">{colori}</a:clrScheme><a:fontScheme name="Bianco">{lettere}</a:fontScheme>'
            f'<a:fmtScheme name="Bianco"><a:fillStyleLst>{pieno * 3}</a:fillStyleLst><a:lnStyleLst>{f"<a:ln>{pieno}</a:ln>" * 3}</a:lnStyleLst>'
            f'<a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst><a:bgFillStyleLst>{pieno * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')


def _pacchetto(pagine, misura):
    buf, foto, tipi = io.BytesIO(), 0, []
    mappa = 'bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" ' + " ".join(f'accent{i}="accent{i}"' for i in range(1, 7)) + ' hlink="hlink" folHlink="folHlink"'
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, p in enumerate(pagine, 1):
            voci = [("slideLayout", "../slideLayouts/slideLayout1.xml")]
            for dati in p.foto:
                foto += 1
                est = "jpg" if dati[:2] == b"\xff\xd8" else "png"
                z.writestr(f"ppt/media/image{foto}.{est}", dati, zipfile.ZIP_STORED)
                voci.append(("image", f"../media/image{foto}.{est}"))
            z.writestr(f"ppt/slides/slide{i}.xml", p.xml())
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", _legami(voci))
            tipi.append((f"/ppt/slides/slide{i}.xml", "slide"))
        z.writestr("ppt/slideMasters/slideMaster1.xml", _XML + f'<p:sldMaster {_SPAZI}><p:cSld><p:bg><p:bgPr>{_pieno("FFFFFF")}<a:effectLst/></p:bgPr></p:bg><p:spTree>{_VUOTO}</p:spTree></p:cSld>'
                   f'<p:clrMap {mappa}/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>')
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", _legami([("slideLayout", "../slideLayouts/slideLayout1.xml"), ("theme", "../theme/theme1.xml")]))
        z.writestr("ppt/slideLayouts/slideLayout1.xml", _XML + f'<p:sldLayout {_SPAZI} type="blank" preserve="1"><p:cSld name="Vuota"><p:spTree>{_VUOTO}</p:spTree></p:cSld>'
                   "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>")
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", _legami([("slideMaster", "../slideMasters/slideMaster1.xml")]))
        z.writestr("ppt/theme/theme1.xml", _tema())
        elenco = "".join(f'<p:sldId id="{255 + i}" r:id="rId{i + 1}"/>' for i in range(1, len(pagine) + 1))
        z.writestr("ppt/presentation.xml", _XML + f'<p:presentation {_SPAZI}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>{elenco}</p:sldIdLst>'
                   f'<p:sldSz cx="{_emu(misura[0])}" cy="{_emu(misura[1])}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>')
        z.writestr("ppt/_rels/presentation.xml.rels", _legami([("slideMaster", "slideMasters/slideMaster1.xml")] + [("slide", f"slides/slide{i}.xml") for i in range(1, len(pagine) + 1)]
                                                              + [("theme", "theme/theme1.xml")]))
        z.writestr("_rels/.rels", _legami([("officeDocument", "ppt/presentation.xml")]))
        tipi += [("/ppt/slideMasters/slideMaster1.xml", "slideMaster"), ("/ppt/slideLayouts/slideLayout1.xml", "slideLayout"), ("/ppt/presentation.xml", "presentation.main")]
        z.writestr("[Content_Types].xml", _XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Default Extension="jpg" ContentType="image/jpeg"/>'
                   '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
                   + "".join(f'<Override PartName="{n}" ContentType="{_TIPO}{t}+xml"/>' for n, t in tipi) + "</Types>")
    return buf.getvalue()
