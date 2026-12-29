"""Documenti inventati per i test: nessun dato vero."""
import io
import zipfile

CF = "RSSMRA85T10A562S"                  # codice fiscale di esempio, valido nella forma
IBAN = "IT60X0542811101000000123456"     # IBAN di esempio delle guide bancarie


def pdf(*pagine, titolo=None):
    """Ogni pagina e' una lista di (x, y, testo)."""
    import pymupdf
    doc = pymupdf.open()
    for righe in pagine:
        p = doc.new_page(width=595, height=842)
        for x, y, t in righe:
            p.insert_text((x, y), t, fontsize=12)
    if titolo:
        doc.set_metadata({"author": titolo, "title": titolo})
    return doc.tobytes()


def carattere_raro():
    """Una scritta verde con un carattere ridotto alle sue lettere e un nome che Windows non ha."""
    import pymupdf
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    tw = pymupdf.TextWriter(p.rect)
    tw.append((72, 100), "Attestato di prova", font=pymupdf.Font("helv"), fontsize=20)
    tw.write_text(p, color=(0, 133 / 255, 124 / 255))
    doc.subset_fonts()
    for x in range(1, doc.xref_length()):
        for k in ("BaseFont", "FontName"):
            if doc.xref_get_key(x, k)[0] == "name":
                doc.xref_set_key(x, k, "/ABCDEF+Inventato-Regular")
    return doc.tobytes()


def da_tipografia():
    """Scritte in CMYK, con una tinta piatta (anche dentro un modulo grafico), in solo nero e in RGB, tutte di Helvetica."""
    import pymupdf
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    p.insert_font("helv")

    def nuovo(testo, dati=None):
        x = doc.get_new_xref()
        doc.update_object(x, testo)
        if dati is not None:
            doc.update_stream(x, dati)
        return x
    tinta = nuovo("[/Separation/PANTONE#20185#20C/DeviceCMYK<</FunctionType 2/Domain[0 1]/C0[0 0 0 0]/C1[0 0.93 0.79 0]/N 1>>]")
    x = int(doc.xref_get_key(p.xref, "Resources")[1].split()[0])
    font = doc.xref_get_key(x, "Font")[1]
    modulo = nuovo(f"<</Type/XObject/Subtype/Form/BBox[0 0 595 842]/Resources<</Font {font}/ColorSpace<</Rosso {tinta} 0 R>>>>>>",
                   b"BT /helv 14 Tf /Rosso cs 0.5 scn 1 0 0 1 72 600 Tm (Rosso nel modulo) Tj ET")
    doc.xref_set_key(x, "ColorSpace", f"<</T1 {tinta} 0 R>>")
    doc.xref_set_key(x, "XObject", f"<</M1 {modulo} 0 R>>")
    c = nuovo("<<>>", b"BT /helv 14 Tf 0.1 0.9 0.8 0.05 k 1 0 0 1 72 740 Tm (Titolo in quadricromia) Tj ET "
              b"BT /helv 14 Tf /T1 cs 1 scn 1 0 0 1 72 700 Tm (Scritta con tinta piatta) Tj ET "
              b"BT /helv 14 Tf 0 g 1 0 0 1 72 660 Tm (Testo in solo nero ) Tj 1 0 0 rg (e rosso acceso) Tj ET q /M1 Do Q")
    doc.xref_set_key(p.xref, "Contents", f"{c} 0 R")
    return doc.tobytes()


def lettera():
    return pdf([(72, 100, "Gentile cliente, il preventivo scade domani."), (72, 130, "Importo totale 250 euro")],
               [(72, 100, "Seconda pagina del documento")], [(72, 100, "Terza pagina del documento")], titolo="Autore Inventato")


def protetto(password="", divieti=True):
    """Con password di apertura, oppure che si apre da solo ma non lascia fare niente (solo password dei permessi)."""
    import pymupdf
    with pymupdf.open(stream=lettera(), filetype="pdf") as d:
        return d.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw="capo", permissions=0 if divieti else -1)


def modulo():
    return pdf([(72, 100, "Nome: ______________________________"), (72, 150, "Scuola: ____________________________"),
                (72, 200, "Note: ______________________________")])


def da_controllare():
    """Quasi tutto quello che «Controlla il PDF» deve trovare: struttura senza descrizioni, colori da schermo, immagine sgranata sul bordo."""
    import pymupdf
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    p.insert_text((72, 100), "Avviso della biblioteca", fontsize=20, color=(0, 0, 0))
    p.insert_text((72, 140), "Questa scritta grigia si legge a fatica", fontsize=11, color=(.75, .75, .75))
    p.draw_rect((72, 160, 300, 190), color=None, fill=(0, 0, 0))
    p.insert_text((80, 180), "Bianco su nero va benissimo", fontsize=11, color=(1, 1, 1))
    p.insert_text((200, 836), "troppo vicino al bordo", fontsize=10)
    p.draw_line((72, 220), (300, 220), color=(0, 0, 0), width=.1)
    foto = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 60, 40), False)
    foto.set_rect(foto.irect, (20, 140, 90))
    p.insert_image((395, 700, 595, 833), pixmap=foto)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(72, 90, 200, 104), "uri": "https://example.org"})
    x = [doc.get_new_xref() for _ in range(5)]
    doc.update_object(x[0], f"<</Type/StructTreeRoot/K {x[1]} 0 R/RoleMap<</Titolo/H1>>>>")
    doc.update_object(x[1], f"<</S/Document/P {x[0]} 0 R/K[{x[2]} 0 R {x[3]} 0 R {x[4]} 0 R]>>")
    doc.update_object(x[2], f"<</S/Titolo/P {x[1]} 0 R/Pg {p.xref} 0 R>>")
    doc.update_object(x[3], f"<</S/Figure/P {x[1]} 0 R/Pg {p.xref} 0 R/A<</O/Layout/BBox[395 9 595 142]>>>>")
    doc.update_object(x[4], f"<</S/H3/P {x[1]} 0 R/Pg {p.xref} 0 R>>")
    doc.xref_set_key(doc.pdf_catalog(), "StructTreeRoot", f"{x[0]} 0 R")
    doc.xref_set_key(doc.pdf_catalog(), "MarkInfo", "<</Marked true>>")
    return doc.tobytes()


def compilabile(giro=0):
    """Un modulo con tutti i tipi di campo, su due pagine."""
    import pymupdf
    doc = pymupdf.open()
    doc.new_page(width=595, height=842), doc.new_page(width=595, height=842)
    p, q = doc[0], doc[1]
    for y, t in ((100, "Nome e cognome:"), (140, "Nato il:"), (180, "Primo importo:"), (220, "Secondo importo:"), (260, "Totale:"), (300, "Scuola:"), (340, "Lingue:"), (480, "Note:")):
        p.insert_text((72, y), t, fontsize=12)
    for x, t in ((100, "Primaria"), (200, "Media")):
        p.insert_text((x, 440), t, fontsize=12)
    q.insert_text((72, 100), "Accetto le condizioni", fontsize=12)

    def campo(p, tipo, nome, rect, **k):
        w = pymupdf.Widget()
        w.field_type, w.field_name, w.rect = getattr(pymupdf, "PDF_WIDGET_TYPE_" + tipo), nome, pymupdf.Rect(rect)
        for a, b in k.items():
            setattr(w, a, b)
        p.add_widget(w)
        return next(x for x in p.widgets() if x.field_name == nome and abs(x.rect.x0 - rect[0]) < 1).xref
    x = campo(p, "TEXT", "f1_01", (200, 86, 420, 104), field_flags=2)
    x = campo(p, "TEXT", "nascita", (200, 126, 300, 144), script_format='AFDate_FormatEx("dd/mm/yyyy");')
    doc.xref_set_key(x, "TU", pymupdf.get_pdf_str("Data di nascita"))
    numero = 'AFNumber_Format(2, 0, 0, 0, "", false);'
    campo(p, "TEXT", "a", (200, 166, 300, 184), script_format=numero)
    campo(p, "TEXT", "b", (200, 206, 300, 224), script_format=numero)
    campo(p, "TEXT", "tot", (200, 246, 300, 264), script_format=numero, script_calc='AFSimple_Calculate("SUM", new Array("a", "b"));')
    campo(p, "COMBOBOX", "scuola", (200, 286, 300, 304), choice_values=[("gal", "Galilei"), ("vol", "Volta"), ("fer", "Fermi")])
    campo(p, "LISTBOX", "lingue", (200, 326, 300, 390), choice_values=["Inglese", "Francese", "Tedesco"], field_flags=1 << 21)
    campo(p, "TEXT", "note", (200, 466, 420, 540), field_flags=1 << 12, text_maxlen=60)
    campo(p, "TEXT", "ufficio", (200, 560, 420, 580), field_flags=1, field_value="Riservato all'ufficio")
    campo(q, "CHECKBOX", "accetto", (200, 88, 214, 102), field_flags=2)
    # una scelta fra due pallini, senza il disegno di quello segnato
    gruppo, due = doc.get_new_xref(), []
    for x, stato in ((80, "primaria"), (180, "media")):
        n = doc.get_new_xref()
        doc.update_object(n, f"<</Type/Annot/Subtype/Widget/Parent {gruppo} 0 R/F 4/AS/Off/MK<</CA(l)>>/Rect[{x} 398 {x + 14} 412]/AP<</D<</{stato} null>>>>/P {p.xref} 0 R>>")
        due.append(n)
    doc.update_object(gruppo, f"<</FT/Btn/Ff {1 << 15}/T(grado)/TU(Grado di scuola)/Kids[{due[0]} 0 R {due[1]} 0 R]>>")
    for n, stato in zip(due, ("primaria", "media")):
        vuoto = doc.get_new_xref()
        doc.update_object(vuoto, "<</Type/XObject/Subtype/Form/BBox[0 0 14 14]>>")
        doc.update_stream(vuoto, b"q Q")
        doc.xref_set_key(n, "AP", f"<</D<</{stato} {vuoto} 0 R/Off {vuoto} 0 R>>/N<</Off {vuoto} 0 R>>>>")
    annotazioni = doc.xref_get_key(p.xref, "Annots")[1]
    doc.xref_set_key(p.xref, "Annots", annotazioni[:-1] + f" {due[0]} 0 R {due[1]} 0 R]")
    obj = doc.pdf_catalog()
    t, v = doc.xref_get_key(obj, "AcroForm")
    chiave = "Fields"
    if t == "xref":
        obj = int(v.split()[0])
    else:
        chiave = "AcroForm/Fields"
    doc.xref_set_key(obj, chiave, doc.xref_get_key(obj, chiave)[1][:-1] + f" {gruppo} 0 R]")
    for x in (p, q):
        x.set_rotation(giro)
    return doc.tobytes()


def tabella():
    import pymupdf
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    for r, riga in enumerate([("Articolo", "Pezzi", "Prezzo"), ("Penne", "3", "1.250,50"), ("Quaderni", "10", "12,00")]):
        for c, t in enumerate(riga):
            q = pymupdf.Rect(72 + c * 120, 100 + r * 24, 192 + c * 120, 124 + r * 24)
            p.draw_rect(q, color=(0, 0, 0), width=.8)
            p.insert_text((q.x0 + 5, q.y0 + 16), t, fontsize=11)
    return doc.tobytes()


def foto(w=900, h=600, formato="PNG"):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    for i in range(0, w, 12):
        d.line([(i, 0), (w - i, h)], fill=(i * 7 % 255, i * 3 % 255, 120), width=5)
    b = io.BytesIO()
    img.save(b, formato)
    return b.getvalue()


def firma():
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (400, 160), "white")
    ImageDraw.Draw(img).line([(40, 120), (110, 30), (160, 120), (230, 50), (350, 100)], fill=(10, 20, 120), width=8)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def word():
    import docx
    d = docx.Document()
    d.core_properties.author = "Autore Inventato"
    d.add_paragraph(f"Scrivi a prova.inventata@example.com, codice {CF}.")
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def testo(dati):
    import pymupdf
    with pymupdf.open(stream=dati, filetype="pdf") as d:
        return "\n".join(p.get_text() for p in d)


def attestato():
    import pymupdf
    doc = pymupdf.open()
    p = doc.new_page(width=842, height=595)
    p.insert_text((250, 120), "ATTESTATO DI PARTECIPAZIONE", fontsize=22)
    return doc.tobytes()


def excel(righe, nascoste=()):
    """Un .xlsx come quelli di Excel: stringhe condivise, date e zeri davanti sono numeri con un formato.
    Le celle sono testi oppure (numero, stile): 1 = data, 2 = 00000, 3 = euro, 4 = percentuale."""
    condivise, corpo = [], ""
    for r, riga in enumerate(righe, 1):
        corpo += f'<row r="{r}"' + (' hidden="1"' if r - 1 in nascoste else "") + ">"
        for c, v in enumerate(riga):
            if v in ("", None):
                continue
            dove = f'r="{chr(65 + c)}{r}"'
            if isinstance(v, tuple):
                corpo += f'<c {dove} s="{v[1]}"><v>{v[0]}</v></c>'
            else:
                condivise.append(v)
                corpo += f'<c {dove} t="s"><v>{len(condivise) - 1}</v></c>'
        corpo += "</row>"
    M = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    parti = {
        "xl/workbook.xml": f'<workbook {M} xmlns:r="{R}"><sheets><sheet name="Alunni" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{R}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f"<worksheet {M}><sheetData>{corpo}</sheetData></worksheet>",
        "xl/sharedStrings.xml": f"<sst {M}>" + "".join(f"<si><r><t>{v[:2]}</t></r><r><t>{v[2:]}</t></r></si>" for v in condivise) + "</sst>",
        "xl/styles.xml": f'<styleSheet {M}><numFmts><numFmt numFmtId="164" formatCode="00000"/><numFmt numFmtId="165" formatCode="#,##0.00\\ &quot;€&quot;"/></numFmts>'
                         '<cellXfs><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="164"/><xf numFmtId="165"/><xf numFmtId="9"/></cellXfs></styleSheet>'}
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for nome, testo in parti.items():
            z.writestr(nome, testo)
    return b.getvalue()


def alunni():
    return excel([("Classe inventata",), ("Cognome", "Nome", "Nato il", "CAP"), ("Rossi", "Maria", (39000, 1), (184, 2)),
                  ("Șerban", "Łukasz", (39001.5, 1), (20100, 2)), ("Nascosto", "Aldo", (39002, 1), (100, 2)), ("D’Amico", "Zoë", (39003, 1), (90100, 2))], nascoste=[4])


def scansione(righe, giro=0):
    """Una pagina fotografata (solo pixel). Restituisce il PDF e, per ogni parola, dov'e' davvero: {parola: (x0, x1)} in punti."""
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1654, 2339), "white")
    d, f, dove = ImageDraw.Draw(img), ImageFont.truetype("arial.ttf", 34), {}
    for i, riga in enumerate(righe):
        d.text((150, 200 + i * 70), riga, font=f, fill=(20, 20, 20))
        for j, w in enumerate(riga.split()):
            prima = " ".join(riga.split()[:j]) + (" " if j else "")
            a = 150 + d.textlength(prima, font=f)
            q = d.textbbox((a, 0), w, font=f)
            dove[w] = (q[0] * 595 / 1654, q[2] * 595 / 1654)
    b = io.BytesIO()
    img.save(b, "JPEG", quality=85)
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    p.insert_image(p.rect, stream=b.getvalue(), keep_proportion=False)
    p.set_rotation(giro)
    return doc.tobytes(), dove


def disegni(giro=0):
    """Due pagine piene di cose: d0 fondo colorato, d1 riquadro, d2 linea dentro, d3 cerchio dentro, d4 linea lunga, d5 e d6 immagini
    sovrapposte, d7 e d8 dentro un modulo grafico usato anche a pagina 2; poi una scritta girata e un'annotazione."""
    import pymupdf as m
    d = m.open()
    p = d.new_page(width=400, height=300)
    p.draw_rect(p.rect, color=None, fill=(1, 1, .93))
    p.draw_rect((50, 50, 200, 150), color=(0, 0, 0), fill=(.9, .9, 1))
    p.draw_line((60, 100), (190, 100), color=(1, 0, 0), width=2)
    p.draw_circle((125, 75), 15, color=(0, .5, 0))
    p.draw_line((30, 125), (380, 125), color=(0, 0, 1))
    p.insert_text((70, 140), "Testo sopra (il) disegno")
    p.insert_text((300, 200), "Girata", rotate=90)
    for k, r in ((90, (250, 20, 300, 53)), (160, (260, 25, 320, 65))):
        px = m.Pixmap(m.csRGB, (0, 0, 30, 20))
        px.clear_with(k)
        p.insert_image(r, pixmap=px, keep_proportion=False)
    with m.open() as f:
        q = f.new_page(width=100, height=100)
        q.draw_rect((10, 10, 50, 50), fill=(1, 0, 0))
        q.draw_rect((60, 60, 90, 90), fill=(0, 1, 0))
        p.show_pdf_page(m.Rect(220, 180, 280, 240), f, 0)
        d.new_page(width=400, height=300).show_pdf_page(m.Rect(220, 180, 280, 240), f, 0)
    p = d[0]
    p.add_rect_annot((320, 220, 370, 260))
    p.set_rotation(giro)
    return d.tobytes()


def verbale():
    """Due paragrafi, un riquadro col testo, un link, una scritta girata, un campo e il numero di pagina in fondo."""
    import pymupdf
    d = pymupdf.open()
    p = d.new_page()
    testo = "Il consiglio inventato si riunisce alle ore nove per discutere il calendario delle prove e la scelta dei libri. Tutti approvano la proposta e fissano la data del prossimo incontro."
    p.insert_textbox((60, 85, 535, 150), testo, fontsize=11, fontname="tiro")
    p.insert_textbox((60, 150, 535, 215), testo.replace("Il consiglio", "La commissione"), fontsize=11, fontname="tiro")
    p.draw_rect((60, 225, 300, 265), color=(0, .4, .7), fill=(.9, .95, 1))
    p.insert_text((70, 250), "Riquadro con testo", fontsize=12)
    p.insert_text((60, 300), "Visita il sito", fontsize=12)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(60, 288, 205, 304), "uri": "https://example.com/scuola"})
    p.insert_text((500, 330), "Girata", fontsize=12, rotate=90)
    w = pymupdf.Widget()
    w.field_name, w.field_type, w.rect, w.field_value = "nome", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(60, 330, 250, 350), "Inventato"
    p.add_widget(w)
    p.insert_text((280, 820), "Pagina 1", fontsize=9)
    return d.tobytes()


def paragrafi():
    """Una lettera impaginata: titolo, giustificato con un grassetto in mezzo, elenco puntato, testo a sinistra, indirizzo stretto."""
    import pymupdf as m
    d = m.open()
    p = d.new_page(width=595, height=842)
    lungo = ("Con la presente si comunica che il corso di informatica comincia lunedì prossimo e che <b>la frequenza è obbligatoria</b> "
             "per tutti gli iscritti, salvo diversa indicazione della segreteria, che resta aperta ogni mattina per le informazioni.")
    p.insert_htmlbox(m.Rect(60, 60, 530, 100), "<h2 style='font-family:sans-serif'>Avviso agli studenti</h2>")
    p.insert_htmlbox(m.Rect(60, 110, 530, 220), f"<p style='font-family:sans-serif;font-size:11px;text-align:justify'>{lungo}</p>")
    p.insert_htmlbox(m.Rect(60, 230, 530, 330), "<ul style='font-family:sans-serif;font-size:11px'><li>Portare un documento di identità valido e la ricevuta del pagamento, "
                     "che si ritira allo sportello del primo piano nelle ore di apertura.</li><li>Voce corta</li></ul>")
    p.insert_htmlbox(m.Rect(60, 340, 530, 440), f"<p style='font-family:serif;font-size:12px'>{lungo.replace('<b>', '').replace('</b>', '')}</p>")
    for i, t in enumerate(("Istituto Inventato", "Via dei Test 12", "00100 Roma")):
        p.insert_text((400, 500 + i * 14), t, fontsize=11)
    return d.tobytes()


# ------------------------------------------------------------ firme digitali: tutto inventato, certificati compresi
def accoda(dati, oggetti):
    """Aggiunge al PDF gli oggetti {numero: byte} in fondo, senza toccare quello che c'e' (come fanno i programmi che firmano)."""
    import re
    import pymupdf
    with pymupdf.open(stream=dati, filetype="pdf") as d:
        radice, quanti = d.pdf_catalog(), max(d.xref_length(), max(oggetti) + 1)
    prima, fuori, posti = int(re.findall(rb"startxref\s+(\d+)", dati)[-1]), bytearray(dati + b"\n"), {}
    for n, corpo in oggetti.items():
        posti[n] = len(fuori)
        fuori += b"%d 0 obj\n" % n + corpo + b"\nendobj\n"
    inizio = len(fuori)
    fuori += b"xref\n" + b"".join(b"%d 1\n%010d 00000 n \n" % (n, p) for n, p in sorted(posti.items()))
    return bytes(fuori + b"trailer\n<</Size %d/Root %d 0 R/Prev %d>>\nstartxref\n%d\n%%%%EOF\n" % (quanti, radice, prima, inizio))


def certificato(nome="Maria Prova", giorni=(-30, 300)):
    from datetime import datetime, timedelta, timezone
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    ora, chiave = datetime.now(timezone.utc), rsa.generate_private_key(65537, 2048)
    n = lambda t: x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, t)])
    return chiave, x509.CertificateBuilder().subject_name(n(nome)).issuer_name(n("Autorità inventata")).public_key(chiave.public_key()).serial_number(x509.random_serial_number()) \
        .not_valid_before(ora + timedelta(days=giorni[0])).not_valid_after(ora + timedelta(days=giorni[1])).sign(chiave, hashes.SHA256())


def p7m(dati=None, *chi, staccata=False):
    """Una busta firmata con dentro i dati; piu' persone firmano la stessa busta."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization import Encoding, pkcs7
    b = pkcs7.PKCS7SignatureBuilder().set_data(dati or lettera())
    for chiave, cert in chi or [certificato()]:
        b = b.add_signer(cert, chiave, hashes.SHA256())
    return b.sign(Encoding.DER, [pkcs7.PKCS7Options.Binary] + ([pkcs7.PKCS7Options.DetachedSignature] if staccata else []))


def p7m_a_pezzi(dati, chi=None, pezzo=1000):
    """La stessa busta come la scrivono molti programmi di firma: lunghezze non dichiarate e documento a pezzi (BER)."""
    from asn1crypto import cms
    c = cms.ContentInfo.load(p7m(dati, *([chi] if chi else [])))["content"]
    tlv = lambda segno, corpo: segno + (bytes([len(corpo)]) if len(corpo) < 128 else b"\x82" + len(corpo).to_bytes(2, "big")) + corpo
    aperto = lambda segno, *parti: segno + b"\x80" + b"".join(parti) + b"\0\0"
    pezzi = [tlv(b"\x04", dati[i:i + pezzo]) for i in range(0, len(dati), pezzo)]
    dentro = aperto(b"\x30", c["encap_content_info"]["content_type"].dump(), aperto(b"\xa0", aperto(b"\x24", *pezzi)))
    return aperto(b"\x30", cms.ContentType("signed_data").dump(), aperto(b"\xa0", aperto(b"\x30", c["version"].dump(), c["digest_algorithms"].dump(), dentro, c["certificates"].dump(), c["signer_infos"].dump())))


def firmato(dati=None, chi=None, attributi=True):
    """Il PDF firmato davvero, con un aggiornamento in coda; si puo' ripetere per avere piu' firme."""
    import re
    import pymupdf
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization import Encoding, pkcs7
    dati = dati or lettera()
    chiave, cert = chi or certificato()
    with pymupdf.open(stream=dati, filetype="pdf") as d:
        n, radice, pagina = d.xref_length(), d.pdf_catalog(), d.page_xref(0)
        catalogo = d.xref_object(radice, compressed=True)
        altri = re.findall(r"\d+ 0 R", d.xref_get_key(radice, "AcroForm/Fields")[1])
    catalogo = re.sub(r"/AcroForm<<.*?>>", "", catalogo)
    modulo = "/AcroForm<</SigFlags 3/Fields[%s]>>" % " ".join(altri + [f"{n} 0 R"])
    vuoto = b"0" * 6000
    fuori = accoda(dati, {radice: (catalogo[:-2] + modulo + ">>").encode(),
                          n: b"<</FT/Sig/T(Firma%d)/Type/Annot/Subtype/Widget/Rect[0 0 0 0]/P %d 0 R/V %d 0 R>>" % (n, pagina, n + 1),
                          n + 1: b"<</Type/Sig/Filter/Adobe.PPKLite/SubFilter/adbe.pkcs7.detached/Reason(Approvo)/M(D:20260102101500+01'00')"
                                 b"/ByteRange[0 1111111111 2222222222 3333333333]/Contents<" + vuoto + b">>>"})
    a = fuori.rindex(vuoto) - 1
    b = a + len(vuoto) + 2
    tratti = b"/ByteRange[0 %d %d %d]" % (a, b, len(fuori) - b)
    segnaposto = b"/ByteRange[0 1111111111 2222222222 3333333333]"
    fuori = fuori.replace(segnaposto, tratti.ljust(len(segnaposto)))
    scelte = [pkcs7.PKCS7Options.DetachedSignature, pkcs7.PKCS7Options.Binary] + ([] if attributi else [pkcs7.PKCS7Options.NoAttributes])
    firma = pkcs7.PKCS7SignatureBuilder().set_data(fuori[:a] + fuori[b:]).add_signer(cert, chiave, hashes.SHA256()).sign(Encoding.DER, scelte)
    return fuori[:a + 1] + firma.hex().encode().ljust(len(vuoto), b"0") + fuori[b - 1:]


class Gestori:
    """Un'Europa inventata: elenco europeo ed elenco italiano firmati, un gestore, e il suo servizio che dice se un certificato e' revocato.
    scarica() prende il posto di identita._scarica: nessuna prova usa internet."""
    def __init__(self, stato="granted", dal="2015-01-01T00:00:00Z", storia=()):
        self.firma_europea, self.firma_italiana, self.ca, self.marche = (self._ente(n) for n in ("Elenco europeo", "Elenco italiano", "Gestore Inventato CA", "Marche Inventate CA"))
        self.revocati, self.chiesti, self.guasti, self.ocsp_di = {}, [], set(), self.ca
        servizi = self._servizio("CA/QC", self.ca[1], stato, dal, storia) + self._servizio("TSA/QTST", self.marche[1], "granted", "2015-01-01T00:00:00Z", ())
        self.italiano = self.firma_xml(self._elenco(f"<TrustServiceProviderList><TrustServiceProvider><TSPInformation><TSPName><Name xml:lang='it'>Gestore Inventato</Name></TSPName>"
                                                    f"</TSPInformation><TSPServices>{servizi}</TSPServices></TrustServiceProvider></TrustServiceProviderList>"), self.firma_italiana)
        punta = lambda dove, url, cert: f"<OtherTSLPointer>{self._b64(cert)}<TSLLocation>{url}</TSLLocation><AdditionalInformation><SchemeTerritory>{dove}</SchemeTerritory></AdditionalInformation></OtherTSLPointer>"
        self.europeo = self.firma_xml(self._elenco("<PointersToOtherTSL>" + punta("EU", "https://prova.test/eu.xml", self.firma_europea[1]) + punta("IT", "https://prova.test/it.xml", self.firma_italiana[1])
                                                   + "</PointersToOtherTSL>"), self.firma_europea)

    @staticmethod
    def _b64(cert):
        import base64
        from cryptography.hazmat.primitives.serialization import Encoding
        return "<ServiceDigitalIdentity><DigitalId><X509Certificate>" + base64.b64encode(cert.public_bytes(Encoding.DER)).decode() + "</X509Certificate></DigitalId></ServiceDigitalIdentity>"

    @staticmethod
    def _elenco(dentro, scade="2099-01-01T00:00:00Z"):
        return f"<TrustServiceStatusList xmlns='http://uri.etsi.org/02231/v2#'><SchemeInformation><NextUpdate><dateTime>{scade}</dateTime></NextUpdate></SchemeInformation>{dentro}</TrustServiceStatusList>"

    def _servizio(self, tipo, cert, stato, dal, storia):
        voce = lambda s, d: f"<ServiceTypeIdentifier>http://uri.etsi.org/TrstSvc/Svctype/{tipo}</ServiceTypeIdentifier>{self._b64(cert)}<ServiceStatus>http://uri.etsi.org/TrstSvc/TrustedList/Svcstatus/{s}</ServiceStatus><StatusStartingTime>{d}</StatusStartingTime>"
        return f"<TSPService><ServiceInformation>{voce(stato, dal)}</ServiceInformation><ServiceHistory>" + "".join(f"<ServiceHistoryInstance>{voce(*v)}</ServiceHistoryInstance>" for v in storia) + "</ServiceHistory></TSPService>"

    def _ente(self, nome):
        return self.rilascia(nome, None, ca=True)

    def rilascia(self, nome, da="ca", giorni=(-3000, 300), qualificato=True, ca=False):
        """(chiave, certificato) rilasciato dal gestore, o da chi si vuole; da=None: fatto in proprio."""
        from datetime import datetime, timedelta, timezone
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import AuthorityInformationAccessOID as AIA, NameOID
        ora, chiave = datetime.now(timezone.utc), ec.generate_private_key(ec.SECP256R1())
        n = x509.Name([x509.NameAttribute(NameOID.COUNTRY_NAME, "IT"), x509.NameAttribute(NameOID.COMMON_NAME, nome)])
        capo = self.ca if da == "ca" else da
        b = x509.CertificateBuilder().subject_name(n).issuer_name(capo[1].subject if capo else n).public_key(chiave.public_key()).serial_number(x509.random_serial_number()) \
            .not_valid_before(ora + timedelta(days=giorni[0])).not_valid_after(ora + timedelta(days=giorni[1])).add_extension(x509.BasicConstraints(ca, None), True)
        if not ca:
            b = b.add_extension(x509.AuthorityInformationAccess([x509.AccessDescription(AIA.OCSP, x509.UniformResourceIdentifier("http://ocsp.test/"))]), False)
            if qualificato:
                b = b.add_extension(x509.UnrecognizedExtension(x509.ObjectIdentifier("1.3.6.1.5.5.7.1.3"), b"\x30\x0a\x30\x08\x06\x06\x04\x00\x8e\x46\x01\x01"), False)
        return chiave, b.sign(capo[0] if capo else chiave, hashes.SHA256())

    @staticmethod
    def firma_xml(testo, chi):
        import base64
        import hashlib
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
        from lxml import etree
        radice, canone = etree.fromstring(testo), "http://www.w3.org/2001/10/xml-exc-c14n#"
        forma = lambda e: etree.tostring(e, method="c14n", exclusive=True)
        impronta = base64.b64encode(hashlib.sha256(forma(radice)).digest()).decode()
        firma = etree.fromstring(f"""<Signature xmlns="http://www.w3.org/2000/09/xmldsig#"><SignedInfo><CanonicalizationMethod Algorithm="{canone}"/>
<SignatureMethod Algorithm="http://www.w3.org/2001/04/xmldsig-more#ecdsa-sha256"/><Reference URI=""><Transforms><Transform Algorithm="http://www.w3.org/2000/09/xmldsig#enveloped-signature"/>
<Transform Algorithm="{canone}"/></Transforms><DigestMethod Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/><DigestValue>{impronta}</DigestValue></Reference></SignedInfo><SignatureValue/></Signature>""")
        r, s = decode_dss_signature(chi[0].sign(forma(firma[0]), ec.ECDSA(hashes.SHA256())))
        firma[1].text = base64.b64encode(r.to_bytes(32, "big") + s.to_bytes(32, "big")).decode()
        radice.append(firma)
        return etree.tostring(radice)

    def scarica(self, url, dati=None, tipo=None, massimo=0, firmato=False):
        import identita
        self.chiesti.append(url)
        if url in self.guasti or "tutto" in self.guasti:
            raise identita.NienteInternet(url)
        if url == identita.ELENCO_EUROPEO:
            return self.europeo
        if url == "https://prova.test/it.xml":
            return self.italiano
        if url == "http://ocsp.test/":
            return self._ocsp(dati)
        raise identita.NienteInternet(url)

    def _ocsp(self, dati):
        from datetime import datetime, timedelta, timezone
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.serialization import Encoding
        from cryptography.x509 import ocsp
        q, ora = ocsp.load_der_ocsp_request(dati), datetime.now(timezone.utc)
        quando = self.revocati.get(q.serial_number)
        return ocsp.OCSPResponseBuilder().add_response_by_hash(
            q.issuer_name_hash, q.issuer_key_hash, q.serial_number, q.hash_algorithm, ocsp.OCSPCertStatus.REVOKED if quando else ocsp.OCSPCertStatus.GOOD,
            ora - timedelta(minutes=5), ora + timedelta(days=1), quando, None).responder_id(ocsp.OCSPResponderEncoding.HASH, self.ocsp_di[1]) \
            .sign(self.ocsp_di[0], hashes.SHA256()).public_bytes(Encoding.DER)
