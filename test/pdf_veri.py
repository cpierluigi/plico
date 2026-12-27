"""Prova gli strumenti su una cartella di PDF veri, presi da fonti pubbliche (pdf_veri_scarica.py).

Uso:  python test/pdf_veri.py CARTELLA [quanti insieme, di solito 3]
I PDF veri restano fuori dal progetto e da git. Ogni file si prova in un processo a parte: se uno chiude Python o non finisce,
si vede quale, e gli altri vanno avanti. Un rifiuto con un messaggio in italiano (ValueError) va bene; un errore qualsiasi no.
"""
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

QUI = Path(__file__).resolve().parent
TEMPO = 90                  # secondi per ogni file
PAGINE = 12                 # pagine confrontate a vista


def _vista(dati):
    """Le prime pagine, piccole e in grigio."""
    import pymupdf
    fuori = []
    with pymupdf.open(stream=dati, filetype="pdf") as d:
        for n in range(min(PAGINE, len(d))):
            p = d[n]
            k = 160 / max(p.rect.width, p.rect.height, 1)
            fuori.append(p.get_pixmap(matrix=pymupdf.Matrix(k, k), colorspace=pymupdf.csGRAY))
        return len(d), fuori


def _diversa(a, b):
    """La pagina piu' cambiata: quanta parte dei punti e' molto diversa (0-1)."""
    if a[0] != b[0]:
        return 1.0
    peggio = 0
    for x, y in zip(a[1], b[1]):
        if (x.width, x.height) != (y.width, y.height):
            return 1.0
        peggio = max(peggio, sum(abs(i - j) > 70 for i, j in zip(x.samples, y.samples)) / max(1, len(x.samples)))
    return peggio


def uno(percorso):
    sys.path[:0] = [str(QUI.parent)]
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pymupdf.TOOLS.mupdf_display_warnings(False)
    import comprimi, esporta, leggi, modifica, moduli, pulisci, salva_pdf, sblocca, unisci
    nome, dati = Path(percorso).name, Path(percorso).read_bytes()
    if not nome.lower().endswith(".pdf"):
        nome += ".pdf"
    esito, prima = {}, None

    def prova(cosa, f):
        t = time.time()
        print(cosa, end=" ", file=sys.stderr, flush=True)
        try:
            r = f()
            esito[cosa] = ["ok" if not r else r, round(time.time() - t, 1)]
        except ValueError as e:
            tipo = "password" if isinstance(e, salva_pdf.ServePassword) else "rifiuto"
            # i ValueError delle librerie sono in inglese: quelli sono difetti
            if type(e) is ValueError and not any(c in str(e) for c in "«»àèéìòù") and not str(e).endswith("."):
                tipo = "ERRORE"
            esito[cosa] = [f"{tipo}: {e}", round(time.time() - t, 1)]
        except Exception as e:
            esito[cosa] = [f"ERRORE: {type(e).__name__}: {e}", round(time.time() - t, 1)]

    def apri():
        nonlocal prima
        salva_pdf.apri(dati, nome).close()
        prima = _vista(dati)

    def uguale(nuovi, quanto=.03):
        d = _diversa(prima, _vista(nuovi))
        return f"DIVERSO: {d:.0%}" if d > quanto else None

    prova("apri", apri)
    if prima:
        prova("modifica", lambda: modifica.carica(nome, dati) and None)

        def lettore():
            r = leggi.carica(nome, dati)
            for n in {0, len(r["pagine"]) - 1}:
                leggi.immagine(r["id"], n, 1)
                leggi.testo(r["id"], n)
            leggi.cerca(r["id"], "the")
        prova("leggi", lettore)
        prova("moduli", lambda: moduli.carica(nome, dati) and None)
        prova("comprimi", lambda: uguale(comprimi.comprimi(dati)[0]))

        def unito():
            f = unisci.carica(nome, dati)
            return uguale(unisci.crea([{"id": f["id"], "p": n, "rot": 0} for n in range(f["pagine"])])[0])
        prova("pagine", unito)
        prova("pulisci", lambda: pulisci.pulisci(nome, dati)[1] and None)
        prova("sblocca", lambda: uguale(sblocca.togli(nome, dati, "")))

        def word():
            import io
            import docx
            with salva_pdf.apri(dati, nome) as d:
                docx.Document(io.BytesIO(esporta.word(d)[0]))
        prova("word", word)

        def powerpoint():
            import io
            import zipfile
            from xml.dom import minidom
            import diapositive
            with salva_pdf.apri(dati, nome) as d, zipfile.ZipFile(io.BytesIO(diapositive.powerpoint(d)[0])) as z:
                fogli = [n for n in z.namelist() if n.startswith("ppt/slides/slide")]
                for n in fogli:
                    minidom.parseString(z.read(n))
                return None if len(fogli) == len(d) else f"DIVERSO: {len(fogli)} diapositive"
        prova("powerpoint", powerpoint)
    print("\n" + json.dumps(esito))


def _lancia(f):
    t = time.time()
    try:
        r = subprocess.run([sys.executable, "-B", __file__, "--uno", str(f)], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=TEMPO)
    except subprocess.TimeoutExpired as e:
        fatte = (e.stderr.decode("utf-8", "replace") if isinstance(e.stderr, bytes) else e.stderr or "").split()
        return f, {fatte[-1] if fatte else "tutto": [f"LENTO: oltre {TEMPO} secondi in tutto", TEMPO]}
    try:
        return f, json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return f, {"tutto": [f"CHIUSO: codice {r.returncode} {r.stderr.strip()[-200:]}", round(time.time() - t, 1)]}


def main():
    for flusso in (sys.stdout, sys.stderr):
        flusso.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1] == "--uno":
        return uno(sys.argv[2])
    radice = Path(sys.argv[1])
    elenco = [radice] if radice.is_file() else sorted(radice.rglob("*.pdf"))
    conto, male = {}, 0
    with concurrent.futures.ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 3) as insieme:
        for f, esito in insieme.map(_lancia, elenco):
            brutti = [f"{c}: {r} ({s} s)" for c, (r, s) in esito.items() if r.split(":")[0].isupper()]
            for r, _ in esito.values():
                conto[r.split(":")[0]] = conto.get(r.split(":")[0], 0) + 1
            if brutti:
                male += 1
                print(f.name, "|", " | ".join(brutti)[:600], flush=True)
    print(f"\n{len(elenco)} PDF, {male} con problemi. Prove per esito: {conto}")
    return 1 if male else 0


if __name__ == "__main__":
    raise SystemExit(main())
