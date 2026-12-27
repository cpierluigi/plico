"""L'identita' di chi ha firmato un PDF: parte solo quando lo chiede l'utente, perche' usa internet.

1. L'elenco europeo dice dove sono gli elenchi dei singoli Paesi e chi li firma; l'elenco del Paese dice quali gestori sono autorizzati a
   rilasciare firme qualificate, e da quando. Si scarica dal sito della Commissione e ogni elenco nazionale vale solo se la sua firma torna.
2. Il certificato di chi ha firmato deve essere stato rilasciato davvero da uno di quei gestori, autorizzato il giorno della firma.
3. Al gestore si chiede se il certificato e' stato revocato (OCSP, o l'elenco dei revocati CRL). Solo dopo il punto 2: l'indirizzo e' scritto
   nel certificato, e finche' non si sa chi l'ha fatto potrebbe portare ovunque.

Escono solo il numero del certificato e l'indirizzo del PC, mai il PDF. Non e' una verifica con valore legale.
"""
import base64
import copy
import os
import ssl
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import cartella_dati

ELENCO_EUROPEO = "https://ec.europa.eu/tools/lotl/eu-lotl.xml"
DURATA = 24 * 3600       # secondi: poi l'elenco si riscarica
ATTESA = 20              # secondi per ogni richiesta
MAX_ELENCO, MAX_REVOCHE = 40_000_000, 60_000_000
T = "{http://uri.etsi.org/02231/v2#}"
D = "{http://www.w3.org/2000/09/xmldsig#}"
SERVIZI = "http://uri.etsi.org/TrstSvc/"
ALTRI_CODICI = {"GR": "EL", "GB": "UK"}
_in_corso = threading.Lock()


class NienteInternet(Exception):
    pass


class ElencoFalso(Exception):
    """La firma dell'elenco non torna: non ci si puo' fidare di quello che dice."""


def _scarica(url, dati=None, tipo=None, massimo=MAX_ELENCO, firmato=False):
    """firmato: il contenuto porta la sua firma, che si controlla dopo. Allora un certificato del sito che Windows non conosce non ferma
    niente (succede con i siti di diversi Paesi): chi si mettesse in mezzo non potrebbe comunque cambiare l'elenco."""
    if not url.lower().startswith(("http://", "https://")):
        raise NienteInternet(url)
    testate = {"User-Agent": "anonimizzatore-locale"} | ({"Content-Type": tipo} if tipo else {})
    try:
        domanda = urllib.request.Request(url, data=dati, headers=testate)
        try:
            risposta = urllib.request.urlopen(domanda, timeout=ATTESA)
        except urllib.error.URLError as e:
            if not firmato or not isinstance(e.reason, ssl.SSLCertVerificationError):
                raise
            risposta = urllib.request.urlopen(domanda, timeout=ATTESA, context=ssl._create_unverified_context())
        with risposta as r:
            fine, pezzi, lungo = time.time() + 3 * ATTESA, [], 0
            while pezzo := r.read(1 << 18):
                pezzi.append(pezzo)
                lungo += len(pezzo)
                if lungo > massimo or time.time() > fine:
                    raise NienteInternet("troppo grande o troppo lento")
            return b"".join(pezzi)
    except (OSError, ValueError, urllib.error.URLError) as e:
        raise NienteInternet(str(e)) from None


# ------------------------------------------------------------ elenchi firmati (XML)
def _forma(elemento, metodo, prefissi=None):
    """La scrittura «canonica» su cui si calcola la firma."""
    from lxml import etree
    commenti = metodo.endswith("WithComments")
    if "xml-exc-c14n" in metodo:
        return etree.tostring(elemento, method="c14n", exclusive=True, with_comments=commenti, inclusive_ns_prefixes=prefissi or None)
    if metodo.split("#")[0] in ("http://www.w3.org/TR/2001/REC-xml-c14n-20010315", "http://www.w3.org/2006/12/xml-c14n11"):
        return etree.tostring(elemento, method="c14n", with_comments=commenti)
    raise ElencoFalso("metodo sconosciuto")


def _hash(nome):
    from cryptography.hazmat.primitives import hashes
    for n in ("sha512", "sha384", "sha256"):              # SHA-1 non si accetta
        if n in nome.lower():
            return getattr(hashes, n.upper())()
    raise ElencoFalso("impronta non accettata")


def _firma_xml(radice, autorizzati):
    """La radice e' firmata da uno dei certificati autorizzati? Se no, ElencoFalso."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
    firme = radice.findall(D + "Signature")
    if len(firme) != 1:
        raise ElencoFalso("manca la firma")
    firma = firme[0]
    info = firma.find(D + "SignedInfo")
    tutto = False
    for r in info.findall(D + "Reference"):
        uri, forma, prefissi, senza_firma = r.get("URI"), "http://www.w3.org/TR/2001/REC-xml-c14n-20010315", None, False
        for t in r.iter(D + "Transform"):
            if t.get("Algorithm") == D[1:-1] + "enveloped-signature":
                senza_firma = True
            else:
                forma = t.get("Algorithm")
                prefissi = next((e.get("PrefixList", "").split() for e in t if e.tag.endswith("InclusiveNamespaces")), None)
        if uri == "":
            if not senza_firma:
                raise ElencoFalso("firma insolita")
            pezzo = copy.deepcopy(radice)
            via = pezzo.find(D + "Signature")
            if via.tail:                                     # il testo dopo la firma resta: fa parte del documento
                prima = via.getprevious()
                if prima is not None:
                    prima.tail = (prima.tail or "") + via.tail
                else:
                    pezzo.text = (pezzo.text or "") + via.tail
            pezzo.remove(via)
            tutto = True
        else:
            trovati = [e for e in radice.iter() if isinstance(e.tag, str) and "#" + (e.get("Id") or e.get("ID") or "") == uri]
            if len(trovati) != 1:
                raise ElencoFalso("pezzo firmato mancante")
            pezzo = trovati[0]
            tutto = tutto or pezzo is radice and senza_firma
        h = hashes.Hash(_hash(r.find(D + "DigestMethod").get("Algorithm")))
        h.update(_forma(pezzo, forma, prefissi))
        if h.finalize() != base64.b64decode(r.findtext(D + "DigestValue")):
            raise ElencoFalso("contenuto cambiato")
    if not tutto:
        raise ElencoFalso("la firma non copre l'elenco")
    canone = info.find(D + "CanonicalizationMethod")
    dati = _forma(info, canone.get("Algorithm"), next((e.get("PrefixList", "").split() for e in canone), None))
    metodo, valore = info.find(D + "SignatureMethod").get("Algorithm"), base64.b64decode(firma.findtext(D + "SignatureValue"))
    h = _hash(metodo)
    for c in autorizzati:
        k = c.public_key()
        try:
            if isinstance(k, rsa.RSAPublicKey) and "MGF1" in metodo:
                k.verify(valore, dati, padding.PSS(padding.MGF1(h), h.digest_size), h)
            elif isinstance(k, rsa.RSAPublicKey) and "rsa" in metodo:
                k.verify(valore, dati, padding.PKCS1v15(), h)
            elif isinstance(k, ec.EllipticCurvePublicKey) and "ecdsa" in metodo:
                m = len(valore) // 2
                k.verify(encode_dss_signature(int.from_bytes(valore[:m], "big"), int.from_bytes(valore[m:], "big")), dati, ec.ECDSA(h))
            else:
                continue
            return
        except InvalidSignature:
            continue
    raise ElencoFalso("firmato da qualcun altro")


def _certificati(elemento):
    from cryptography import x509
    fuori = []
    for c in elemento.iter(T + "X509Certificate"):
        try:
            fuori.append(x509.load_der_x509_certificate(base64.b64decode(c.text)))
        except Exception:                                    # scritto male nell'elenco: gli altri servono lo stesso
            pass
    return fuori


def _data(testo):
    return datetime.fromisoformat(testo.strip().replace("Z", "+00:00")).replace(tzinfo=timezone.utc) if testo else None


def _apri(dati, autorizzati=None):
    """La radice dell'elenco, controllata. Senza autorizzati (elenco europeo) valgono i firmatari che l'elenco dichiara per se': da solo non
    basta, e infatti si prende sempre in https dal sito della Commissione."""
    from lxml import etree
    try:
        radice = etree.fromstring(dati, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False))
        if autorizzati is None:
            autorizzati = [c for p in radice.iter(T + "OtherTSLPointer") if p.findtext(f".//{T}SchemeTerritory") == "EU" for c in _certificati(p)]
        _firma_xml(radice, autorizzati)
    except ElencoFalso:
        raise
    except Exception as e:                                   # pagina d'errore al posto dell'elenco, XML rotto
        raise ElencoFalso(repr(e)[:200]) from None
    return radice


def _in_vigore(radice):
    scade = _data(radice.findtext(f".//{T}NextUpdate/{T}dateTime"))
    return bool(scade and scade > datetime.now(timezone.utc))


def _elenco(nome, url, autorizzati=None):
    """L'elenco dalla copia di oggi, oppure da internet. Senza internet va bene anche una copia vecchia, finche' e' in vigore."""
    cartella = cartella_dati.cartella() / "elenchi_firme"
    file = cartella / f"{nome}.xml"
    vecchio = None
    if file.exists():
        try:
            vecchio = _apri(file.read_bytes(), autorizzati)
            if 0 <= time.time() - file.stat().st_mtime < DURATA:
                return vecchio
        except (ElencoFalso, OSError):
            vecchio = None
    try:
        dati = _scarica(url, firmato=autorizzati is not None)
        nuovo = _apri(dati, autorizzati)
        if not _in_vigore(nuovo):                            # potrebbe essere un elenco vecchio rimesso in giro apposta
            raise ElencoFalso("elenco scaduto")
    except (NienteInternet, ElencoFalso):
        if vecchio is not None and _in_vigore(vecchio):
            return vecchio
        raise
    try:
        cartella.mkdir(parents=True, exist_ok=True)
        provvisorio = file.with_suffix(".tmp")
        provvisorio.write_bytes(dati)
        os.replace(provvisorio, file)
    except OSError:                                          # disco pieno o sola lettura: la prossima volta si riscarica
        pass
    return nuovo


def _paese(codice):
    """L'elenco di un Paese, o None se non e' fra quelli europei."""
    codice = ALTRI_CODICI.get(codice, codice)
    europeo = _elenco("EU", ELENCO_EUROPEO)
    for p in europeo.iter(T + "OtherTSLPointer"):
        url = (p.findtext(T + "TSLLocation") or "").strip()
        if p.findtext(f".//{T}SchemeTerritory") == codice and not url.lower().endswith(".pdf") and codice.isalpha():
            return _elenco(codice, url, _certificati(p))
    return None


def _servizi(radice, tipo):
    """[(nome del gestore, certificati, [(da quando, stato)])] dei servizi di quel tipo."""
    fuori = []
    for g in radice.iter(T + "TrustServiceProvider"):
        nomi = {n.get("{http://www.w3.org/XML/1998/namespace}lang"): n.text for n in g.iterfind(f"{T}TSPInformation/{T}TSPName/{T}Name")}
        nome = (nomi.get("it") or nomi.get("en") or next(iter(nomi.values()), "") or "").strip()
        for s in g.iter(T + "TSPService"):
            i = s.find(T + "ServiceInformation")
            if i.findtext(T + "ServiceTypeIdentifier", "").strip() != SERVIZI + "Svctype/" + tipo:
                continue
            storia = [(_data(x.findtext(T + "StatusStartingTime")), x.findtext(T + "ServiceStatus", "").strip().rsplit("/", 1)[-1].lower())
                      for x in [i] + s.findall(f"{T}ServiceHistory/{T}ServiceHistoryInstance")
                      if x is i or x.findtext(T + "ServiceTypeIdentifier", "").strip() == SERVIZI + "Svctype/" + tipo]
            fuori.append((nome, _certificati(i), sorted(((d, v) for d, v in storia if d), reverse=True)))
    return fuori


def _autorizzato(storia, quando):
    """Il giorno della firma il gestore era autorizzato? Prima del luglio 2016 gli stati avevano altri nomi."""
    stato = next((v for d, v in storia if d <= quando), "")
    return stato in ("granted", "undersupervision", "accredited", "supervisionincessation")


# ------------------------------------------------------------ catena dei certificati
def _rilasciato(cert, da):
    try:
        cert.verify_directly_issued_by(da)
        return True
    except Exception:
        return False


def _puo_rilasciare(cert):
    from cryptography import x509
    try:
        return cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    except Exception:
        return False


def _gestore(cert, altri, servizi, quando):
    """(nome del gestore, certificato che ha rilasciato questo, autorizzato quel giorno?) risalendo al massimo cinque passaggi, o None."""
    attuale, primo = cert, None
    for _ in range(5):
        trovati = []
        for nome, certificati, storia in servizi:
            for c in certificati:
                if c == attuale and attuale is not cert or _rilasciato(attuale, c):
                    trovati.append((nome, primo or c, _autorizzato(storia, quando)))
        if trovati:
            return max(trovati, key=lambda t: t[2])
        sopra = next((c for c in altri if c != attuale and _puo_rilasciare(c) and _rilasciato(attuale, c)), None)
        if sopra is None:
            return None
        primo, attuale = primo or sopra, sopra
    return None


def _codice_paese(cert):
    from cryptography.x509.oid import NameOID
    v = cert.issuer.get_attributes_for_oid(NameOID.COUNTRY_NAME)
    return str(v[0].value).upper()[:2] if v else ""


# ------------------------------------------------------------ revoca
def _ocsp(cert, capo, url):
    """None se non e' revocato, altrimenti la data; NienteInternet se la risposta manca o non e' credibile."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization import Encoding
    from cryptography.x509 import ocsp
    domanda = ocsp.OCSPRequestBuilder().add_certificate(cert, capo, hashes.SHA1()).build()      # qui SHA-1 e' solo l'etichetta prevista dal protocollo
    r = ocsp.load_der_ocsp_response(_scarica(url, domanda.public_bytes(Encoding.DER), "application/ocsp-request", 1_000_000))
    ora = datetime.now(timezone.utc)
    if r.response_status != ocsp.OCSPResponseStatus.SUCCESSFUL or r.serial_number != cert.serial_number \
            or r.issuer_key_hash != domanda.issuer_key_hash or r.issuer_name_hash != domanda.issuer_name_hash:
        raise NienteInternet("risposta non valida")
    if r.this_update_utc > ora + timedelta(minutes=10) or (r.next_update_utc or r.this_update_utc + timedelta(days=2)) < ora - timedelta(minutes=10):
        raise NienteInternet("risposta vecchia")
    for c in [capo, *r.certificates]:
        if c != capo:                                        # un delegato: lo deve aver nominato lo stesso gestore, proprio per questo
            try:
                scopi = c.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
            except x509.ExtensionNotFound:
                continue
            if x509.oid.ExtendedKeyUsageOID.OCSP_SIGNING not in scopi or not _rilasciato(c, capo) or not c.not_valid_before_utc <= ora <= c.not_valid_after_utc:
                continue
        if _firmata_da(c, r.signature, r.tbs_response_bytes, r.signature_hash_algorithm):
            break
    else:
        raise NienteInternet("risposta firmata da altri")
    if r.certificate_status == ocsp.OCSPCertStatus.GOOD:
        return None
    if r.certificate_status == ocsp.OCSPCertStatus.REVOKED:
        return r.revocation_time_utc
    raise NienteInternet("il gestore non lo sa")


def _firmata_da(cert, firma, dati, h):
    from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
    k = cert.public_key()
    try:
        if isinstance(k, ec.EllipticCurvePublicKey):
            k.verify(firma, dati, ec.ECDSA(h))
        elif isinstance(k, rsa.RSAPublicKey):
            try:
                k.verify(firma, dati, padding.PKCS1v15(), h)
            except Exception:
                k.verify(firma, dati, padding.PSS(padding.MGF1(h), padding.PSS.AUTO), h)
        else:
            k.verify(firma, dati)
        return True
    except Exception:
        return False


def _crl(cert, capo, url):
    from cryptography import x509
    dati = _scarica(url, massimo=MAX_REVOCHE)
    lista = x509.load_pem_x509_crl(dati) if dati[:10].startswith(b"-----BEGIN") else x509.load_der_x509_crl(dati)
    ora = datetime.now(timezone.utc)
    if lista.issuer != capo.subject or not lista.is_signature_valid(capo.public_key()) or (lista.next_update_utc or ora) < ora - timedelta(minutes=10):
        raise NienteInternet("elenco dei revocati non valido")
    v = lista.get_revoked_certificate_by_serial_number(cert.serial_number)
    return v.revocation_date_utc if v else None


def _revoca(cert, capo):
    """None se il gestore dice che non e' revocato, altrimenti la data; NienteInternet se non si riesce a sapere."""
    from cryptography import x509
    strade = []
    try:
        for a in cert.extensions.get_extension_for_class(x509.AuthorityInformationAccess).value:
            if a.access_method == x509.oid.AuthorityInformationAccessOID.OCSP:
                strade.append((_ocsp, a.access_location.value))
    except Exception:
        pass
    try:
        for p in cert.extensions.get_extension_for_class(x509.CRLDistributionPoints).value:
            strade += [(_crl, n.value) for n in p.full_name or [] if str(n.value).lower().startswith("http")]
    except Exception:
        pass
    for come, url in strade[:4]:
        try:
            return come(cert, capo, url)
        except Exception:                                    # si prova la strada dopo
            continue
    raise NienteInternet("nessuna risposta sulla revoca")


# ------------------------------------------------------------ tutto insieme
def _giorno(d):
    return d.astimezone().strftime("%d/%m/%Y")


def una(prova):
    """prova: quello che firme.py ha trovato nella firma: cert e altri (DER), quando, qualificato, marcatore e altri_marca (DER) se c'e' la marca.
    Restituisce {"esito": confermata | revocata | dubbia | sconosciuta | senza_internet, "perche": [frasi], "gestore": …}."""
    from cryptography import x509
    apri = x509.load_der_x509_certificate
    cert, altri = apri(prova["cert"]), [apri(c) for c in prova["altri"]]
    ora = datetime.now(timezone.utc)
    certa, perche = False, []
    if prova.get("marcatore"):                               # l'ora vale davvero solo se anche chi l'ha messa e' un gestore riconosciuto
        m, vicini = apri(prova["marcatore"]), [apri(c) for c in prova["altri_marca"]]
        try:
            elenco = _paese(_codice_paese(m))
            g = elenco is not None and _gestore_marca(m, vicini, _servizi(elenco, "TSA/QTST"), prova["quando"])
            certa = bool(g and g[2])
        except (NienteInternet, ElencoFalso):
            pass
    if prova["tipo"] == "marca":
        return _solo_marca(cert, altri, prova["quando"] or ora)
    quando = prova["quando"] or ora
    quando = quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc)
    codice = _codice_paese(cert)
    try:
        elenco = _paese(codice)
    except NienteInternet:
        return {"esito": "senza_internet", "gestore": "", "perche": ["Non riesco a scaricare gli elenchi ufficiali: controlla la connessione e riprova."]}
    except ElencoFalso:
        return {"esito": "senza_internet", "gestore": "", "perche": ["L'elenco ufficiale scaricato non è firmato come dovrebbe: per prudenza non lo uso. Riprova più tardi."]}
    if elenco is None:
        return {"esito": "sconosciuta", "gestore": "", "perche": ["Il certificato non viene da un Paese degli elenchi europei: da qui non posso dire se il nome è vero."]}
    g = _gestore(cert, altri, _servizi(elenco, "CA/QC"), quando)
    if g is None:
        return {"esito": "sconosciuta", "gestore": "", "perche": ["Chi ha rilasciato il certificato non è negli elenchi ufficiali dei gestori autorizzati: il nome potrebbe essere inventato."]}
    nome, capo, autorizzato = g
    fuori = {"gestore": nome, "ora_certa": certa}
    esito = "confermata"
    if not autorizzato:
        esito = "dubbia"
        perche.append("Il gestore è negli elenchi ufficiali, ma alla data della firma non risulta autorizzato.")
    if not prova["qualificato"]:
        esito = "dubbia"
        perche.append("Il gestore è riconosciuto, ma questo certificato non è di tipo «qualificato»: i controlli sull'identità possono essere stati più leggeri.")
    if not cert.not_valid_before_utc <= quando <= cert.not_valid_after_utc:
        esito = "dubbia"
        perche.append("Alla data della firma il certificato non era valido.")
    try:
        revocato = _revoca(cert, capo)
        if revocato and certa and quando < revocato:
            perche.append(f"Il certificato è stato revocato il {_giorno(revocato)}, dopo la firma: l'ora è certificata, quindi la firma resta buona.")
        elif revocato:
            return fuori | {"esito": "revocata", "perche": perche + [f"Il certificato è stato revocato o sospeso il {_giorno(revocato)}." + (
                "" if certa else " La data della firma non è certificata, quindi non si può dire che sia stata messa prima.")]}
        elif cert.not_valid_after_utc < ora and certa:
            perche.append("Il gestore non segnala revoche, ma il certificato ormai è scaduto e potrebbe non averne più memoria.")
        elif cert.not_valid_after_utc >= ora:
            perche.append("Il gestore conferma che il certificato non è revocato.")
    except NienteInternet:
        esito = "dubbia"
        perche.append("Non sono riuscito a sapere se il certificato è stato revocato.")
    if cert.not_valid_after_utc < ora and not certa:
        esito = "dubbia"
        perche.append(f"Il certificato è scaduto il {_giorno(cert.not_valid_after_utc)} e la data della firma non è certificata da una marca temporale: "
                      "non si può essere sicuri che sia stata messa prima, né che non fosse stato revocato.")
    return fuori | {"esito": esito, "perche": perche}


def _solo_marca(cert, altri, quando):
    """Una marca temporale su tutto il documento: non c'e' una persona, conta chi certifica l'ora."""
    try:
        elenco = _paese(_codice_paese(cert))
    except (NienteInternet, ElencoFalso):
        return {"esito": "senza_internet", "gestore": "", "perche": ["Non riesco ad avere gli elenchi ufficiali: controlla la connessione e riprova."]}
    g = _gestore_marca(cert, altri, _servizi(elenco, "TSA/QTST"), quando) if elenco is not None else None
    if g is None or not g[2]:
        return {"esito": "sconosciuta", "gestore": "", "perche": ["Chi certifica l'ora non è negli elenchi ufficiali dei gestori autorizzati."]}
    return {"esito": "confermata", "gestore": g[0], "ora_certa": True, "perche": ["L'ora è certificata da un gestore riconosciuto."]}


def _gestore_marca(cert, altri, servizi, quando):
    """Per le marche temporali nell'elenco c'e' spesso il certificato della marca stessa, non chi l'ha rilasciato."""
    quando = quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc)
    stessi = [(n, cert, _autorizzato(s, quando)) for n, certificati, s in servizi if cert in certificati]
    return max(stessi, key=lambda t: t[2]) if stessi else _gestore(cert, altri, servizi, quando)


def verifica(prove):
    """L'esito per ogni firma, nello stesso ordine; None dove non c'e' niente da controllare."""
    with _in_corso:                                          # due clic non scaricano due volte
        fuori = []
        for p in prove:
            try:
                fuori.append(una(p) if p else None)
            except Exception as e:                           # certificato scritto in modo strano
                print("[identita]", type(e).__name__, str(e)[:200], flush=True)
                fuori.append({"esito": "sconosciuta", "gestore": "", "perche": ["Questo certificato è scritto in un modo che non so controllare."]})
        return fuori
