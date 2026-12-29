"""Leggi, «Controlla»: il PDF e' accessibile? e' pronto per la tipografia? (la pagina e' controlla.js)

Ogni controllo da' una lista di voci {"id", "tono": bene | attento | male | info, "titolo", "spiega", "dove": [[pagina, riquadro o null, testo], …]}.
Non sono validatori ufficiali: dicono in parole semplici i problemi che si incontrano davvero, e dove stanno.
"""
import re
import time
from collections import Counter

import compila
from modifica import _blocco_pdf, _pagina

FINE = 60                # secondi: poi si dice fin dove si e' arrivati
MOSTRATI = 60            # posti per voce
MM = 72 / 25.4
VICINO, ABBONDANZA = 5, 3                        # millimetri: testo dal taglio, colore oltre il taglio
LINGUE = {"it": "italiano", "en": "inglese", "fr": "francese", "de": "tedesco", "es": "spagnolo", "pt": "portoghese", "ro": "romeno", "sq": "albanese", "uk": "ucraino", "la": "latino"}


def _voce(id_, tono, titolo, spiega="", dove=(), **altro):
    return {"id": id_, "tono": tono, "titolo": titolo, "spiega": spiega, "dove": list(dove)[:MOSTRATI], "quanti": len(dove), **altro}


def _q(r):
    return [round(v, 1) for v in r]


def _tante(n, una, tante):
    return f"{n} {una if n == 1 else tante}"


def _su_pagine(doc, fai):
    """Una pagina per volta, lasciando intanto lavorare il lettore. Restituisce quante ne ha guardate."""
    fine = time.time() + FINE
    for n in range(len(doc)):
        if time.time() > fine:
            return n
        with _blocco_pdf:
            try:
                fai(_pagina(doc, n), n)
            except Exception:                    # pagina rovinata
                continue
    return len(doc)


def _tratti(p):
    """Le scritte che si vedono: (riquadro, testo, grandezza, colore a schermo, carattere)."""
    for t in p.get_texttrace():
        testo = "".join(chr(c[0]) for c in t["chars"]).strip()
        if testo and t["type"] != 3 and t.get("opacity", 1) > .02:
            yield t["bbox"], testo, t["size"], t["color"], t["font"]


def _scritto(p, r):
    """Le parole in un riquadro: nei pezzi del PDF spesso gli spazi non ci sono."""
    return " ".join(p.get_textbox(r).split())[:80]


# ------------------------------------------------------------ accessibilita'
def _luce(rgb):
    return sum(k * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), rgb))


def contrasto(a, b):
    a, b = sorted((_luce(a), _luce(b)))
    return (b + .05) / (a + .05)


def _sfondo(punti, largo, alto, r):
    """Il colore piu' frequente nel riquadro delle lettere, che ne occupano solo una piccola parte."""
    x0, x1, y0, y1 = max(0, int(r[0])), min(largo, int(r[2]) + 1), max(0, int(r[1])), min(alto, int(r[3]) + 1)
    visti, passo = Counter(), 3 * max(1, (x1 - x0) // 30)
    for y in range(y0, y1, max(1, (y1 - y0) // 7)):
        a, b = 3 * (y * largo + x0), 3 * (y * largo + x1)
        visti.update(zip(punti[a:b:passo], punti[a + 1:b:passo], punti[a + 2:b:passo]))
    return tuple(v / 255 for v in visti.most_common(1)[0][0]) if visti else (1, 1, 1)


def _struttura(doc):
    """Dai tag del PDF: (figure senza descrizione [[xref, pagina, riquadro]], livelli dei titoli, tabelle senza intestazioni, quanti elementi)."""
    m = compila._m()
    radice = compila._voce(m.pdf_trailer(compila._pdf(doc)), "Root")
    albero = compila._voce(radice, "StructTreeRoot")
    ruoli, pagine = compila._voce(albero, "RoleMap"), {doc.page_xref(n): n for n in range(len(doc))}
    figure, titoli, tabelle, visti, quanti = [], [], [], set(), 0

    def ruolo(o):
        s = compila._testo(compila._voce(o, "S"))
        for _ in range(8):
            nuovo = compila._testo(compila._voce(ruoli, s)) if s and m.pdf_is_dict(ruoli) else ""
            if not nuovo or nuovo == s:
                break
            s = nuovo
        return s

    def figli(o):
        k = compila._voce(o, "K")
        return [x for x in (compila._lista(k) or [k]) if m.pdf_is_dict(x) and compila._c_e(compila._voce(x, "S"))]

    def riquadro(o, pagina):
        a = compila._voce(o, "A")
        for x in compila._lista(a) or [a]:
            b = compila._lista(compila._voce(x, "BBox")) if m.pdf_is_dict(x) else []
            if len(b) == 4 and pagina is not None:
                import pymupdf
                r = pymupdf.Rect([m.pdf_to_real(v) for v in b]) * doc[pagina].transformation_matrix
                r.normalize()
                return _q(r)
        return None
    pila = [(x, None) for x in reversed(figli(albero))]
    while pila and quanti < 60000:
        o, pagina = pila.pop()
        n = m.pdf_to_num(o)
        if n and n in visti:
            continue
        visti.add(n)
        quanti += 1
        pagina = pagine.get(m.pdf_to_num(compila._voce(o, "Pg")), pagina)
        s, sotto = ruolo(o), figli(o)
        if s == "Figure" and n and not (compila._testo(compila._voce(o, "Alt")).strip() or compila._testo(compila._voce(o, "ActualText")).strip()):
            figure.append([n, pagina, riquadro(o, pagina)])
        elif re.fullmatch("H[1-6]", s):
            titoli.append((int(s[1]), pagina))
        elif s == "Table":
            celle, coda = set(), list(sotto)
            while coda and len(celle) < 50:
                c = coda.pop()
                celle.add(ruolo(c))
                if ruolo(c) != "Table":
                    coda += figli(c)
            if "TD" in celle and "TH" not in celle:
                tabelle.append(pagina)
        pila += [(x, pagina) for x in reversed(sotto)]
    return figure, titoli, tabelle, quanti


def accessibilita(doc, permessi=-4):
    """permessi: quelli del file di partenza, se era protetto."""
    import pymupdf
    import ricercabile
    m, voci = compila._m(), []
    with _blocco_pdf:
        radice = compila._voce(m.pdf_trailer(compila._pdf(doc)), "Root")
        titolo = " ".join(str((doc.metadata or {}).get("title") or "").split())
        mostrato = m.pdf_to_bool(compila._voce(radice, "ViewerPreferences", "DisplayDocTitle"))
        lingua = compila._testo(compila._voce(radice, "Lang")).strip()
        segnato = m.pdf_to_bool(compila._voce(radice, "MarkInfo", "Marked")) and compila._c_e(compila._voce(radice, "StructTreeRoot"))
        figure, titoli, tabelle, elementi = _struttura(doc) if segnato else ([], [], [], 0)
        campi = compila.leggi(doc)["campi"] if doc.is_form_pdf else []
        senza_nome = [c for c in campi if not compila._testo(compila._ereditata(compila._ogg(doc, c["id"]), "TU")).strip()]
        indice = bool(doc.get_toc())

    scansioni, chiari, ordine, illeggibili, immagini, gia = [], [], [], [], 0, set()

    def guarda(p, n):
        nonlocal immagini
        if ricercabile.da_leggere(p):
            scansioni.append([n, None, ""])
        foglio, prima, lettere, strane = p.get_pixmap(colorspace=pymupdf.csRGB, alpha=False), None, 0, 0
        punti = foglio.samples
        for r, testo, grande, colore, font in _tratti(p):
            lettere += len(testo)
            strane += sum(c == "\ufffd" or 0xE000 <= ord(c) < 0xF900 for c in testo)
            if len(chiari) > 400 or not re.search(r"\w", testo):
                continue
            if contrasto(colore, _sfondo(punti, foglio.width, foglio.height, r)) < (3 if grande >= 18 or grande >= 14 and "bold" in font.lower() else 4.5) - .05:
                if prima and abs(prima[1] - r[1]) < 3 and r[0] - prima[2] < 20:      # la stessa riga, a pezzi
                    prima[2], prima[3] = r[2], max(prima[3], r[3])
                else:
                    prima = list(r)
                    chiari.append([n, prima, ""])
        for c in [c for c in chiari if c[0] == n]:
            c[1:] = _q(c[1]), _scritto(p, c[1])
            if c[2] in gia:                                      # la stessa scritta su ogni pagina: basta una volta
                chiari.remove(c)
            gia.add(c[2])
        if strane > 20 and strane > lettere / 4:                 # qualche simbolo nelle formule e' normale
            illeggibili.append([n, None, ""])
        immagini += len(p.get_image_info())
        if any(True for _ in p.annot_xrefs()) and doc.xref_get_key(p.xref, "Tabs")[1] != "/S":
            ordine.append([n, None, ""])
    viste = _su_pagine(doc, guarda)

    voci.append(_voce("scansioni", "male", f"{_tante(len(scansioni), 'pagina è una foto', 'pagine sono foto')}, senza testo", "Un lettore di schermo non trova niente da leggere. «Leggi le scansioni», nel menu Vista, riconosce il testo.", scansioni)
                if scansioni else _voce("scansioni", "bene", "Il testo è vero testo", "Si può leggere ad alta voce, cercare e ingrandire."))
    voci.append(_voce("titolo", "bene" if titolo and mostrato else "attento" if titolo else "male", "Il documento ha un titolo" if titolo and mostrato else "Il titolo c’è, ma il lettore mostra il nome del file" if titolo else "Manca il titolo",
                      "" if titolo and mostrato else "È la prima cosa che un lettore di schermo legge.", valore=titolo))
    voci.append(_voce("lingua", "bene" if lingua else "male", f"La lingua è indicata: {LINGUE.get(lingua[:2].lower(), lingua)}" if lingua else "Manca la lingua del documento",
                      "" if lingua else "Serve per pronunciare le parole nel modo giusto.", valore=lingua))
    if segnato and elementi:
        voci.append(_voce("struttura", "bene", "Il documento ha una struttura", "Titoli, paragrafi e tabelle sono segnati, e danno l’ordine di lettura."))
        if figure:
            voci.append(_voce("figure", "male", f"{_tante(len(figure), 'immagine è', 'immagini sono')} senza descrizione", "Scrivi in poche parole che cosa si vede. Quelle solo decorative si possono lasciare vuote.",
                              [[n, r, ""] for _, n, r in figure], figure=[x for x, _, _ in figure][:MOSTRATI]))
        elif immagini:
            voci.append(_voce("figure", "bene", "Le immagini segnate hanno una descrizione"))
        salti = [[n, None, f"da titolo {a} a titolo {b}"] for (a, _), (b, n) in zip(titoli, titoli[1:]) if b > a + 1]
        if titoli and titoli[0][0] != 1:
            salti.insert(0, [titoli[0][1], None, f"il primo titolo è di livello {titoli[0][0]}"])
        voci.append(_voce("titoli", "attento", "I titoli saltano qualche livello", "Chi naviga da un titolo all’altro può perdersi.", salti) if salti
                    else _voce("titoli", "bene", "I titoli sono in ordine") if titoli else _voce("titoli", "attento" if len(doc) > 3 else "info", "Nessun titolo segnato", "In un documento lungo i titoli servono per saltare da un punto all’altro."))
        if tabelle:
            voci.append(_voce("tabelle", "attento", f"{_tante(len(tabelle), 'tabella è', 'tabelle sono')} senza intestazioni segnate", "Leggendo una cella non si sa a quale colonna appartiene.", [[n, None, ""] for n in tabelle]))
    else:
        voci.append(_voce("struttura", "male", "Il documento non ha una struttura", "Titoli, paragrafi, tabelle e immagini non sono segnati: l’ordine di lettura è indovinato dal programma che legge, e le immagini non possono avere una descrizione. "
                          "Si aggiunge nel programma da cui è nato il PDF: in Word usa gli stili Titolo e salva in PDF con «Tag della struttura del documento per l’accessibilità»."))
    if chiari:
        voci.append(_voce("contrasto", "attento", f"{_tante(len(chiari), 'scritta si legge', 'scritte si leggono')} poco sullo sfondo", "Il contrasto è sotto quello consigliato (4,5 a 1, oppure 3 a 1 per le lettere grandi).", chiari))
    else:
        voci.append(_voce("contrasto", "bene", "Le scritte si staccano bene dallo sfondo"))
    if illeggibili:
        voci.append(_voce("lettere", "male", "Alcune scritte si vedono ma non si possono leggere né copiare", "Il carattere non dice quali lettere sono. Si può provare con «Leggi le scansioni» dopo aver trasformato la pagina in immagine.", illeggibili))
    if campi:
        voci.append(_voce("campi", "attento", f"{_tante(len(senza_nome), 'campo del modulo è', 'campi del modulo sono')} senza spiegazione", "Il lettore di schermo legge questa scritta quando si arriva sul campo.",
                          [[c["posti"][0][0], c["posti"][0][1:5], c["etichetta"]] for c in senza_nome], campi=[c["id"] for c in senza_nome][:MOSTRATI])
                    if senza_nome else _voce("campi", "bene", "I campi del modulo hanno una spiegazione"))
    if ordine:
        voci.append(_voce("ordine", "attento", "Il tasto Tab può saltare fra i campi e i link in un ordine strano", "Si sistema da sé: con «Salva una copia corretta» seguirà l’ordine della pagina.", ordine))
    if len(doc) > 20 and not indice:
        voci.append(_voce("indice", "attento", f"Mancano i segnalibri, e le pagine sono {len(doc)}", "Con un indice si arriva subito al punto che serve."))
    if not permessi & 512:
        voci.append(_voce("permessi", "attento", "La protezione del PDF vieta di estrarre il testo", "Alcuni lettori di schermo si fermano. Si toglie con «Sblocca»."))
    return {"voci": voci, "viste": viste, "pagine": len(doc)}


def correggi(doc, r):
    """Quello che si sistema da qui: titolo, lingua, descrizioni di immagini e campi, ordine del tasto Tab."""
    m = compila._m()
    radice = compila._voce(m.pdf_trailer(compila._pdf(doc)), "Root")
    titolo, lingua = " ".join(str(r.get("titolo") or "").split())[:300], str(r.get("lingua") or "")
    if titolo:
        doc.set_metadata({**(doc.metadata or {}), "title": titolo})
        t, v = doc.xref_get_key(doc.pdf_catalog(), "ViewerPreferences")
        x, chiave = (int(v.split()[0]), "") if t == "xref" else (doc.pdf_catalog(), "ViewerPreferences/")
        doc.xref_set_key(x, chiave + "DisplayDocTitle", "true")
    if re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", lingua):
        m.pdf_dict_puts(radice, "Lang", m.pdf_new_text_string(lingua))
    if m.pdf_to_bool(compila._voce(radice, "MarkInfo", "Marked")):
        senza = {x for x, _, _ in _struttura(doc)[0]}
        for x, testo in (r.get("figure") or {}).items():
            testo = " ".join(str(testo or "").split())[:1000]
            if testo and str(x).isdigit() and int(x) in senza:
                m.pdf_dict_puts(compila._ogg(doc, int(x)), "Alt", m.pdf_new_text_string(testo))
    testi = {int(k): " ".join(str(v or "").split())[:400] for k, v in (r.get("campi") or {}).items() if str(k).isdigit() and str(v or "").strip()}
    for p in doc:
        if any(True for _ in p.annot_xrefs()):
            doc.xref_set_key(p.xref, "Tabs", "/S")
        if testi:
            for w, o in compila._riquadri(p):
                if w.xref in testi:
                    m.pdf_dict_puts(compila._campo(o), "TU", m.pdf_new_text_string(testi[w.xref]))


# ------------------------------------------------------------ tipografia
def _riquadro(doc, xref, nome):
    t, v = doc.xref_get_key(xref, nome)
    n = [float(x) for x in re.findall(r"-?\d*\.?\d+", v)] if t == "array" else []
    return n if len(n) == 4 else None


def _mm(v):
    return f"{v / MM:.0f}"


def _tinte_piatte(doc):
    nomi, fine = set(), time.time() + 3
    for x in range(1, doc.xref_length()):
        if time.time() > fine:
            break
        try:
            testo = doc.xref_object(x, compressed=True)
        except Exception:                        # oggetto rovinato
            continue
        for nome in re.findall(r"/Separation\s*/([^\s/\[\]<>()]+)", testo):
            nome = re.sub(r"#([0-9A-Fa-f]{2})", lambda h: chr(int(h[1], 16)), nome)
            if nome not in ("All", "None", "Black", "Cyan", "Magenta", "Yellow"):
                nomi.add(nome)
    return sorted(nomi)


_COLORI = re.compile(rb"(?<![\w/.(-])((?:-?[\d.]+\s+){3,4})(rg|RG|k|K|scn?|SCN?)\b")


def _nero_misto(v):
    return len(v) == 3 and max(v) < .16 or len(v) == 4 and v[3] > .5 and sum(v[:3]) > .3


def _colori(doc, p, n):
    """Che colori usano davvero testi e disegni di una pagina: "rgb", "cmyk", e "nero" se una scritta nera non e' di solo nero.
    PyMuPDF li da' gia' trasformati in RGB, qui serve com'e' scritto nel PDF."""
    import oggetti
    trovati, scuri = set(), False
    for dati in [p.read_contents()] + [doc.xref_stream(x[0]) or b"" for x in doc.get_page_xobjects(n)]:
        for valori, op in set(_COLORI.findall(dati)):
            try:
                v = [float(x) for x in valori.split()]
            except ValueError:
                continue
            quanti = {b"r": 3, b"k": 4}.get(op.lower()[:1], len(v))
            v = v[-quanti:]
            scuri = scuri or _nero_misto(v)
            if quanti == 4:
                trovati.add("cmyk")
            elif max(v) - min(v) > .02:
                trovati.add("rgb")
    if scuri:                                    # c'e' un nero di piu' colori: e' di qualche scritta?
        if any(t and t[1] and _nero_misto(t[1]) for _, _, tinte in oggetti.corse_con_tinte(p) for t in tinte):
            trovati.add("nero")
    return trovati


def tipografia(doc):
    import pymupdf
    fuori, poche, basse, rgb, neri, sottili, vicini, misure, taglio, carichi = {}, [], [], [], [], [], [], {}, [], []
    quadricromia = False

    def guarda(p, n):
        nonlocal quadricromia
        for f in doc.get_page_fonts(n):
            if f[1] == "n/a" and f[2] != "Type3":
                fuori.setdefault(f[3].split("+")[-1], n)
        # il formato che resta dopo il taglio
        foglio, finito = _riquadro(doc, p.xref, "CropBox") or list(p.mediabox), _riquadro(doc, p.xref, "TrimBox")
        intero, area = p.rect, p.rect
        if finito and finito != foglio:
            alto = foglio[3]
            area = pymupdf.Rect(finito[0] - foglio[0], alto - finito[3], finito[2] - foglio[0], alto - finito[1]) & intero
        misure.setdefault((_mm(min(area.width, area.height)), _mm(max(area.width, area.height))), []).append(n)
        oltre = min(area.x0 - intero.x0, area.y0 - intero.y0, intero.x1 - area.x1, intero.y1 - area.y1) >= (ABBONDANZA - .3) * MM
        colori, bordo = _colori(doc, p, n), False
        dentro = area + (.5, .5, -.5, -.5)
        for i in p.get_image_info():
            r, t = pymupdf.Rect(i["bbox"]), i["transform"]
            largo, alto = (t[0] ** 2 + t[1] ** 2) ** .5, (t[2] ** 2 + t[3] ** 2) ** .5
            if min(largo, alto) < 3 or i["width"] < 3:
                continue
            punti, due = round(min(i["width"] / largo, i["height"] / alto) * 72), i["bpc"] == 1
            if punti < (300 if due else 150):
                poche.append([n, _q(r), f"{punti} punti per pollice"])
            elif punti < (600 if due else 250):
                basse.append([n, _q(r), f"{punti} punti per pollice"])
            colori.add({3: "rgb", 4: "cmyk"}.get(i["colorspace"]))
            bordo = bordo or not dentro.contains(r)
        margine = area + (VICINO * MM, VICINO * MM, -VICINO * MM, -VICINO * MM)
        for r, *_ in _tratti(p):
            q = pymupdf.Rect(r)
            if not margine.contains(q) and area.intersects(q) and (not vicini or vicini[-1][0] != n):
                vicini.append([n, _q(r), _scritto(p, r)])
        fine = time.time() + 1.5
        for d in p.get_cdrawings():
            if time.time() > fine:
                break
            r, w = pymupdf.Rect(d["rect"]), d.get("width")
            if d["type"] in ("s", "fs") and w is not None and w < .25 and (not sottili or sottili[-1][0] != n):
                sottili.append([n, _q(r), f"{w:.2f} punti".replace(".", ",")])
            pieno = d.get("fill")
            if pieno and min(pieno) < .98:
                bordo = bordo or not dentro.contains(r)
        if "rgb" in colori:
            rgb.append([n, None, ""])
        if "nero" in colori:
            neri.append([n, None, ""])
        if bordo and not oltre:
            taglio.append([n, None, ""])
        if "cmyk" in colori:
            quadricromia = True
            troppo = _inchiostro(p, pymupdf)
            if troppo > 305:
                carichi.append([n, None, f"fino al {troppo}%"])
    viste = _su_pagine(doc, guarda)
    with _blocco_pdf:
        piatte = _tinte_piatte(doc)

    voci = [_voce("caratteri", "male", f"{_tante(len(fuori), 'carattere non è', 'caratteri non sono')} dentro il file", "In tipografia potrebbero essere sostituiti e il testo cambierebbe aspetto. Con Esporta, PDF/A, Plico li mette nel file.",
                  [[n, None, nome] for nome, n in fuori.items()]) if fuori else _voce("caratteri", "bene", "I caratteri sono tutti dentro il file")]
    if poche:
        voci.append(_voce("sgranate", "male", f"{_tante(len(poche), 'immagine uscirà sgranata', 'immagini usciranno sgranate')}", "Sono sotto i 150 punti per pollice alla misura in cui stanno sul foglio: rimpiccioliscile o usa un originale più grande.", poche))
    if basse:
        voci.append(_voce("basse", "attento", f"{_tante(len(basse), 'immagine è', 'immagini sono')} un po’ sotto i 300 punti per pollice consigliati", "Di solito vanno bene, tranne nelle stampe da guardare da vicino.", basse))
    if not poche and not basse:
        voci.append(_voce("sgranate", "bene", "Le immagini sono abbastanza definite"))
    if rgb:
        voci.append(_voce("rgb", "attento", f"Colori da schermo (RGB) in {_tante(len(rgb), 'pagina', 'pagine')}", "La tipografia li trasforma in quadricromia: i più accesi, soprattutto blu e verdi, escono più spenti. Per colori precisi chiedi una prova di stampa.", rgb))
    else:
        voci.append(_voce("rgb", "bene", "Nessun colore da schermo (RGB)"))
    if neri:
        voci.append(_voce("nero", "attento", f"In {_tante(len(neri), 'pagina', 'pagine')} il testo nero non è di solo nero", "In stampa può uscire fatto con più colori: se non combaciano alla perfezione, le lettere piccole hanno un alone. Chiedi alla tipografia di stamparlo col solo nero.", neri))
    if piatte:
        voci.append(_voce("piatte", "info", f"{_tante(len(piatte), 'tinta piatta', 'tinte piatte')}: {', '.join(piatte[:8])}", "Ognuna è una lastra in più, e un costo: se non le vuoi, chiedi la conversione in quadricromia."))
    if quadricromia:
        voci.append(_voce("inchiostro", "attento", "Troppo inchiostro in qualche punto", "Oltre il 300% la carta può non asciugare o macchiare il foglio vicino.", carichi) if carichi else _voce("inchiostro", "bene", "La quantità di inchiostro va bene"))
    if taglio:
        voci.append(_voce("abbondanza", "male", f"In {_tante(len(taglio), 'pagina', 'pagine')} il colore arriva al bordo senza abbondanza", f"Servono almeno {ABBONDANZA} mm di sfondo oltre il taglio, altrimenti può restare un filo bianco. Si aggiunge nel programma con cui hai impaginato.", taglio))
    else:
        voci.append(_voce("abbondanza", "bene", "Niente di colorato finisce sul taglio senza abbondanza"))
    voci.append(_voce("margini", "attento", f"In {_tante(len(vicini), 'pagina', 'pagine')} il testo è a meno di {VICINO} mm dal bordo", "Il taglio può mangiarne un pezzo.", vicini) if vicini else _voce("margini", "bene", f"Il testo è lontano almeno {VICINO} mm dal bordo"))
    if sottili:
        voci.append(_voce("linee", "attento", "Ci sono linee molto sottili", "Sotto 0,25 punti possono sparire in stampa.", sottili))
    ordinate = sorted(misure.items(), key=lambda v: -len(v[1]))
    formati = ", ".join(f"{a} × {b} mm" for (a, b), _ in ordinate[:4])
    voci.append(_voce("formato", "attento", "Le pagine non hanno tutte la stessa misura", formati + ".", [[v[0], None, f"{a} × {b} mm"] for (a, b), v in ordinate[1:]]) if len(misure) > 1 else _voce("formato", "bene", f"Tutte le pagine misurano {formati}"))
    voci.append(_voce("quante", "info", f"{_tante(len(doc), 'pagina', 'pagine')}" + (", multiplo di 4: va bene per un opuscolo" if len(doc) % 4 == 0 else f": per un opuscolo piegato ne servirebbero {len(doc) + 4 - len(doc) % 4}")))
    return {"voci": voci, "viste": viste, "pagine": len(doc)}


def _inchiostro(p, pymupdf):
    """La percentuale massima di inchiostro, senza contare i puntini isolati."""
    f = p.get_pixmap(dpi=36, colorspace=pymupdf.csCMYK, alpha=False)
    s = f.samples
    somme = sorted((sum(s[i:i + 4]) for i in range(0, len(s), 4)), reverse=True)
    return round(somme[min(len(somme) - 1, 12)] / 2.55) if somme else 0
