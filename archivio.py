"""PDF/A-2b: la copia da conservare negli anni, che si vede uguale ovunque.

Ogni pagina viene ridisegnata dal motore PDF, che riscrive caratteri, colori e immagini in modo regolare e mette dentro il file anche i
caratteri che mancavano. Poi si sistemano i punti che lo standard vuole diversi e si confronta ogni pagina con l'originale: quelle che non
tornano, o che non si possono rendere conformi, diventano un'immagine con sotto il testo, invisibile ma cercabile.
Le regole sono state provate con veraPDF su centinaia di documenti veri; qui dentro non c'e' un controllo ufficiale.
"""
import io
import re
from html import escape

PUNTI = 300              # per pollice: le pagine che diventano immagini
DIVERSE = 17             # scarto oltre il quale una pagina non e' piu' la stessa


def _numero(testo):
    m = re.search(r"(\d+) 0 R", testo or "")
    return int(m[1]) if m else 0


# ------------------------------------------------------------ caratteri
def _in_chiaro(dati, chiave, salta):
    """La cifratura (pubblica) con cui sono scritti i caratteri Type1."""
    fuori = bytearray()
    for b in dati:
        fuori.append(b ^ (chiave >> 8))
        chiave = ((b + chiave) * 52845 + 22719) & 0xFFFF
    return bytes(fuori[salta:])


def _leggi_type1(dati):
    """(lettere {nome: disegno}, pezzi comuni {numero: disegno}, matrice) di un carattere Type1."""
    if dati[:1] == b"\x80":                                  # diviso in blocchi, ognuno con la sua lunghezza davanti
        pezzi, i = [], 0
        while dati[i:i + 1] == b"\x80" and dati[i + 1] in (1, 2):
            lungo = int.from_bytes(dati[i + 2:i + 6], "little")
            pezzi.append(dati[i + 6:i + 6 + lungo])
            i += 6 + lungo
        dati = b"".join(pezzi)
    testa, _, corpo = dati.partition(b"eexec")
    corpo = corpo[2:] if corpo[:2] == b"\r\n" else corpo[1:]
    if re.match(rb"[0-9a-fA-F\s]{8}", corpo):
        cifre = re.sub(rb"[^0-9a-fA-F]", b"", corpo)
        corpo = bytes.fromhex(cifre[:len(cifre) // 2 * 2].decode())
    corpo = _in_chiaro(corpo, 55665, 4)
    m = re.search(rb"/lenIV\s+(-?\d+)", corpo)
    salta = int(m[1]) if m else 4
    disegno = lambda da, quanti: corpo[da:da + quanti] if salta < 0 else _in_chiaro(corpo[da:da + quanti], 4330, salta)
    inizio = corpo.index(b"/CharStrings")
    comuni, lettere, i = {}, {}, max(corpo.find(b"/Subrs"), 0)
    voce = re.compile(rb"dup\s+(\d+)\s+(\d+)\s+(?:RD|-\||\S+) ")
    while m := voce.search(corpo, i, inizio):
        comuni[int(m[1])] = disegno(m.end(), int(m[2]))
        i = m.end() + int(m[2])
    voce, i = re.compile(rb"/([^\s/{}\[\]()<>%]*)\s+(\d+)\s+(?:RD|-\||[^\s\d]\S*) "), corpo.index(b"begin", inizio)
    while m := voce.search(corpo, i, i + 400):
        lettere[m[1].decode("latin-1")] = disegno(m.end(), int(m[2]))
        i = m.end() + int(m[2])
    m = re.search(rb"/FontMatrix\s*\[([^\]]+)\]", testa)
    return lettere, comuni, [float(x) for x in m[1].split()] if m else [.001, 0, 0, .001, 0, 0]


def _type1_in_cff(dati, larghezze):
    """I caratteri Type1 (tutti i PDF fatti con LaTeX) nel formato che si puo' usare qui, con le lettere nello stesso ordine."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.misc.psCharStrings import T1CharString
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    lettere, comuni, matrice = _leggi_type1(dati)
    vuota = ".notdef"
    nomi = list(lettere)
    if vuota in nomi:                                        # la lettera vuota va per prima, come fa il motore che le ha numerate
        i = nomi.index(vuota)
        nomi[0], nomi[i] = nomi[i], nomi[0]
    else:
        nomi = [vuota] + nomi[1:] + nomi[:1]
        lettere[vuota] = bytes([139, 248, 225, 13, 14])
    pezzi = [T1CharString(comuni.get(n, b"\x0b")) for n in range(max(comuni, default=-1) + 1)]

    class Lettera:
        def __init__(self, nome):
            self.nome, self.width = nome, 0

        def draw(self, penna):
            t = T1CharString(lettere[self.nome], subrs=pezzi)
            t.draw(penna)
            self.width = t.width

    tutte, disegni = {n: Lettera(n) for n in nomi}, {}
    for n in nomi:
        tutte[n].draw(T2CharStringPen(0, tutte))             # il primo giro serve a sapere quanto e' larga
        penna = T2CharStringPen(tutte[n].width, tutte)
        tutte[n].draw(penna)
        disegni[n] = penna.getCharString()
    if any(abs(tutte[n].width * matrice[0] * 1000 - larghezze[i]) > 1 for i, n in enumerate(nomi) if larghezze.get(i)):
        raise ValueError("Le larghezze dichiarate nel PDF non sono quelle del carattere.")
    nuovo = FontBuilder(1000, isTTF=False)
    nuovo.setupGlyphOrder(nomi)
    nuovo.setupCharacterMap({})
    nuovo.setupCFF("Carattere", {"FontMatrix": matrice}, disegni, {})
    return nuovo.font["CFF "].compile(nuovo.font)


def _larghezze(doc, x):
    """{lettera: larghezza} dichiarate nel PDF: «prima [larghezza …]» oppure «prima ultima larghezza»."""
    w = doc.xref_get_key(x, "W")[1]
    w = doc.xref_object(_numero(w)) if _numero(w) else w
    fuori = {}
    for prima, elenco, ultima, uguale in re.findall(r"(\d+)\s*(?:\[([^\]\[]*)\]|\s(\d+)\s+([\d.]+))", w):
        prima = int(prima)
        fuori.update({prima + k: float(v) for k, v in enumerate(elenco.split())} if not ultima else {k: float(uguale) for k in range(prima, min(int(ultima), 65535) + 1)})
    return fuori


def _leggibile(dati):
    """Il carattere si apre senza errori? Nei PDF rovinati a volte no, e allora per lo standard e' come se mancasse."""
    from fontTools.cffLib import CFFFontSet
    try:
        tutti = CFFFontSet()
        tutti.decompile(io.BytesIO(dati), None)
        return len(tutti[0].CharStrings) > 0
    except AttributeError as e:                              # elenco delle lettere sottinteso: e' permesso, ma fontTools non lo conosce
        return str(e) == "charset"
    except Exception:
        return False


def _caratteri(doc):
    """Sistema i caratteri; restituisce gli xref di quelli che non si possono mettere a posto."""
    male = set()
    for x in range(1, doc.xref_length()):
        if doc.xref_get_key(x, "Type")[1] != "/Font" or doc.xref_get_key(x, "Subtype")[1] != "/Type0":
            continue
        figlio = _numero(doc.xref_get_key(x, "DescendantFonts")[1])
        scheda = _numero(doc.xref_get_key(figlio, "FontDescriptor")[1])
        file = {k: _numero(doc.xref_get_key(scheda, k)[1]) for k in ("FontFile", "FontFile2", "FontFile3")} if scheda else {}
        if doc.xref_get_key(figlio, "Subtype")[1] == "/CIDFontType2":
            if doc.xref_get_key(figlio, "CIDToGIDMap")[0] == "null":
                doc.xref_set_key(figlio, "CIDToGIDMap", "/Identity")
            if not file.get("FontFile2"):
                male.add(x)
            continue
        flusso = file.get("FontFile3") or file.get("FontFile")
        if not flusso:
            male.add(x)
            continue
        dati = doc.xref_stream(flusso)
        if dati[:2] == b"%!" or dati[:1] == b"\x80":
            try:
                cff = _type1_in_cff(dati, _larghezze(doc, figlio))
            except Exception:                                # carattere scritto male
                male.add(x)
                continue
            doc.update_object(flusso, "<</Subtype/CIDFontType0C>>")
            doc.update_stream(flusso, cff)
            doc.xref_set_key(scheda, "FontFile", "null")
            doc.xref_set_key(scheda, "FontFile3", f"{flusso} 0 R")
        elif dati[:1] == b"\x01" and not _leggibile(dati):
            male.add(x)
    return male


def _lettere(pagina):
    """[(carattere, disegno, x, y, testo), …] di una pagina. Una legatura e' un disegno solo con piu' lettere: le altre seguono con disegno -1."""
    import pymupdf
    fuori, gira = [], pagina.rotation_matrix
    for t in pagina.get_texttrace():
        for codice, disegno, punto, _ in t["chars"]:
            x, y = pymupdf.Point(punto) * gira
            lettera = chr(codice) if codice > 0 and codice != 0xFFFD and not 0xD800 <= codice < 0xE000 else ""
            if disegno < 0:
                if fuori and lettera:
                    fuori[-1][4] += lettera
            else:
                fuori.append([t["font"], disegno, x, y, lettera])
    return fuori


def _testo_giusto(vecchio, nuovo):
    """Il motore, riscrivendo i caratteri, perde a volte quale lettera sia ogni disegno (le accentate, i caratteri ridotti all'osso):
    il testo si vedrebbe bene, ma copiandolo o cercandolo uscirebbe altro. Lo si riprende dall'originale, nello stesso punto del foglio."""
    from collections import Counter, defaultdict
    import pymupdf
    prova, tabella = pymupdf.open("pdf", nuovo.tobytes()), defaultdict(Counter)
    for x in range(1, prova.xref_length()):                  # nella copia di prova ogni carattere si chiama col suo numero
        if prova.xref_get_key(x, "Type")[1] == "/Font" and prova.xref_get_key(x, "Subtype")[1] == "/Type0":
            figlio = _numero(prova.xref_get_key(x, "DescendantFonts")[1])
            for y, chiave in ((x, "BaseFont"), (figlio, "BaseFont"), (_numero(prova.xref_get_key(figlio, "FontDescriptor")[1]), "FontName")):
                if y:
                    prova.xref_set_key(y, chiave, f"/Numero{x}")
    prova = pymupdf.open("pdf", prova.tobytes())
    for n in range(len(prova)):
        try:
            posti = {(d, round(x), round(y)): t for _, d, x, y, t in _lettere(vecchio[n]) if t}
            for nome, d, x, y, _ in _lettere(prova[n]):
                for vicino in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                    t = posti.get((d, round(x) + vicino[0], round(y) + vicino[1]))
                    if t:
                        tabella[nome][d, t] += 1
                        break
        except Exception:                                    # pagina rovinata: diventera' un'immagine
            pass
    for nome, voci in tabella.items():
        if not re.fullmatch(r"Numero\d+", nome):
            continue
        scelte = {}
        for (d, t), _ in voci.most_common():                 # la lettera piu' frequente per ogni disegno
            scelte.setdefault(d, t)
        righe = [f"<{d:04X}> <{t.encode('utf-16-be').hex().upper()}>" for d, t in sorted(scelte.items()) if d <= 0xFFFF]
        blocchi = "".join(f"{len(b)} beginbfchar\n" + "\n".join(b) + "\nendbfchar\n" for b in (righe[i:i + 100] for i in range(0, len(righe), 100)))
        x = int(nome[6:])
        mappa = _numero(nuovo.xref_get_key(x, "ToUnicode")[1])
        if not mappa:
            mappa = nuovo.get_new_xref()
            nuovo.update_object(mappa, "<<>>")
            nuovo.xref_set_key(x, "ToUnicode", f"{mappa} 0 R")
        nuovo.update_stream(mappa, ("/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n/CIDSystemInfo <</Registry(Adobe)/Ordering(UCS)/Supplement 0>> def\n"
                                    "/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
                                    + blocchi + "endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n").encode())


# ------------------------------------------------------------ pagine
def _pezzi(doc, p):
    """I flussi di disegno della pagina: il suo e quelli dei moduli grafici dentro."""
    visti, coda = set(), [(p.xref, b"\n".join(doc.xref_stream(c) or b"" for c in p.get_contents()))]
    while coda:
        x, flusso = coda.pop()
        yield x, flusso
        for nome in set(re.findall(rb"/(\S+) Do\b", flusso)):
            m = _numero(doc.xref_get_key(x, "Resources/XObject/" + nome.decode("latin-1"))[1])
            if not m:
                yield 0, b""
            elif m not in visti and doc.xref_get_key(m, "Subtype")[1] == "/Form":
                visti.add(m)
                coda.append((m, doc.xref_stream(m) or b""))


def _quadricromia(doc, p):
    return any(re.search(rb"[\d.]\s+[kK]\b", f) or (x and "DeviceCMYK" in doc.xref_object(x)) for x, f in _pezzi(doc, p)) \
        or any(i[5] == "DeviceCMYK" or i[8] == "DCTDecode" and i[5] not in ("DeviceRGB", "DeviceGray") and "CMYK" in doc.xref_object(i[0]) for i in p.get_images(full=True))


def _scarto(a, b):
    """Quanto si vedono diverse due pagine, nel punto peggiore (0-255). Uno spostamento minimo non conta: contano le cose che
    spariscono, compaiono o cambiano colore, anche piccole come una parola o una riga sottile."""
    import numpy as np
    import pymupdf
    lato = max(a.rect.width, a.rect.height, 1)
    m = pymupdf.Matrix(*[min(1.5, 2400 / lato)] * 2)
    foto = [p.get_pixmap(matrix=m, alpha=False) for p in (a, b)]
    if abs(foto[0].width - foto[1].width) > 1 or abs(foto[0].height - foto[1].height) > 1:
        return 255
    misura = tuple(min(getattr(f, k) for f in foto) for k in ("width", "height"))
    a, b = (np.frombuffer(f.samples, np.uint8).reshape(f.height, f.width, 3)[:misura[1], :misura[0]] for f in foto)
    if min(misura) < 10 or np.array_equal(a, b):
        return 0 if np.array_equal(a, b) else 255

    def intorno(x, quale):                                   # il piu' scuro e il piu' chiaro entro tre punti
        for asse in (0, 1):
            for passo in (1, 1, 1):
                y = x.copy()
                da, fino = (slice(passo, None), slice(None)), (slice(None, -passo), slice(None))
                da, fino = (da, fino) if asse == 0 else (da[::-1], fino[::-1])
                quale(y[fino], x[da], out=y[fino])
                quale(y[da], x[fino], out=y[da])
                x = y
        return x

    peggio = 0
    for uno, altro in ((a, b), (b, a)):
        fuori = np.zeros(misura[::-1], np.uint8)
        for c in range(3):
            x, y = altro[:, :, c], uno[:, :, c]
            basso, alto = intorno(y, np.minimum), intorno(y, np.maximum)
            np.maximum(fuori, np.maximum(np.maximum(basso, x) - x, x - np.minimum(alto, x)), out=fuori)
        fuori = np.pad(fuori, ((1, 0), (1, 0))).cumsum(0, dtype=np.uint32).cumsum(1, dtype=np.uint32)
        peggio = max(peggio, int((fuori[9:, 9:] - fuori[:-9, 9:] - fuori[9:, :-9] + fuori[:-9, :-9]).max()) / 81)
    return peggio


def _uguali(a, b):
    return _scarto(a, b) < DIVERSE


def _riscrivi_jpeg2000(doc):
    """Lo standard accetta solo alcuni JPEG 2000: diventano tutti JPEG normali, che si aprono anche piu' in fretta."""
    import pymupdf
    for x in range(1, doc.xref_length()):
        if doc.xref_get_key(x, "Filter")[1] not in ("/JPXDecode", "[/JPXDecode]"):
            continue
        try:
            foto = pymupdf.Pixmap(doc, x)
            if foto.alpha or foto.colorspace is None or foto.colorspace.n not in (1, 3):
                foto = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.Pixmap(foto, 0) if foto.alpha else foto)
            dati = foto.tobytes("jpg", jpg_quality=92)
        except Exception:                                    # la pagina verra' scartata dal controllo
            continue
        doc.update_stream(x, dati, compress=False)
        for chiave, valore in (("Filter", "/DCTDecode"), ("DecodeParms", "null"), ("BitsPerComponent", "8"), ("Width", str(foto.width)), ("Height", str(foto.height)),
                               ("ColorSpace", "/DeviceGray" if foto.colorspace.n == 1 else "/DeviceRGB")):
            doc.xref_set_key(x, chiave, valore)


def _in_regola(doc, p, male):
    if any(f[0] in male for f in p.get_fonts(full=True)) or any(not x for x, _ in _pezzi(doc, p)) or any(i[8] == "JPXDecode" for i in p.get_images(full=True)) or _quadricromia(doc, p):
        return False
    return not any(c[1] in (0, 65535) for t in p.get_texttrace() for c in t["chars"])      # lettere che nel carattere non ci sono


def _immagine(doc, n, p, parole=True):
    """La pagina n rifatta: la foto della pagina p, e sotto le sue parole."""
    import ricercabile
    from PIL import Image
    import pymupdf
    lato = max(p.rect.width, p.rect.height, 1)
    foto = p.get_pixmap(matrix=pymupdf.Matrix(*[min(PUNTI / 72, 5000 / lato)] * 2), alpha=False)
    foto = Image.frombytes("RGB", (foto.width, foto.height), foto.samples)
    colori = foto.resize((min(foto.width, 600), min(foto.height, 600)), Image.Resampling.BOX).convert("HSV").getchannel("S")
    if colori.getextrema()[1] < 12:                          # solo grigi: pesa un terzo di meno
        foto = foto.convert("L")
    flusso = io.BytesIO()
    foto.save(flusso, "JPEG", quality=80, optimize=True, dpi=(PUNTI, PUNTI))
    doc.new_page(n, width=p.rect.width, height=p.rect.height)
    doc.delete_page(n + 1)
    nuova = doc[n]
    nuova.insert_image(nuova.rect, stream=flusso.getvalue())
    righe, prima = [], None
    noti = [pymupdf.Font(f) for f in ("helv", "cjk")]
    sposta = p.rect.tl
    for x0, y0, x1, y1, w, blocco, riga, _ in p.get_text("words"):
        w = "".join(c for c in w if c.isprintable() and c != "\ufffd")
        if not w or not all(any(f.has_glyph(ord(c)) for f in noti) for c in w):
            continue                                         # nessun carattere qui sa scriverla: resta solo da vedere
        if (blocco, riga) != prima:
            righe.append([])
            prima = blocco, riga
        righe[-1].append([w, x0 - sposta.x, y0 - sposta.y, x1 - sposta.x, y1 - sposta.y])
    if righe and parole:
        ricercabile.scrivi(doc, {n: righe})


# ------------------------------------------------------------ il file
def _apri_flussi(doc):
    """Il motore, riscrivendo le scansioni JBIG2, le tronca; e il Brotli in un PDF/A non e' ammesso. Si aprono prima, su una copia."""
    import pymupdf
    quali = []
    for x in range(1, doc.xref_length()):
        try:
            if re.search("JBIG2Decode|BrotliDecode", doc.xref_get_key(x, "Filter")[1]):
                largo, alto = (int(doc.xref_get_key(x, k)[1]) if doc.xref_get_key(x, k)[0] == "int" else 0 for k in ("Width", "Height"))
                if 0 < largo * alto < 200_000_000:           # il resto sono file fatti apposta per bloccare chi li apre
                    quali.append(x)
        except Exception:                                    # oggetto rovinato
            pass
    if not quali:
        return doc
    try:
        nuovo = pymupdf.open("pdf", doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_NONE))
    except Exception:                                        # non si riesce a copiare: ci pensa il confronto delle pagine
        return doc
    for x in quali:
        try:
            nuovo.update_stream(x, nuovo.xref_stream(x))
            nuovo.xref_set_key(x, "DecodeParms", "null")
        except Exception:
            pass
    return nuovo


def _ridisegna(doc):
    import pymupdf
    doc = _apri_flussi(doc)
    try:
        return pymupdf.open("pdf", doc.convert_to_pdf())
    except Exception:                                        # una pagina rovinata ferma tutto: allora una per volta
        fuori = pymupdf.open()
        for n in range(len(doc)):
            try:
                with pymupdf.open("pdf", doc.convert_to_pdf(n, n)) as una:
                    fuori.insert_pdf(una)
            except Exception:
                r = doc[n].rect
                fuori.new_page(width=max(r.width, 1), height=max(r.height, 1))
        return fuori


def _scheda(meta):
    """I dati del documento, dove dice anche di essere un PDF/A."""
    v = {k: escape("".join(c for c in str(meta.get(k) or "") if c.isprintable()), quote=False) for k in ("title", "author", "subject", "keywords", "creator")}
    data = lambda t: re.sub(r"^D:(\d{4})(\d\d)(\d\d)(\d\d)(\d\d)(\d\d)(?:Z|([+-]\d\d)'?(\d\d)'?)?.*$", lambda m: "{}-{}-{}T{}:{}:{}".format(*m.groups()[:6]) + (f"{m[7]}:{m[8]}" if m[7] else "Z"), t or "")
    pezzi = [v["title"] and f'<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{v["title"]}</rdf:li></rdf:Alt></dc:title>',
             v["author"] and f'<dc:creator><rdf:Seq><rdf:li>{v["author"]}</rdf:li></rdf:Seq></dc:creator>',
             v["subject"] and f'<dc:description><rdf:Alt><rdf:li xml:lang="x-default">{v["subject"]}</rdf:li></rdf:Alt></dc:description>',
             v["keywords"] and f'<pdf:Keywords>{v["keywords"]}</pdf:Keywords>', v["creator"] and f'<xmp:CreatorTool>{v["creator"]}</xmp:CreatorTool>',
             "<pdf:Producer>Plico</pdf:Producer>"]
    pezzi += [f"<xmp:{nome}>{data(meta[k])}</xmp:{nome}>" for nome, k in (("CreateDate", "creationDate"), ("ModifyDate", "modDate")) if re.fullmatch(r"\d{4}-.*T.*", data(meta.get(k)))]
    return ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">'
            "<pdfaid:part>2</pdfaid:part><pdfaid:conformance>B</pdfaid:conformance>" + "".join(x for x in pezzi if x) + "</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end=\"w\"?>")


def pdfa(doc):
    """(byte del PDF/A, {"immagini": pagine diventate immagini})."""
    from importlib.util import find_spec
    from PIL import ImageCms
    import pymupdf
    if not find_spec("fontTools"):
        raise ValueError("Manca la libreria per i caratteri dei PDF/A: chiudi Plico e riaprilo con internet acceso, si installa da sola.")
    for n, p in enumerate(doc, 1):
        if not 3 <= min(p.rect.width, p.rect.height) <= max(p.rect.width, p.rect.height) <= 14400:
            raise ValueError(f"La pagina {n} ha una misura che il PDF/A non permette (da 1 millimetro a 5 metri): ritagliala o toglila, poi riprova.")
    fuori = _ridisegna(doc)
    _riscrivi_jpeg2000(fuori)
    for n in range(len(fuori)):
        if all(x for x, _ in _pezzi(fuori, fuori[n])) and _quadricromia(fuori, fuori[n]):
            fuori[n].recolor(components=3)                   # i colori da stampa diventano quelli dello schermo, gli unici dichiarati qui
    male, foto = _caratteri(fuori), []
    _testo_giusto(doc, fuori)
    fuori = pymupdf.open("pdf", fuori.tobytes())             # rilegge da capo i caratteri cambiati
    for n in range(len(fuori)):
        try:
            bene = _in_regola(fuori, fuori[n], male) and _uguali(doc[n], fuori[n])
        except Exception:
            bene = False
        if not bene:
            foto.append(n)
    for n in foto:
        _immagine(fuori, n, doc[n])
        if not _in_regola(fuori, fuori[n], _caratteri(fuori)):
            _immagine(fuori, n, doc[n], parole=False)        # lettere che nessun nostro carattere ha: resta la foto
    for x in {a for p in fuori for a, *_ in p.annot_xrefs()}:
        fuori.xref_set_key(x, "F", "4")                      # i link vanno dichiarati stampabili, e senza colori da stampa
        fuori.xref_set_key(x, "C", "null")
    icc = fuori.get_new_xref()
    fuori.update_object(icc, "<</N 3/Alternate/DeviceRGB>>")
    fuori.update_stream(icc, ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    radice = fuori.pdf_catalog()
    fuori.xref_set_key(radice, "OutputIntents", f"[<</Type/OutputIntent/S/GTS_PDFA1/OutputConditionIdentifier(sRGB)/Info(sRGB)/DestOutputProfile {icc} 0 R>>]")
    try:
        fuori.set_toc(doc.get_toc())
    except Exception:                                        # indice rovinato: le pagine ci sono tutte lo stesso
        pass
    meta = {k: v for k, v in (doc.metadata or {}).items() if v and k in ("title", "author", "subject", "keywords", "creator", "creationDate", "modDate")}
    fuori.set_metadata({**meta, "producer": "Plico"})
    fuori.set_xml_metadata(_scheda(meta))
    return fuori.tobytes(garbage=4, deflate=True), {"immagini": [n + 1 for n in foto]}
