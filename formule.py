"""Le formule dei campi calcolati: «A × B × (1 + 22%)», dove A, B… sono i campi scelti, in ordine.

La stessa formula si calcola qui, nella pagina di Moduli (formule.js) e nel lettore PDF: nel file va un'espressione ricostruita
dai pezzi riconosciuti, mai il testo com'e' stato scritto.
"""
import re
from decimal import Decimal, DivisionByZero, InvalidOperation

PEZZI = re.compile(r"\s*(?:(\d+(?:[.,]\d+)?)\s*(%)?|([A-Za-z])(?![A-Za-z])|([-+*/×÷:()−–]))")
UGUALI = {"×": "*", "÷": "/", ":": "/", "−": "-", "–": "-"}


def leggi(testo, quanti):
    """La formula come albero: un Decimal, ("campo", indice), ("-", a) oppure (operazione, a, b). ValueError con la spiegazione."""
    testo, pezzi, i = str(testo or "")[:300].strip(), [], 0
    while i < len(testo):
        m = PEZZI.match(testo, i)
        if not m:
            raise ValueError(f"non capisco «{testo[i:i + 12].strip()}»")
        i = m.end()
        if m[1]:
            pezzi.append(Decimal(m[1].replace(",", ".")) / (100 if m[2] else 1))
        elif m[3]:
            n = ord(m[3].upper()) - 65
            if n >= quanti:
                raise ValueError(f"«{m[3].upper()}» non è fra i campi scelti")
            pezzi.append(("campo", n))
        else:
            pezzi.append(UGUALI.get(m[4], m[4]))
    if not pezzi:
        raise ValueError("è vuota")
    pezzi.append(None)

    def primo(giu):
        x = pezzi.pop(0)
        if giu > 40:
            raise ValueError("ha troppe parentesi")
        if x == "-":
            return ("-", primo(giu + 1))
        if x == "+":
            return primo(giu + 1)
        if x == "(":
            x = somma(giu + 1)
            if pezzi.pop(0) != ")":
                raise ValueError("manca una parentesi chiusa")
            return x
        if x is None:
            raise ValueError("finisce a metà")
        if isinstance(x, str):
            raise ValueError(f"«{x}» è fuori posto")
        return x

    def fila(segni, sotto, giu):
        a = sotto(giu)
        while isinstance(pezzi[0], str) and pezzi[0] in segni:
            a = (pezzi.pop(0), a, sotto(giu))
        return a

    def somma(giu):
        return fila("+-", lambda g: fila("*/", primo, g), giu)
    albero = somma(0)
    if pezzi[0] is not None:
        raise ValueError("c’è una parentesi di troppo" if pezzi[0] == ")" else "manca un segno fra due valori")
    return albero


def calcola(x, valori):
    """Il risultato, con un Decimal per ogni campo; None se si divide per zero."""
    if isinstance(x, Decimal):
        return x
    if x[0] == "campo":
        return valori[x[1]]
    v = [calcola(y, valori) for y in x[1:]]
    if None in v:
        return None
    try:
        return -v[0] if len(v) == 1 else v[0] + v[1] if x[0] == "+" else v[0] - v[1] if x[0] == "-" else v[0] * v[1] if x[0] == "*" else v[0] / v[1]
    except (DivisionByZero, InvalidOperation):
        return None


def js(x):
    """Per il lettore PDF: T[i] e' il valore del campo i."""
    if isinstance(x, Decimal):
        return f"{x:f}"
    if x[0] == "campo":
        return f"T[{x[1]}]"
    return f"(-{js(x[1])})" if len(x) == 2 else f"({js(x[1])}{x[0]}{js(x[2])})"
