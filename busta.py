"""I file .p7m: una busta firmata con dentro un documento, che di solito e' un PDF. Qui si apre la busta e si tira fuori il documento,
byte per byte com'era prima della firma. Chi ha firmato lo controlla firme.py.

La busta puo' essere scritta in binario o in lettere (base64), e puo' contenerne un'altra: contratto.pdf.p7m.p7m.
"""
import base64
import re
import time
import uuid

DURATA = 3600
MAX_BUSTE = 20           # una dentro l'altra
aperte = {}              # id -> {"buste": [dalla piu' interna], "quando"}


def _binaria(dati):
    """La busta in binario. I byte di partenza, se non e' scritta in lettere."""
    testo = dati.strip()
    if testo[:1] == b"\x30" and testo[1:2] >= b"\x80" or not testo:
        return dati
    testo = re.sub(rb"-----[A-Z0-9 ]+-----|\s", b"", testo)
    if not re.fullmatch(rb"[A-Za-z0-9+/]+=*", testo):
        return dati
    try:
        return base64.b64decode(testo + b"=" * (-len(testo) % 4))
    except ValueError:
        return dati


def _compatta(d):
    """Riscrive una busta «a pezzi» (BER) con il documento in un pezzo solo. Molti programmi di firma lo dividono ogni 1000 byte, e la
    libreria che legge le buste con decine di migliaia di pezzi ci mette minuti. Quello che e' gia' in un pezzo solo resta com'e'."""
    def testa(p):
        """(dove comincia il contenuto, quanto e' lungo o None se non e' dichiarato)"""
        p += 1
        if d[p - 1] & 31 == 31:                  # numero del campo su piu' byte
            while d[p] & 128:
                p += 1
            p += 1
        n, p = d[p], p + 1
        if n < 128:
            return p, n
        return (p, None) if n == 128 else (p + (n & 127), int.from_bytes(d[p:p + (n & 127)], "big"))

    def lungo(n):
        b = n.to_bytes((n.bit_length() + 7) // 8 or 1, "big")
        return b if n < 128 else bytes([128 | len(b)]) + b

    def leggi(p, livello):
        """(il pezzo riscritto, il suo contenuto, dove finisce, e' cambiato?)"""
        inizio, segno = p, d[p]
        dentro, n = testa(p)
        if n is not None and dentro + n > len(d) or livello > 60:
            raise ValueError("busta interrotta")
        if not segno & 32:                       # non contiene altri pezzi
            if n is None:
                raise ValueError("lunghezza mancante")
            return d[inizio:dentro + n], d[dentro:dentro + n], dentro + n, False
        p, parti, cambiato = dentro, [], n is None or segno == 0x24
        while d[p:p + 2] != b"\0\0" if n is None else p < dentro + n:
            intero, contenuto, p, diverso = leggi(p, livello + 1)
            parti.append(contenuto if segno == 0x24 else intero)
            cambiato |= diverso
        fine = p + 2 if n is None else p
        if not cambiato:
            return d[inizio:fine], d[dentro:fine], fine, False
        corpo = b"".join(parti)
        nome = b"\x04" if segno == 0x24 else d[inizio:inizio + 1] if segno & 31 != 31 else d[inizio:dentro - 1]
        return nome + lungo(len(corpo)) + corpo, corpo, fine, True

    try:
        return leggi(0, 0)[0]
    except (IndexError, ValueError):             # non e' una busta, o e' rovinata: lo dira' chi la legge
        return d


def _tipo(dati):
    from asn1crypto import cms
    try:
        return cms.ContentInfo.load(dati)["content_type"].native if dati[:1] == b"\x30" else ""
    except Exception:                            # non e' una busta
        return ""


def _contenuto(der):
    """I byte che stanno dentro; None se la firma e' staccata dal documento."""
    from asn1crypto import cms
    dentro = cms.ContentInfo.load(der)["content"]["encap_content_info"]["content"]
    return bytes(dentro) if dentro.native is not None else None


def sbuccia(dati, chi="Il file"):
    """(documento, buste dalla piu' interna alla piu' esterna)."""
    try:
        import asn1crypto  # noqa: F401
    except ImportError:
        raise ValueError("Manca la libreria che apre i file .p7m: chiudi Plico e riaprilo con internet acceso, si installa da sola.") from None
    buste = []
    while len(buste) < MAX_BUSTE:
        der = _binaria(dati)
        if der[:1] == b"\x30":
            der = _compatta(der)
        tipo = _tipo(der)
        if tipo in ("enveloped_data", "encrypted_data", "authenticated_enveloped_data"):
            raise ValueError(f"{chi} è cifrato, non solo firmato: può aprirlo soltanto chi ha la chiave.")
        if tipo != "signed_data":
            break
        try:
            dentro = _contenuto(der)
        except Exception:
            raise ValueError(f"{chi} è rovinato: la busta della firma non si apre.") from None
        if dentro is None:
            raise ValueError(f"{chi} contiene solo la firma, senza il documento: chiedi anche il file che è stato firmato.")
        buste.insert(0, der)
        dati = dentro
    if not buste:
        raise ValueError(f"{chi} non è un file firmato .p7m valido oppure è rovinato.")
    return dati, buste


def nome_dentro(nome, dati):
    """contratto.pdf.p7m -> contratto.pdf; se e' un PDF ma il nome non lo dice, si aggiunge."""
    nome = re.sub(r"(\.p7m)+$", "", nome.strip(), flags=re.I) or "documento"
    return nome + ".pdf" if b"%PDF-" in dati[:1024] and not nome.lower().endswith(".pdf") else nome


def carica(nome, dati):
    """(codice della busta, nome del documento, documento)"""
    for k in [k for k, v in aperte.items() if time.time() - v["quando"] > DURATA]:
        del aperte[k]
    documento, buste = sbuccia(dati, f"«{nome}»")
    id_ = uuid.uuid4().hex
    aperte[id_] = {"buste": buste, "quando": time.time()}
    return id_, nome_dentro(nome, documento), documento


def buste(id_):
    """Le buste gia' aperte, per controllarne le firme."""
    import salva_pdf
    if id_ not in aperte:
        raise salva_pdf.Scaduto()
    aperte[id_]["quando"] = time.time()
    return aperte[id_]["buste"]
