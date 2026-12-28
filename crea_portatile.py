"""Prepara la versione portatile: una cartella con dentro programma, Python, librerie e modello, da copiare dove si vuole.

Uso:  python crea_portatile.py [cartella nuova]        (di solito «Plico portatile» sul Desktop; serve internet; circa 4 GB)

Si apre con AVVIA.bat senza installare niente e senza diritti di amministratore: i .bat riconoscono la cartella «python» e
tengono i dati in «dati». Si aggiorna come le altre copie. Il Python e' quello ufficiale di python.org, nella versione da mettere
dentro altri programmi, uguale a quello con cui gira questo file. Liste personali e dati di chi la prepara non entrano.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
NUMERO = ".".join(map(str, sys.version_info[:3]))
INDIRIZZO = f"https://www.python.org/ftp/python/{NUMERO}/python-{NUMERO}-embed-amd64.zip"
LIBRERIE = ["pymupdf==2.3", "python-docx", "pillow", "rapidocr==3.10.1", "onnxruntime", "opencv-python-headless", "asn1crypto", "cryptography", "fonttools",
            "msvc-runtime"]                       # le librerie Microsoft che su un PC appena installato possono mancare
FIRMA = "$f=Get-AuthenticodeSignature -LiteralPath $env:FILE; if ($f.Status -ne 'Valid' -or $f.SignerCertificate.Subject -notmatch 'O=Python Software Foundation') { exit 1 }"


def esegui(*comando, **altro):
    subprocess.run([str(c) for c in comando], check=True, **altro)


def metti_python(dove, area):
    print(f"  [1/4] Python {NUMERO} da python.org…", flush=True)
    archivio = area / "python.zip"
    with urllib.request.urlopen(INDIRIZZO, timeout=60) as r, open(archivio, "wb") as f:
        shutil.copyfileobj(r, f)
    with zipfile.ZipFile(archivio) as z:
        z.extractall(dove)
    for nome in ("python.exe", "pythonw.exe"):
        esegui("powershell", "-NoProfile", "-Command", FIRMA, env={**os.environ, "FILE": str(dove / nome), "PSModulePath": ""})
    (elenco,) = dove.glob("python*._pth")
    # dove cercare: libreria di Python, librerie aggiunte, programma (la cartella sopra). Senza «import site», che ci metterebbe
    # anche le librerie personali dell'utente del PC
    elenco.write_text(f"{elenco.stem}.zip\n.\nLib\\site-packages\n..\n", encoding="ascii")


def metti_librerie(python, area):
    # il pip di fuori mette dentro solo pip: lasciato fare tutto, crederebbe gia' installato quello che vede nel suo ambiente
    base = ["--disable-pip-version-check", "install", "--quiet", "--no-warn-script-location"]
    fuori = [sys.executable, "-m", "pip", "--python", python, *base, "--ignore-installed"]
    pip = [python, "-m", "pip", *base]
    print("  [2/4] PyTorch e le altre librerie (qualche minuto)…", flush=True)
    esegui(*fuori, "pip")
    esegui(*pip, "setuptools", "wheel")
    esegui(*pip, "torch", "--index-url", "https://download.pytorch.org/whl/cpu")
    esegui(sys.executable, "-m", "pip", "--disable-pip-version-check", "wheel", "--quiet", "--no-deps", "-w", area, QUI / "privacy-filter")
    esegui(*pip, *LIBRERIE, *area.glob("opf-*.whl"))


def sfoltisci(librerie):
    """Via quello che serve solo a chi programma: meta' dei file in meno, e su una chiavetta la copia dura la meta'."""
    shutil.rmtree(librerie / "torch" / "include")
    for p in librerie.glob("**/*.lib"):
        p.unlink()
    for nome in ("numpy", "sympy", "networkx"):
        for p in [x for x in (librerie / nome).glob("**/tests") if x.is_dir()]:
            shutil.rmtree(p)


def metti_programma(dest, modello):
    print("  [3/4] Programma e modello…", flush=True)
    sys.argv = [sys.argv[0]]
    import crea_zip
    for p, relativo in crea_zip.contenuto():
        (dest / relativo).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest / relativo)
    (dest / "modello").mkdir()
    for nome in crea_zip.PESI:
        shutil.copy2(modello / nome, dest / "modello" / nome)


def prova(dest, python):
    """Il modello parte davvero, con quello che c'e' nella cartella e basta? Intanto scarica il vocabolario che gli serve."""
    print("  [4/4] Provo il modello…", flush=True)
    codice = ("import sys, time, app, ia, documenti, lettore; ia.carica(prova=True)\n"
              "while ia._stato['in_corso']: time.sleep(.2)\n"
              "sys.exit(ia.stato()['errore'] or not ia.stato()['pronto'])")
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith(("ANON", "PYTHON", "TIKTOKEN"))}
    with tempfile.TemporaryDirectory() as vuota:
        esegui(python, "-X", "utf8", "-c", codice, cwd=dest, env={**ambiente, "ANON_DATI": str(dest / "dati"), "ANON_PORTATILE": "1", "TEMP": vuota, "TMP": vuota})
    if not any((dest / "dati" / "vocabolario").iterdir()):
        raise SystemExit("Manca il vocabolario del modello.")


def pulisci(dest, python):
    """Via i percorsi del PC di chi la prepara (c'e' dentro il suo nome utente), e librerie gia' pronte: si apre prima."""
    librerie = dest / "python" / "Lib" / "site-packages"
    shutil.rmtree(dest / "python" / "Scripts", ignore_errors=True)               # comandi legati alla cartella in cui sono nati
    for p in librerie.glob("*.dist-info/direct_url.json"):
        p.unlink()
    for p in dest.glob("**/__pycache__"):
        shutil.rmtree(p, ignore_errors=True)
    # qualche libreria ha file di prova che non si compilano: non importa
    subprocess.run([str(python), "-m", "compileall", "-q", "-q", "-j", "0", "-s", str(dest), "-p", "Plico", "--invalidation-mode", "unchecked-hash", str(librerie)])


def main():
    desktop = Path(os.environ["USERPROFILE"]) / "Desktop"
    dest = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else desktop / "Plico portatile"
    modello = Path(os.environ.get("ANONIMIZZATORE_MODELLO", QUI / "modello"))
    if dest.exists():
        raise SystemExit(f"Esiste già: {dest}\nSpostala o rinominala, poi riprova: non la sovrascrivo.")
    if not (modello / "config.json").is_file():
        raise SystemExit(f"Manca il modello in {modello}.")
    print(f"\n  Preparo {dest}", flush=True)
    lavoro = dest.with_name(dest.name + " (in preparazione)")
    lavoro.mkdir(parents=True)
    try:
        with tempfile.TemporaryDirectory(prefix="plico_portatile_") as area:
            metti_python(lavoro / "python", Path(area))
            metti_librerie(lavoro / "python" / "python.exe", Path(area))
        sfoltisci(lavoro / "python" / "Lib" / "site-packages")
        metti_programma(lavoro, modello)
        prova(lavoro, lavoro / "python" / "python.exe")
        pulisci(lavoro, lavoro / "python" / "python.exe")
    except BaseException:
        shutil.rmtree(lavoro, ignore_errors=True)
        raise
    for _ in range(60):                          # l'antivirus puo' tenere aperto per un po' qualche file appena scritto
        try:
            lavoro.rename(dest)
            break
        except PermissionError:
            time.sleep(2)
    else:
        raise SystemExit(f"La cartella è pronta ma Windows non la lascia rinominare: togli tu « (in preparazione)» da {lavoro}")
    peso = sum(p.stat().st_size for p in dest.rglob("*") if p.is_file()) / 1e9
    print(f"\n  Pronta: {dest} ({peso:.1f} GB). Si apre con AVVIA.bat.")


if __name__ == "__main__":
    main()
