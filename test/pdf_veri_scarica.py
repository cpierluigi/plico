"""Scarica i PDF veri per pdf_veri.py, FUORI dal progetto: documenti pubblici e la raccolta con cui si prova pdf.js.

Uso:  python test/pdf_veri_scarica.py CARTELLA        (circa 700 file, 100 MB; quelli gia' scaricati si saltano)
"""
import concurrent.futures
import json
import sys
import urllib.request
from pathlib import Path

PROGETTO = Path(__file__).resolve().parent.parent
RACCOLTA = "https://api.github.com/repos/mozilla/pdf.js/contents/test/pdfs?ref=master"
FONTI = {                    # solo documenti pubblici, senza dati di privati
    "irs-w9": "https://www.irs.gov/pub/irs-pdf/fw9.pdf",
    "irs-1040": "https://www.irs.gov/pub/irs-pdf/f1040.pdf",
    "irs-istruzioni": "https://www.irs.gov/pub/irs-pdf/i1040gi.pdf",
    "arxiv-attention": "https://arxiv.org/pdf/1706.03762",
    "arxiv-resnet": "https://arxiv.org/pdf/1512.03385",
    "costituzione": "https://www.cortecostituzionale.it/documenti/download/pdf/Costituzione_della_Repubblica_italiana.pdf",
    "nist": "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63b.pdf",
    "onu": "https://www.un.org/en/udhrbook/pdf/udhr_booklet_en_web.pdf",
    "legge142": "https://www.ce.camcom.it/sites/default/files/contenuto_redazione/l142_90.pdf",
    "agcom": "https://www.agcom.it/sites/default/files/migration/delibera/Delibera%20277-19-CONS.pdf",
    "inventario-novara": "https://archiviodistatonovara.cultura.gov.it/fileadmin/risorse/Atti_e_inventari/Inventari/Comune_Novara_Delibere_Contratti_Manifesti_inventario.pdf",
    "statuto-voghera": "https://dait.interno.gov.it/documenti/statuti/voghera.pdf",
    "statuto-dueville": "https://dait.interno.gov.it/documenti/statuti/dueville.pdf",
    "statuto-greve": "https://dait.interno.gov.it/documenti/statuti/greve_in_chianti.pdf",
    "statuto-imperia": "https://dait.interno.gov.it/documenti/statuti/statuto-comune-im-imperia.pdf",
    "statuto-brusaporto": "https://dait.interno.gov.it/documenti/statuti/brusaporto.pdf",
}


def _leggi(url):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(r, timeout=90) as f:
        return f.read(60_000_000)


def scarica(dove, url):
    if dove.exists():
        return None
    try:
        dati = _leggi(url)
    except OSError as e:
        return f"{dove.name}: {e}"
    if b"%PDF" not in dati[:1024]:
        return f"{dove.name}: non è un PDF"
    dove.write_bytes(dati)
    return None


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    cartella = Path(sys.argv[1]).resolve()
    if cartella == PROGETTO or PROGETTO in cartella.parents:
        print("Scegli una cartella fuori dal progetto.")
        return 1
    (cartella / "raccolta").mkdir(parents=True, exist_ok=True)
    elenco = [(cartella / f"{n}.pdf", u) for n, u in FONTI.items()]
    elenco += [(cartella / "raccolta" / Path(x["name"]).name, x["download_url"]) for x in json.loads(_leggi(RACCOLTA)) if x["name"].endswith(".pdf")]
    with concurrent.futures.ThreadPoolExecutor(8) as insieme:
        for errore in insieme.map(lambda x: scarica(*x), elenco):
            if errore:
                print("✗", errore)
    print(len(list(cartella.rglob("*.pdf"))), "PDF in", cartella)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
