"""Leggi: compilare un modulo, un campo alla volta (la pagina e' compila.js).

Il PDF aperto si tocca solo per mostrare quello che si scrive; quello da salvare si rifa' ogni volta dal file di partenza.
Gli script del PDF non partono mai: dei loro calcoli si rifanno solo quelli noti (somme, prodotti, medie, minimi e massimi).
"""
import json
import re
from decimal import Decimal, ROUND_HALF_UP

import formule

SOLA_LETTURA, OBBLIGATORIO = 1, 2
RIGHE, SEGRETO, CASELLE, FISSA, RADIO, PULSANTE, TENDINA, LIBERO, PIU, INSIEME = (1 << n for n in (12, 13, 24, 14, 15, 16, 17, 18, 21, 25))
SPENTO, LUNGO = "Off", 20000
NOTI = re.compile(r"(\s*(AF\w+_(Format|Keystroke|Validate)\w*\([^;]*\)|AFSimple_Calculate\([^;]*\));?\s*)*", re.S)


# ------------------------------------------------------------ gli oggetti del PDF
def _m():
    import pymupdf
    return pymupdf.mupdf


def _pdf(doc):
    import pymupdf
    return pymupdf._as_pdf_document(doc)


def _ogg(doc, xref):
    return _m().pdf_new_indirect(_pdf(doc), xref, 0)


def _c_e(o):
    return bool(o.m_internal) and not _m().pdf_is_null(o)


def _voce(o, *nomi):
    for n in nomi:
        o = _m().pdf_dict_gets(o, n)
    return o


def _ereditata(o, nome):
    return _m().pdf_dict_gets_inheritable(o, nome)


def _testo(o):
    m = _m()
    if not _c_e(o):
        return ""
    if m.pdf_is_stream(o):
        return m.pdf_load_stream(o).fz_buffer_extract().decode("latin1").replace("\0", "")
    return m.pdf_to_name(o) if m.pdf_is_name(o) else m.pdf_to_text_string(o) if m.pdf_is_string(o) else ""


def _lista(o):
    m = _m()
    return [m.pdf_array_get(o, i) for i in range(m.pdf_array_len(o))] if m.pdf_is_array(o) else []


def _campo(o):
    """Il campo vero e proprio di un riquadro: quello che ha un nome."""
    for _ in range(20):
        if _c_e(_voce(o, "T")) or not _c_e(_voce(o, "Parent")):
            break
        o = _voce(o, "Parent")
    return o


def _nome(o):
    parti = []
    for _ in range(20):
        if not _c_e(o):
            break
        if _c_e(_voce(o, "T")):
            parti.append(_testo(_voce(o, "T")))
        o = _voce(o, "Parent")
    return ".".join(reversed(parti))


def _acceso(o):
    """Il nome dello stato segnato di una casella; «Yes» se il PDF non lo dice."""
    m = _m()
    for dove in ("N", "D"):
        stati = _voce(o, "AP", dove)
        if m.pdf_is_dict(stati) and not m.pdf_is_stream(stati):
            for i in range(m.pdf_dict_len(stati)):
                n = m.pdf_to_name(m.pdf_dict_get_key(stati, i))
                if n != SPENTO:
                    return n
    return "Yes"


def _script(o):
    return {k: _testo(_voce(_ereditata(o, "AA"), k, "JS")) for k in ("K", "F", "V", "C")}


class _Riquadro:
    """Non uso i Widget di PyMuPDF: tengono occupata la pagina, che poi non si puo' piu' rileggere."""

    def __init__(self, doc, annotazione):
        import pymupdf
        m = _m()
        self.doc, self.annotazione, o = doc, annotazione, m.pdf_annot_obj(annotazione)
        self.xref, self.visto = m.pdf_to_num(o), pymupdf.Rect(m.pdf_bound_widget(annotazione))
        v = [m.pdf_to_real(x) for x in _lista(_voce(o, "Rect"))] + [0] * 4
        self.largo, self.alto = abs(v[2] - v[0]), abs(v[3] - v[1])


def _riquadri(p):
    """I riquadri dei campi di una pagina: [(riquadro, oggetto), …]."""
    m, fuori = _m(), []
    a = m.pdf_first_widget(m.pdf_page_from_fz_page(p.this))
    while a.m_internal:
        w = _Riquadro(p.parent, a)
        if w.xref:
            fuori.append((w, _ogg(p.parent, w.xref)))
        a = m.pdf_next_widget(a)
    return fuori


# ------------------------------------------------------------ leggere il modulo
def _accanto(p, r, parole):
    """La scritta subito a sinistra del campo, o appena sopra: serve quando il campo si chiama solo «f1_01»."""
    fila = [w for w in parole if w[1] < (r.y0 + r.y1) / 2 < w[3] and r.x0 - 240 < w[2] <= r.x0 + 3]
    if not fila:
        fila = [w for w in parole if r.y0 - 16 < w[3] <= r.y0 + 3 and w[2] > r.x0 - 3 and w[0] < max(r.x1, r.x0 + 160)]
        fila = [w for w in fila if fila and abs(w[3] - max(x[3] for x in fila)) < 4]
    return re.sub(r"[\s:._…]+$", "", " ".join(w[4] for w in sorted(fila, key=lambda w: w[0])))[-90:].strip()


def _etichetta(o, p, r, parole):
    campo = _campo(o)
    t = _testo(_ereditata(campo, "TU")) or _testo(_ereditata(o, "FT")) != "Btn" and _testo(_voce(o, "TU")) or ""
    t = " ".join(t.split())
    if t:
        return t[:400]
    t = re.sub(r"\[\d+\]", "", _testo(_voce(campo, "T"))).replace("_", " ").strip()
    if re.fullmatch(r"(?i)(campo|casella|testo|text|field|check ?box|topmost\w*|untitled|undefined|[a-z]{0,2})?[\s\d.,-]*", t):
        if not parole:
            parole.extend(p.get_text("words"))
        t = _accanto(p, r, parole) or t
    return t[:1].upper() + t[1:]


def _come(js):
    """Che cosa vuole il campo: {"data": "dd/mm/yyyy"} oppure {"numero": [decimali, separatori, simbolo, davanti]}."""
    tutto = "\n".join(js.values())
    d = re.search(r"""AFDate_\w+\(\s*["']([^"']+)""", tutto)
    if d:
        return {"data": d[1]}
    n = re.search(r"""AFNumber_Format\(\s*(\d+)\s*,\s*(\d)\s*,[^"')]*["']([^"']*)["']\s*,\s*(true|false)""", js["F"])
    if n:
        return {"numero": [min(8, int(n[1])), int(n[2]), n[3].encode().decode("unicode_escape") if n[3].isascii() else n[3], n[4] == "true"]}
    return {"numero": None} if "AFNumber" in tutto or "AFPercent" in tutto else {}


def _calcolo(js):
    """[operazione, nomi, pesi, i vuoti valgono zero] di un campo che si calcola da solo; None se non e' un calcolo noto."""
    m = re.match(r"/\*AnonCalcolo:(\w+)\*/\(function\(\)\{var N=(\[.*?\]),P=(\[.*?\]),v=", js, re.S)
    if m and m[1] == "FRM":
        f = re.search(r'pieni=0,G=(\[.*?\]),F=("(?:[^"\\]|\\.)*"),T=', js)
        try:
            posti = json.loads(f[1])
            return [m[1], json.loads(m[2]), json.loads(m[3]), posti, formule.leggi(json.loads(f[2]), max(posti) + 1)]
        except (TypeError, ValueError):
            return None
    if m:
        return [m[1], json.loads(m[2]), json.loads(m[3]), m[1] == "DIF"]
    m = re.fullmatch(r"""\s*AFSimple_Calculate\(\s*["'](SUM|AVG|PRD|MIN|MAX)["']\s*,\s*(?:new\s+Array\s*\(|\[)(.*?)[)\]]\s*\)\s*;?\s*""", js, re.S)
    if not m:
        return None
    nomi = [a or b for a, b in re.findall(r""""([^"]*)"|'([^']*)'""", m[2])]
    return [m[1], nomi, [1] * len(nomi), True]


def leggi(doc):
    """{"campi": […], "firme": quanti posti per la firma vuoti, "script": fa anche altro, "xfa": solo XFA}; i campi sono nell'ordine del modulo."""
    m, modulo = _m(), _voce(_m().pdf_trailer(_pdf(doc)), "Root", "AcroForm")
    vuoto = {"campi": [], "calcoli": {}, "firme": 0, "script": False, "xfa": False}
    if not _c_e(modulo):
        return vuoto
    if not _lista(_voce(modulo, "Fields")):
        return {**vuoto, "xfa": _c_e(_voce(modulo, "XFA"))}
    campi, calcoli, firme, script = {}, {}, 0, False
    for n in range(len(doc)):
        try:
            p = doc[n]
            riquadri = _riquadri(p)
        except Exception:                        # pagina rovinata
            continue
        parole = []
        for w, o in riquadri:
            tipo, flag = _testo(_ereditata(o, "FT")), m.pdf_to_int(_ereditata(o, "Ff"))
            nome, js = _nome(o) or f"#{w.xref}", _script(o)
            if tipo == "Sig":
                firme += not _c_e(_ereditata(o, "V"))
                continue
            if tipo not in ("Tx", "Ch", "Btn") or tipo == "Btn" and flag & PULSANTE:
                continue
            calcolo = _calcolo(js["C"]) if tipo == "Tx" else None
            script = script or not calcolo and bool(js["C"].strip()) or not re.search("Anon|AFMergeChange", "".join(js.values())) and any(not NOTI.fullmatch(js[k]) for k in "KFV")
            if calcolo:
                calcoli[nome] = calcolo
                continue
            r = w.visto
            if flag & SOLA_LETTURA or m.pdf_to_int(_voce(o, "F")) & (1 | 2 | 32) or r.is_empty or not r.intersects(p.rect):
                continue
            posto = [n, *(round(v, 2) for v in r)]
            segno = tipo == "Btn"
            c = campi.get((nome, tipo))
            if not c:
                c = campi[nome, tipo] = {
                    "id": w.xref, "nome": nome, "tipo": "scelta" if segno and flag & RADIO else "casella" if segno else "elenco" if tipo == "Ch" else "righe" if flag & RIGHE else "testo",
                    "etichetta": _etichetta(o, p, r, parole), "obbligatorio": bool(flag & OBBLIGATORIO), "posti": []}
                v = _ereditata(o, "V")
                if tipo == "Tx":
                    c.update(_come(js), **_limiti(js["V"]), valore=_testo(v).replace("\r\n", "\n").replace("\r", "\n"), massimo=m.pdf_to_int(_ereditata(o, "MaxLen")), segreto=bool(flag & SEGRETO))
                elif tipo == "Ch":
                    voci = [[_testo(x) for x in _lista(k)[:2]] if m.pdf_is_array(k) else [_testo(k)] * 2 for k in _lista(_ereditata(o, "Opt"))]
                    c.update(voci=voci, libero=bool(flag & TENDINA and flag & LIBERO), piu=bool(flag & PIU and not flag & TENDINA),
                             valore=[_testo(x) for x in _lista(v)] if m.pdf_is_array(v) else [_testo(v)] if _testo(v) else [])
                else:
                    c.update(voci=[], valore="", fissa=bool(flag & RADIO and flag & FISSA), insieme=bool(not flag & RADIO or flag & INSIEME))
            c["posti"].append(posto)
            if segno:
                stato = _acceso(o)
                gia = next((x for x in c["voci"] if x["stato"] == stato), None) if c["insieme"] else None
                if gia:
                    gia["riquadri"].append(w.xref)
                else:
                    t = "" if _c_e(_voce(o, "T")) else _testo(_voce(o, "TU"))
                    opt = _lista(_ereditata(o, "Opt"))
                    t = t or _testo(_voce(o, "Contents")) or stato.isdigit() and int(stato) < len(opt) and _testo(opt[int(stato)]) or ""
                    if not t and (flag & RADIO or c["voci"]):
                        if not parole:
                            parole.extend(p.get_text("words"))
                        t = _di_fianco(r, parole) or stato
                    gia = {"id": str(w.xref), "stato": stato, "testo": " ".join(t.split())[:200], "riquadri": [w.xref]}
                    c["voci"].append(gia)
                c["posti"][-1].append(gia["id"])
                if _testo(_voce(o, "AS")) == stato:
                    c["valore"] = gia["id"]
    campi = {k: c for k, c in campi.items() if c["nome"] not in calcoli}      # a volte lo script sta in uno solo dei suoi riquadri
    for c in campi.values():
        if c["tipo"] == "casella" and len(c["voci"]) > 1:
            c["tipo"] = "scelta"                 # piu' caselle con lo stesso nome: se ne segna una
            for v in c["voci"]:
                v["testo"] = v["testo"] or v["stato"]
    return {"campi": list(campi.values()), "calcoli": calcoli, "firme": firme, "script": script, "xfa": False}


def _di_fianco(r, parole):
    """La scritta alla destra di una casella."""
    fila = sorted((w for w in parole if w[1] < (r.y0 + r.y1) / 2 < w[3] and w[0] >= r.x1 - 2), key=lambda w: w[0])
    fuori, fine = [], r.x1 + 24
    for w in fila:
        if w[0] > fine or len(fuori) > 9:
            break
        fuori.append(w[4])
        fine = w[2] + 9
    return " ".join(fuori)


# ------------------------------------------------------------ numeri
def _numero(testo):
    """Decimal da come lo scrive una persona: all'italiana, ma se ci sono punto e virgola l'ultimo dei due separa i decimali."""
    s = re.sub(r"[^\d.,+-]", "", str(testo or ""))
    if "," in s and s.rfind(".") > s.rfind(",") or s.count(",") > 1:
        s = s.replace(",", "")
    elif "," in s or re.fullmatch(r"[-+]?\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "").replace(",", ".")
    return Decimal(s) if re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)", s) else None


def _scritto(x, come):
    """Il numero come lo vuole il campo: «1.250,50 €»."""
    if not come:
        t = f"{round(x, 8):f}"
        return (t.rstrip("0").rstrip(".") if "." in t else t).replace(".", ",")
    dec, sep, simbolo, davanti = come
    t = f"{x.quantize(Decimal(1).scaleb(-dec), ROUND_HALF_UP):{',' if sep in (0, 2) else ''}f}"
    if sep >= 2:
        t = t.replace(",", "#").replace(".", ",").replace("#", ".")
    return simbolo + t if davanti else t + simbolo


def _limiti(js):
    """{"limiti": [minimo, massimo]} se il campo accetta solo certi numeri; None da una parte: nessun limite."""
    m = re.match(r"/\*AnonLimiti:([-\d.]*):([-\d.]*)\*/", js)
    v = m.groups() if m else ()
    m = re.fullmatch(r"""\s*AFRange_Validate\(\s*(true|false)\s*,\s*["']?([-\d.]*)["']?\s*,\s*(true|false)\s*,\s*["']?([-\d.]*)["']?\s*\)\s*;?\s*""", js)
    if m:
        v = m[1] == "true" and m[2], m[3] == "true" and m[4]
    v = [float(x) if re.fullmatch(r"-?(\d+\.?\d*|\.\d+)", x or "") else None for x in v]
    return {"limiti": v} if any(x is not None for x in v) else {}


def _conto(calcolo, valori):
    if calcolo[0] == "FRM":
        _, nomi, pesi, posti, formula = calcolo
        v, pieni = [Decimal(0)] * (max(posti) + 1), 0
        for nome, peso, i in zip(nomi, pesi, posti):
            x = _numero(valori.get(nome))
            if x is not None:
                v[i] += x * Decimal(str(peso))
                pieni += 1
        return formule.calcola(formula, v) if pieni else None
    op, nomi, pesi, zero = calcolo
    v, pieni = [], 0
    for nome, peso in zip(nomi, pesi):
        for k, t in valori.items():
            if k != nome and not k.startswith(nome + "."):
                continue
            x = _numero(t)
            if x is not None:
                v.append(x * Decimal(str(peso)))
                pieni += 1
            elif zero:
                v.append(Decimal(0))
    if not pieni:
        return None
    t = v[0]
    for x in v[1:]:
        t = t * x if op == "PRD" else t - x if op == "DIF" else min(t, x) if op == "MIN" else max(t, x) if op == "MAX" else t + x
    return t / len(v) if op == "AVG" else t


# ------------------------------------------------------------ scrivere
def pulisci(modulo, valori):
    """{id: valore} con solo campi che ci sono e valori che possono avere."""
    fuori = {}
    for c in modulo["campi"]:
        v = (valori or {}).get(str(c["id"]))
        if v is None:
            continue
        if c["tipo"] in ("casella", "scelta"):
            v = str(v)
            if v and v not in [x["id"] for x in c["voci"]]:
                continue
        elif c["tipo"] == "elenco":
            v = [str(x)[:2000] for x in v] if isinstance(v, list) else [str(v)[:2000]] if v else []
            v = [x for x in v if c["libero"] or x in [a for a, _ in c["voci"]]][:None if c["piu"] else 1]
        else:
            v = str(v).replace("\r\n", "\n").replace("\0", "")[:c["massimo"] or LUNGO]
            if c["tipo"] == "testo":
                v = v.replace("\n", " ")
        fuori[c["id"]] = v
    return fuori


def applica(doc, modulo, valori, prima=None):
    """Scrive i valori nel documento aperto (prima: quelli gia' scritti) e restituisce le pagine cambiate."""
    m = _m()
    da_fare = {}                                 # nome -> (campo o None se calcolato, valore)
    for c in modulo["campi"]:
        ora = valori.get(c["id"], c["valore"])
        if ora != (prima or {}).get(c["id"], c["valore"]):
            da_fare[c["nome"]] = (c, ora)
    if not da_fare:
        return []
    if modulo["calcoli"]:
        testi = {c["nome"]: valori.get(c["id"], c["valore"]) for c in modulo["campi"] if c["tipo"] in ("testo", "righe")}
        testi.update({c["nome"]: (v or [""])[0] for c in modulo["campi"] if c["tipo"] == "elenco" for v in [valori.get(c["id"], c["valore"])]})
        for _ in range(len(modulo["calcoli"])):  # un totale puo' servire a un altro
            for nome, calcolo in modulo["calcoli"].items():
                x = _conto(calcolo, testi)
                testi[nome] = "" if x is None else _scritto(x, None)
        da_fare.update({nome: (None, testi[nome]) for nome in modulo["calcoli"]})
    radice = _voce(m.pdf_trailer(_pdf(doc)), "Root")
    m.pdf_dict_dels(_voce(radice, "AcroForm"), "XFA")       # chi leggesse quella parte non vedrebbe le risposte
    if _c_e(_voce(radice, "Perms")):             # il permesso di chi ha fatto il modulo vale solo per il file intatto
        for k in ("UR3", "UR"):
            m.pdf_dict_dels(_voce(radice, "Perms"), k)
    toccate = []
    for n in range(len(doc)):
        try:
            p = doc[n]
            miei = [(w, o, da_fare[nome]) for w, o in _riquadri(p) for nome in [_nome(o) or f"#{w.xref}"] if nome in da_fare]
        except Exception:
            continue
        if not miei:
            continue
        firme = [o for _, o in _riquadri(p) if _testo(_ereditata(o, "FT")) == "Sig" and not _c_e(_ereditata(o, "V")) and not _c_e(_voce(o, "AP"))]
        dopo = []
        for w, o, (c, v) in miei:
            tipo = _testo(_ereditata(o, "FT"))
            if tipo == "Btn" and c:
                _segna(doc, w, o, c, v)
            elif tipo == "Tx":
                dopo += _scrivi(w, o, c, v)
            elif tipo == "Ch" and c:
                dopo += _scegli(w, o, c, v)
        m.pdf_update_page(m.pdf_page_from_fz_page(p.this))
        for f in dopo:
            f()
        for o in firme:                          # sui posti per la firma il motore scriverebbe «SIGN»
            m.pdf_dict_dels(o, "AP")
        toccate.append(n)
    return toccate


def _scrivi(w, o, c, v):
    m, campo = _m(), _campo(o)
    js = _script(o)
    come, x = _come(js).get("numero"), None
    if come and v.strip():
        x = _numero(v)
    m.pdf_dict_dels(campo, "RV")
    if m.pdf_to_num(campo) != w.xref:            # un valore rimasto sul riquadro coprirebbe quello del campo
        m.pdf_dict_dels(o, "V")
    m.pdf_set_text_field_value(w.annotazione, _scritto(x, come) if x is not None else v)
    if x is None or "event.value=String(event.value)" in js["F"]:       # i moduli di Plico rileggono i numeri come si vedono
        return []
    # gli altri programmi nel campo vogliono il numero nudo, e lo vestono solo per mostrarlo
    return [lambda: m.pdf_dict_puts(campo, "V", m.pdf_new_text_string(f"{x.normalize():f}"))]


def _segna(doc, w, o, c, v):
    m, campo, stato = _m(), _campo(o), _acceso(o)
    voce = next((x for x in c["voci"] if x["id"] == v), None)
    if voce and w.xref in voce["riquadri"]:
        if not _c_e(_voce(o, "AP", "N", stato)):
            _aspetto(doc, w, o, stato, c["tipo"] == "scelta")
        m.pdf_dict_puts(o, "AS", m.pdf_new_name(stato))
        m.pdf_dict_puts(campo, "V", m.pdf_new_name(stato))
    else:
        m.pdf_dict_puts(o, "AS", m.pdf_new_name(SPENTO))
        if not voce:
            m.pdf_dict_puts(campo, "V", m.pdf_new_name(SPENTO))


def _aspetto(doc, w, o, stato, pallino):
    """Il PDF non dice come si vede la casella segnata: la si disegna col segno che chiede il modulo, o con quello solito."""
    m = _m()
    base, altezza = (w.alto, w.largo) if m.pdf_to_int(_voce(o, "MK", "R")) % 180 else (w.largo, w.alto)
    segno = next((x for x in _testo(_voce(o, "MK", "CA")) if x in "48lnuH"), "l" if pallino else "4")
    alto = min(base, altezza) * .8
    largo = {"4": .846, "8": .76, "l": .791, "n": .761, "u": .788, "H": .816}[segno] * alto
    font = doc.get_new_xref()
    doc.update_object(font, "<</Type/Font/Subtype/Type1/BaseFont/ZapfDingbats>>")

    def disegno(testo):
        x = doc.get_new_xref()
        doc.update_object(x, f"<</Type/XObject/Subtype/Form/BBox[0 0 {base:g} {altezza:g}]/Resources<</Font<</ZaDb {font} 0 R>>>>>>")
        doc.update_stream(x, testo.encode())
        return _ogg(doc, x)
    if not _c_e(_voce(o, "AP")):
        m.pdf_dict_puts(o, "AP", m.pdf_new_dict(_pdf(doc), 2))
    stati = _voce(o, "AP", "N")
    if not m.pdf_is_dict(stati) or m.pdf_is_stream(stati):
        m.pdf_dict_puts(_voce(o, "AP"), "N", m.pdf_new_dict(_pdf(doc), 2))
        stati = _voce(o, "AP", "N")
    m.pdf_dict_puts(stati, stato, disegno(f"q 0 g BT /ZaDb {alto:g} Tf {(base - largo) / 2:g} {(altezza - alto * .7) / 2:g} Td ({segno}) Tj ET Q"))
    if not _c_e(_voce(stati, SPENTO)):
        m.pdf_dict_puts(stati, SPENTO, disegno("q Q"))


def _scegli(w, o, c, scelti):
    """Sul foglio si legge il testo della voce, nel campo sta il suo valore."""
    m, campo, valori = _m(), _campo(o), [a for a, _ in c["voci"]]
    testi = [next((b for a, b in c["voci"] if a == s), s) for s in scelti]
    m.pdf_set_choice_field_value(w.annotazione, testi[0] if testi else "")

    def poi():
        if not scelti:
            m.pdf_dict_dels(campo, "V")
        elif len(scelti) == 1:
            m.pdf_dict_puts(campo, "V", m.pdf_new_text_string(scelti[0]))
        else:
            m.pdf_dict_puts(campo, "V", _elenco(w, [m.pdf_new_text_string(s) for s in scelti]))
        posti = sorted(valori.index(s) for s in scelti if s in valori)
        if posti:
            m.pdf_dict_puts(campo, "I", _elenco(w, [m.pdf_new_int(i) for i in posti]))
        else:
            m.pdf_dict_dels(campo, "I")
        if not m.pdf_to_int(_ereditata(o, "Ff")) & TENDINA:
            _evidenzia(w, o, posti)
    return [poi]


def _elenco(w, voci):
    m = _m()
    a = m.pdf_new_array(_pdf(w.doc), len(voci))
    for v in voci:
        m.pdf_array_push(a, v)
    return a


def _evidenzia(w, o, posti):
    """Colora le righe scelte di un elenco sempre aperto; se sono fuori dal riquadro, l'elenco scorre fino alla prima."""
    doc, n = w.doc, _m().pdf_to_num(_voce(o, "AP", "N"))
    if not posti or not n:
        return
    testo = doc.xref_stream(n).decode("latin1")
    # cosi' il motore scrive l'elenco: il punto di partenza e poi un passo in giu' per ogni voce
    inizio = re.search(r"\n(\S+) (\S+) Td\n0 -(\S+) Td", testo)
    if not inizio:
        return
    x, y, passo = map(float, inizio.groups())
    giu = passo * posti[0] if y - passo * (posti[-1] + 1) < 0 else 0
    fasce = "".join(f"1 {y + giu - passo * (i + 1) - passo * .25:g} {w.largo - 2:g} {passo:g} re f\n" for i in posti)
    testo = testo[:inizio.start()] + f"\n{x:g} {y + giu:g} Td\n0 -{passo:g} Td" + testo[inizio.end():]
    doc.update_stream(n, testo.replace("\nBT\n", f"\n.7 .82 .95 rg\n{fasce}BT\n", 1).encode("latin1"))


def finale(doc, modulo, valori, blocca):
    """Prepara il documento da salvare; bloccato, le risposte diventano parte della pagina e non si cambiano piu'."""
    applica(doc, modulo, valori)
    if not blocca:
        return
    m = _m()
    for p in doc:                                # i posti per la firma vuoti non devono lasciare segni
        for _, o in _riquadri(p):
            if _testo(_ereditata(o, "FT")) == "Sig" and not _c_e(_ereditata(o, "V")):
                m.pdf_dict_puts(o, "F", m.pdf_new_int(2))
    doc.bake(annots=False, widgets=True)
