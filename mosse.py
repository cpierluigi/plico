"""Come si spostano, ingrandiscono, girano e copiano gli oggetti che ci sono gia' nel PDF (oggetti.py li ridisegna).

La pagina manda «mossi»: {codice: [dx, dy]} per il semplice spostamento, oppure {codice: [a, b, c, d, e, f, piano]}, la trasformazione
sul foglio come si vede (y verso il basso) e il piano: 1 davanti a tutto, -1 dietro a tutto, 0 dov'era.
Il codice di una copia e' quello dell'originale con un numero: «d12.1» e' la prima copia di «d12».
"""
import math
import re

FERMO = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
_CODICE = re.compile(r"([dgar]\d{1,9})(?:\.(\d{1,5}))?")


def per(m, n):
    """Trasformazione m seguita da n."""
    return (m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3], m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3],
            m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5])


def inversa(m):
    d = m[0] * m[3] - m[1] * m[2]
    if abs(d) < 1e-12:
        raise ValueError
    a, b, c, e = m[3] / d, -m[1] / d, -m[2] / d, m[0] / d
    return (a, b, c, e, -(m[4] * a + m[5] * c), -(m[4] * b + m[5] * e))


def cassa(m, punti):
    x, y = [m[0] * a + m[2] * b + m[4] for a, b in punti], [m[1] * a + m[3] * b + m[5] for a, b in punti]
    return (min(x), min(y), max(x), max(y))


def angoli(r):
    return [(r[i], r[j]) for i in (0, 2) for j in (1, 3)]


def dentro(m, t):
    """La trasformazione t del foglio, scritta con le misure in uso dentro m."""
    return per(per(m, t), inversa(m))


def girata(gradi, x, y):
    """Un giro in senso orario intorno a un punto del foglio."""
    a = math.radians(gradi)
    c, s = math.cos(a), math.sin(a)
    return (c, s, -s, c, x - c * x + s * y, y - s * x - c * y)


def scrivi(m):
    return b"%.6f %.6f %.6f %.6f %.4f %.4f" % tuple(m)


def _valida(v):
    try:
        v = [float(x) for x in v]
    except (TypeError, ValueError):
        return None
    if len(v) == 2:
        v = [1, 0, 0, 1, *v]
    piano = 0
    if len(v) == 7:
        piano = v.pop()
        piano = 1 if piano > 0 else -1 if piano < 0 else 0
    if len(v) != 6 or not all(math.isfinite(x) and abs(x) < 1e5 for x in v) or abs(v[0] * v[3] - v[1] * v[2]) < 1e-6:
        return None
    return tuple(v), piano


def istanze(mossi, via=()):
    """{codice dell'originale: [(trasformazione, piano), …]}: dove va disegnato, una voce per ogni volta che si vede.
    «via» = originali eliminati: restano le loro copie. Chi non ha voci qui non si tocca."""
    prima, copie = {}, {}
    for k, v in (mossi or {}).items():
        c, v = _CODICE.fullmatch(str(k)), _valida(v) if isinstance(v, (list, tuple)) else None
        if not c or not v:
            continue
        if c[2]:
            copie.setdefault(c[1], []).append((int(c[2]), v))
        elif v != (FERMO, 0):
            prima[c[1]] = v
    out = {}
    for k in {**prima, **copie}:
        out[k] = ([] if k in via else [prima.get(k, (FERMO, 0))]) + [v for _, v in sorted(copie.get(k, []))]
    return {k: v for k, v in out.items() if v}
