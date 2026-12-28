"""Le firme digitali di un PDF, o della busta .p7m che lo contiene (busta.py): chi ha firmato, quando, e se il documento e' cambiato dopo.

Si controlla la matematica della firma (impronta dei byte firmati, firma dell'impronta, marca temporale) e si confrontano le pagine
di adesso con quelle firmate. L'identita' di chi firma e' un'altra cosa: servono elenchi da internet, e la controlla identita.py se
l'utente lo chiede. Qui si prepara quello che le serve («prova»).
"""
import hashlib
import re
import time
from datetime import datetime, timedelta, timezone

MAX_CAMPI = 20000
TEMPO_CONFRONTO = 12     # secondi: poi si dice quali pagine non si sono confrontate


# ------------------------------------------------------------ dove sono
def campi(doc):
    """[(xref del campo firma con un valore, xref della sua pagina o 0)], nell'ordine del documento."""
    def numeri(xref, chiave):
        tipo, valore = doc.xref_get_key(xref, chiave)
        return [int(n) for n in re.findall(r"(\d+) \d+ R", valore)] if tipo in ("array", "xref") else []

    da_vedere = [(x, "") for x in reversed(numeri(doc.pdf_catalog(), "AcroForm/Fields"))]
    visti, trovati = set(), []
    while da_vedere and len(visti) < MAX_CAMPI:
        x, tipo = da_vedere.pop()
        if x in visti:
            continue
        visti.add(x)
        mio = doc.xref_get_key(x, "FT")
        tipo = mio[1] if mio[0] == "name" else tipo
        figli = numeri(x, "Kids")
        if tipo == "/Sig" and doc.xref_get_key(x, "V/ByteRange")[0] == "array":
            pagina = (numeri(x, "P") or [p for f in figli for p in numeri(f, "P")] or [0])[0]
            trovati.append((x, pagina))
        else:
            da_vedere += [(f, tipo) for f in reversed(figli)]
    return trovati


def presenti(doc):
    try:
        return bool(campi(doc))
    except Exception:                            # modulo rovinato
        return False


# ------------------------------------------------------------ la matematica
class _Diversa(Exception):
    """Il controllo si e' potuto fare, e non torna."""


def _impronta(nome, dati):
    return hashlib.new(nome, dati).digest()


def _firma_giusta(cert, firmante, dati):
    """La firma sull'insieme «dati» e' stata fatta con la chiave di questo certificato? Se no, _Diversa."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, ed448, padding, rsa
    from cryptography.hazmat.primitives.serialization import load_der_public_key
    chiave = load_der_public_key(cert.public_key.dump())
    metodo, firma = firmante["signature_algorithm"], firmante["signature"].native
    quale = metodo.signature_algo
    try:
        nome = metodo.hash_algo
    except ValueError:
        nome = firmante["digest_algorithm"]["algorithm"].native
    try:
        if isinstance(chiave, (ed25519.Ed25519PublicKey, ed448.Ed448PublicKey)):
            chiave.verify(firma, dati)
            return
        h = getattr(hashes, nome.upper())()
        if isinstance(chiave, rsa.RSAPublicKey) and quale == "rsassa_pss":
            p = metodo["parameters"]
            mgf = getattr(hashes, p["mask_gen_algorithm"]["parameters"]["algorithm"].native.upper())()
            chiave.verify(firma, dati, padding.PSS(padding.MGF1(mgf), p["salt_length"].native), h)
        elif isinstance(chiave, rsa.RSAPublicKey):
            chiave.verify(firma, dati, padding.PKCS1v15(), h)
        elif isinstance(chiave, ec.EllipticCurvePublicKey):
            chiave.verify(firma, dati, ec.ECDSA(h))
        else:
            chiave.verify(firma, dati, h)
    except InvalidSignature:
        raise _Diversa from None


def _attributi(insieme):
    return {a["type"].native: a["values"] for a in insieme} if insieme else {}


def _busta(der, contenuto=None, quale=0):
    """Apre la busta della firma (CMS) e controlla la firma numero «quale». contenuto: i byte firmati, se non sono gia' dentro la busta.
    Restituisce (certificato, firmante, contenuto della busta); _Diversa se qualcosa non torna."""
    from asn1crypto import cms, tsp  # noqa: F401  (tsp insegna a cms che cos'e' una marca temporale)
    busta = cms.ContentInfo.load(der)["content"]
    firmante = busta["signer_infos"][quale]
    dentro = busta["encap_content_info"]["content"]
    dentro = bytes(dentro) if dentro.native is not None else None
    chi = firmante["sid"]
    cert = None
    for c in busta["certificates"] or []:
        if c.name != "certificate":
            continue
        c = c.chosen
        if (chi.name == "issuer_and_serial_number" and c.serial_number == chi.chosen["serial_number"].native and c.issuer == chi.chosen["issuer"]) \
                or (chi.name == "subject_key_identifier" and c.key_identifier == chi.chosen.native):
            cert = c
            break
    if cert is None:
        raise ValueError("Dentro la firma manca il certificato di chi ha firmato.")
    dati = contenuto if contenuto is not None else dentro
    if dati is None:
        raise ValueError("La firma non contiene i dati firmati.")
    attributi = _attributi(firmante["signed_attrs"])
    if attributi:
        scritta = attributi["message_digest"][0].native
        if _impronta(firmante["digest_algorithm"]["algorithm"].native, dati) != scritta:
            raise _Diversa
        # si firma l'insieme degli attributi come SET; di solito basta cambiare il primo byte, altrimenti si riscrive in forma canonica
        grezzi = firmante["signed_attrs"].dump()
        try:
            _firma_giusta(cert, firmante, b"\x31" + grezzi[1:])
        except _Diversa:
            _firma_giusta(cert, firmante, cms.CMSAttributes(list(firmante["signed_attrs"])).dump(force=True))
    else:
        _firma_giusta(cert, firmante, dati)
    return cert, firmante, dentro


def _tutti(der):
    """I certificati dentro la busta: quello di chi firma e, di solito, quelli di chi li ha rilasciati."""
    from asn1crypto import cms
    return [c.chosen.dump() for c in cms.ContentInfo.load(der)["content"]["certificates"] or [] if c.name == "certificate"][:20]


def _rotta(der, quale=0):
    """Una firma che non torna: si dice almeno il nome scritto nel certificato piu' probabile, se si legge."""
    from asn1crypto import cms
    try:
        busta = cms.ContentInfo.load(der)["content"]
        numero = busta["signer_infos"][quale]["sid"].chosen["serial_number"].native
        return _descrivi_certificato(next(c.chosen for c in busta["certificates"] if c.chosen.serial_number == numero), None) | {"stato": "rotta"}
    except Exception:
        return {"stato": "rotta"}


# ------------------------------------------------------------ cose da leggere
def _nome(n):
    v = n.native
    uno = lambda k: (v.get(k)[0] if isinstance(v.get(k), list) else v.get(k)) or ""
    return str(uno("common_name") or " ".join(filter(None, (uno("given_name"), uno("surname")))) or uno("organization_name") or n.human_friendly)[:200], \
        str(uno("organization_name"))[:200], str(uno("serial_number"))[:60]


def _ora(d):
    return d.astimezone().strftime("%d/%m/%Y alle %H:%M")


def _data_pdf(testo):
    m = re.match(r"D:(\d{4})(\d\d)(\d\d)(\d\d)?(\d\d)?(\d\d)?(?:([+\-Z])(?:(\d\d)'?(\d\d)?)?)?", testo or "")
    if not m:
        return None
    try:
        fuso = timedelta(hours=int(m[8] or 0), minutes=int(m[9] or 0)) * (-1 if m[7] == "-" else 1)
        return datetime(*(int(x or 0) for x in m.groups()[:6]), tzinfo=timezone(fuso) if m[7] else None).astimezone()
    except (ValueError, OverflowError, OSError):
        return None


def _qualificato(cert):
    """Il certificato si dichiara «qualificato» secondo le regole europee (etichetta 0.4.0.1862.1.1)."""
    return any(e["extn_id"].native in ("qc_statements", "1.3.6.1.5.5.7.1.3") and b"\x06\x06\x04\x00\x8e\x46\x01\x01" in e["extn_value"].contents
               for e in cert["tbs_certificate"]["extensions"] or [])


def _descrivi_certificato(cert, quando):
    nome, ente, codice = _nome(cert.subject)
    emesso, emesso_ente, _ = _nome(cert.issuer)
    dal, al = cert.not_valid_before, cert.not_valid_after
    chiave = cert.public_key
    return {"nome": nome, "ente": "" if ente == nome else ente, "codice": codice.split("-", 1)[-1] if codice.startswith(("TIN", "PNO")) else "",
            "emesso": emesso + (f" ({emesso_ente})" if emesso_ente and emesso_ente != emesso else ""), "da_solo": cert.issuer == cert.subject,
            "dal": dal.astimezone().strftime("%d/%m/%Y"), "al": al.astimezone().strftime("%d/%m/%Y"),
            "fuori": bool(quando and not dal <= quando <= al), "qualificato": _qualificato(cert), "chiave": f"{chiave.algorithm.upper()} {chiave.bit_size}"}


# ------------------------------------------------------------ che cosa e' cambiato dopo
def _aspetto(p):
    """Che cosa si vede nella pagina, tranne i riquadri delle firme (una firma in piu' non e' una modifica)."""
    foglio = p.get_pixmap(annots=False, alpha=False)
    segni = []
    for a in p.annots() or []:
        if a.type[1] != "Popup":
            segni.append((a.type[1], tuple(round(v) for v in a.rect), str(a.info.get("content"))))
    for w in p.widgets() or []:
        if w.field_type_string != "Signature":
            segni.append((w.field_type_string, tuple(round(v) for v in w.rect), str(w.field_value)))
    return hashlib.sha256(foglio.samples_mv).digest(), foglio.width, foglio.height, sorted(segni)


def _confronta(firmato, ora, blocco, fine):
    """(numeri delle pagine diverse, pagine confrontate tutte?)"""
    diverse = []
    for n in range(max(len(firmato), len(ora))):
        if time.time() > fine:
            return diverse, False
        with blocco:                             # una pagina per volta: intanto il lettore continua a rispondere
            if n >= len(firmato) or n >= len(ora) or _aspetto(firmato[n]) != _aspetto(ora[n]):
                diverse.append(n + 1)
    return diverse, True


# ------------------------------------------------------------ tutto insieme
def _una(dati, voce):
    """Controlla una firma. voce: quello che c'e' scritto nel PDF. Aggiunge «stato»: integra (per ora), rotta o ignota."""
    a, b, c, d = voce.pop("tratti")
    buco = dati[b:c]
    if a != 0 or min(b, d) <= 0 or c <= b or c + d > len(dati) or not re.fullmatch(rb"<[0-9A-Fa-f\s]*>", buco):
        return voce | {"stato": "rotta"}         # il buco puo' contenere solo la firma: altrimenti qualcosa resta fuori dal controllo
    cifre = re.sub(rb"\s", b"", buco[1:-1])
    der, firmati = bytes.fromhex((cifre + b"0" * (len(cifre) % 2)).decode()), dati[:b] + dati[c:c + d]
    tipo = voce.pop("sotto")
    quando = voce.pop("data")
    try:
        if tipo == "/ETSI.RFC3161":              # una marca temporale su tutto il documento, senza una persona che firma
            cert, firmante, dentro = _busta(der)
            quando = _marca(dentro, firmati)
            voce |= {"tipo": "marca", "marca": _nome(cert.subject)[0]}
        elif tipo == "/adbe.pkcs7.sha1":
            cert, firmante, dentro = _busta(der)
            if dentro != hashlib.sha1(firmati).digest():
                raise _Diversa
        elif tipo in ("/adbe.pkcs7.detached", "/ETSI.CAdES.detached"):
            cert, firmante, _ = _busta(der, firmati)
        else:
            return voce | {"stato": "ignota", "quando": _ora(quando) if quando else ""}
    except _Diversa:
        return voce | _rotta(der) | {"quando": _ora(quando) if quando else ""}
    except Exception:                            # busta scritta in un modo che non conosciamo
        return voce | {"stato": "ignota", "quando": _ora(quando) if quando else ""}

    return _descrivi(voce, der, cert, firmante, quando)


def _descrivi(voce, der, cert, firmante, quando):
    """Una firma che torna: chi, quando, con quale marca temporale."""
    if not quando and "signing_time" in _attributi(firmante["signed_attrs"]):
        quando = _attributi(firmante["signed_attrs"])["signing_time"][0].native
    prova = {"tipo": voce["tipo"], "cert": cert.dump(), "altri": _tutti(der), "qualificato": _qualificato(cert)}
    for busta in _attributi(firmante["unsigned_attrs"]).get("signature_time_stamp_token", []):
        try:                                     # l'ora certificata da un terzo vale piu' di quella del PC di chi firma
            marcatore, _, dentro = _busta(busta.dump())
            quando = _marca(dentro, firmante["signature"].native)
            voce["marca"] = _nome(marcatore.subject)[0]
            prova |= {"marcatore": marcatore.dump(), "altri_marca": _tutti(busta.dump())}
        except Exception:
            voce["marca_rotta"] = True
    voce |= _descrivi_certificato(cert, quando)
    voce["prova"] = prova | {"quando": quando}
    voce |= {"stato": "integra", "quando": _ora(quando) if quando else "", "metodo": firmante["digest_algorithm"]["algorithm"].native.upper().replace("SHA", "SHA-")}
    return voce


def controlla_buste(buste):
    """Le firme di un .p7m, dalla busta piu' interna; una busta puo' averne piu' d'una. Come controlla(), con «prova»."""
    from asn1crypto import cms
    risposta = []
    for n, der in enumerate(buste, 1):
        for quale in range(len(cms.ContentInfo.load(der)["content"]["signer_infos"])):
            voce = {"tipo": "firma", "nome": ""} | ({"busta": f"{n} di {len(buste)}"} if len(buste) > 1 else {})
            try:
                cert, firmante, _ = _busta(der, quale=quale)
                voce = _descrivi(voce, der, cert, firmante, None)
            except ImportError:
                voce["stato"] = "senza"
            except _Diversa:
                voce |= _rotta(der, quale)
            except Exception:                    # firma scritta in un modo che non conosciamo
                voce["stato"] = "ignota"
            risposta.append(voce)
    return risposta


def _marca(dentro, dati):
    """L'ora scritta nella marca temporale, se e' proprio la marca di questi dati."""
    from asn1crypto import tsp
    info = tsp.TSTInfo.load(dentro)
    impronta = info["message_imprint"]
    if _impronta(impronta["hash_algorithm"]["algorithm"].native, dati) != impronta["hashed_message"].native:
        raise _Diversa
    return info["gen_time"].native


def controlla(doc, dati, riapri, blocco):
    """Tutte le firme del PDF, in ordine di tempo; «prova» serve a identita.py e non va alla pagina. dati: i byte del file; riapri(byte) apre una versione precedente; blocco: quello di PyMuPDF."""
    try:
        import asn1crypto  # noqa: F401
        import cryptography  # noqa: F401
        pronto = True
    except ImportError:
        pronto = False
    with blocco:
        pagine = {doc.page_xref(n): n + 1 for n in range(len(doc))}
        voci = []
        for x, pagina in campi(doc):
            leggi = lambda k: (lambda v: v[1] if v[0] in ("string", "name") else "")(doc.xref_get_key(x, "V/" + k))
            tratti = [int(n) for n in re.findall(r"-?\d+", doc.xref_get_key(x, "V/ByteRange")[1])]
            voci.append({"tipo": "firma", "nome": leggi("Name")[:200], "motivo": leggi("Reason")[:500], "luogo": leggi("Location")[:200], "pagina": pagine.get(pagina),
                         "sotto": leggi("SubFilter"), "data": _data_pdf(leggi("M")), "tratti": tratti if len(tratti) == 4 else [0, 0, 0, 0]})
    voci.sort(key=lambda v: v["tratti"][2] + v["tratti"][3])
    fine, risposta = time.time() + TEMPO_CONFRONTO, []
    for v in voci:
        ultimo = v["tratti"][2] + v["tratti"][3]
        if not pronto:
            data = v.pop("data")
            risposta.append({k: x for k, x in v.items() if k not in ("tratti", "sotto")} | {"stato": "senza", "quando": _ora(data) if data else ""})
            continue
        r = _una(dati, v)
        for k in ("sotto", "data"):
            r.pop(k, None)
        if r["stato"] == "integra" and dati[ultimo:].strip(b"\0\r\n\t "):
            r["stato"] = "aggiunte"              # dopo la firma il file e' cresciuto: si guarda se le pagine sono le stesse
            try:
                with blocco:
                    prima = riapri(dati[:ultimo])
                try:
                    diverse, tutte = _confronta(prima, doc, blocco, fine)
                finally:
                    with blocco:
                        prima.close()
                r["tutte"] = tutte
                if diverse:
                    r |= {"stato": "cambiato", "diverse": diverse[:200]}
            except Exception:
                r["tutte"] = False
        risposta.append(r)
    return risposta
