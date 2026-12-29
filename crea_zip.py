"""Prepara lo ZIP usando solo percorsi esplicitamente ammessi.
Aggiornare l'elenco OPF quando si cambia la copia di privacy-filter.
Uso: python crea_zip.py [con_modello]
"""
import datetime
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from versione import VERSIONE

QUI = Path(__file__).resolve().parent
con_modello = len(sys.argv) > 1 and sys.argv[1] == "con_modello"
desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
cartella = desktop if desktop.exists() else QUI.parent
nome = f"Plico_{VERSIONE}_{datetime.datetime.now():%Y-%m-%d_%H%M%S}{'_con_modello' if con_modello else ''}.zip"
FILE_PRINCIPALI = ["app.py", "versione.py", "cartella_dati.py", "passaggio.js", "passaggio.py", "bozze.py", "bozze.js", "elenco.py", "elenco.js", "interfaccia.js", "testata.html", "testata.js", "testata.css", "inizio.html", "inizio.js", "inizio.css", "funzioni.js", "recenti.js", "schermo.js", "aspetto.js", "password.js", "p7m.js", "firma.js", "qr.js", "timbri.js", "timbri.py", "compila.js", "compila.py", "controlla.js", "controlla.py", "formule.js", "formule.py", "trasforma.js", "appunti.js", "tasto_destro.js", "menu_modifica.js", "menu.js", "collega.js", "avviso.js", "nascosti.py", "sblocca.py", "sblocca.html", "schermo.py", "collegamento.py", "icona.ico", "logo.png", "interfaccia.css", "documenti.py", "ia.py", "comprimi.py", "gruppo.py", "lettura.py", "diapositive.py", "aggiornamenti.py", "aggiorna.py", "crea_zip.py",
                   "regole_privacy.py", "scarica_modello.py", "anonimizza.html", "comprimi.html", "aggiornamenti.html",
                   "unisci.py", "pulisci.py", "immagini.py", "spezza_testo.py", "lingue_ocr.py", "lettore.py", "salva_pdf.py", "modifica.py", "oggetti.py", "mosse.py", "pezzi.py", "riprese.py", "colori.py", "paragrafi.py", "fogli.py", "ricercabile.py", "esporta.py", "archivio.py", "modifica.html", "leggi.py", "assistente.py", "originali.py", "assistente.js", "firme.py", "busta.py", "identita.py", "leggi.html", "leggi.js", "leggi.css", "moduli.py", "moduli.html", "unisci.html", "pulisci.html", "immagini.html",
                   "AVVIA.bat", "strumenti/AVVIA_CON_FINESTRA.bat", "INSTALLA.bat", "strumenti/AGGIORNA.bat", "strumenti/CREA_ZIP.bat", "LEGGIMI.txt", "crea_bat.py", "crea_portatile.py"]
LEGALI = ["LICENSE", "AVVISI_LEGALI.md", "README.md",          # dalla cartella «pubblico»
          "installa.ps1", "disinstalla.ps1", "strumenti/SCARICA_E_INSTALLA.bat", "strumenti/DISINSTALLA.bat"]
TESSDATA = ["ita.traineddata", "eng.traineddata"]               # le altre lingue si scaricano dalla pagina
OPF = """LICENSE
README.md
opf/__init__.py
opf/__main__.py
opf/_api.py
opf/_cli/__init__.py
opf/_cli/args.py
opf/_cli/common.py
opf/_cli/render.py
opf/_common/__init__.py
opf/_common/checkpoint_download.py
opf/_common/constants.py
opf/_common/env.py
opf/_common/label_space.py
opf/_common/terminal_colors.py
opf/_core/__init__.py
opf/_core/decoding.py
opf/_core/runtime.py
opf/_core/sequence_labeling.py
opf/_core/spans.py
opf/_eval/__init__.py
opf/_eval/args.py
opf/_eval/data.py
opf/_eval/metrics.py
opf/_eval/preprocess.py
opf/_eval/render.py
opf/_eval/runner.py
opf/_model/__init__.py
opf/_model/model.py
opf/_model/triton_moe.py
opf/_model/weights.py
opf/_train/__init__.py
opf/_train/args.py
opf/_train/runner.py
pyproject.toml""".splitlines()
PESI = ["config.json", "dtypes.json", "model.safetensors", "viterbi_calibration.json"]


def contenuto():
    percorsi = [(QUI / f, f) for f in FILE_PRINCIPALI]
    for f in LEGALI:
        p = QUI / "pubblico" / f
        percorsi.append((p if p.exists() else QUI / f, f))
    for sotto, elenco in (("tessdata", TESSDATA), ("privacy-filter", OPF),
                          ("modello", PESI if con_modello else [])):
        percorsi.extend((QUI / sotto / f, sotto + "/" + f) for f in elenco)
    note = QUI / "NOVITA.md"
    if note.is_file():
        percorsi.append((note, "NOVITA.md"))
    for p, relativo in percorsi:
        if p.resolve() != p or not p.is_file() or (p.stat().st_size == 0 and p.name != "__init__.py"):
            raise SystemExit(f"File mancante, vuoto o collegato: {relativo}. ZIP non creato.")
    return percorsi


def main():
    destinazione = cartella / nome
    files = contenuto()
    versione = QUI / ".versione-github"
    if versione.is_file() and versione.resolve() == versione:
        rev = versione.read_bytes()
        if re.fullmatch(rb"[0-9a-f]{40}[\r\n]*", rev):
            files.append((versione, ".versione-github"))
    totale = 0
    with tempfile.TemporaryDirectory(dir=cartella) as area:
        tmp = Path(area) / "in_preparazione.zip"
        with zipfile.ZipFile(tmp, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p, relativo in files:
                metodo = zipfile.ZIP_STORED if p.suffix == ".safetensors" else zipfile.ZIP_DEFLATED
                z.write(p, "Anonimizzatore/" + relativo, compress_type=metodo)
                totale += p.stat().st_size
        with zipfile.ZipFile(tmp) as z:
            if z.namelist() != ["Anonimizzatore/" + f for _, f in files] or z.testzip() is not None:
                raise SystemExit("Verifica dello ZIP fallita.")
        n = 2
        while True:
            try:
                # Su Windows rename fallisce se il nome esiste già.
                if sys.platform == "win32":
                    tmp.rename(destinazione)
                else:
                    os.link(tmp, destinazione)
                break
            except FileExistsError:
                destinazione = cartella / nome.replace(".zip", f"_{n}.zip")
                n += 1
    print(f"\n  Creato: {destinazione}")
    print(f"  Dimensione: {destinazione.stat().st_size / 1e6:.1f} MB (file originali {totale / 1e6:.1f} MB)")
    print("  Sul nuovo PC: estrai lo zip e fai doppio clic su AVVIA.bat"
          + ("" if con_modello else " (la prima volta riscarica il modello, serve internet)."))


if __name__ == "__main__":
    main()
