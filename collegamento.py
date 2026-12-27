"""Icona «Plico - Editor PDF» sul Desktop e nel menu Start, con il disegno del programma (icona.ico).

Si crea una volta sola per ogni cartella del programma: se chi lo usa la cancella, non torna.
Un collegamento con lo stesso nome che porta a un'altra copia del programma ancora al suo posto non si tocca.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

import cartella_dati

QUI = Path(__file__).resolve().parent
NOME = "Plico - Editor PDF.lnk"
NOME_VECCHIO = "Anonimizzatore.lnk"          # fino alla 1.11: se porta a questa cartella si sostituisce
# i percorsi passano nell'ambiente: cosi' accenti, spazi e apostrofi non danno problemi
COMANDO = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ws = New-Object -ComObject WScript.Shell
foreach ($dove in 'Desktop', 'Programs') {
    $base = if ($env:ANON_PROVA) { Join-Path $env:ANON_PROVA $dove } else { [Environment]::GetFolderPath($dove) }
    if ([string]::IsNullOrWhiteSpace($base) -or -not (Test-Path -LiteralPath $base)) { continue }
    $prima = Join-Path $base $env:ANON_NOME_VECCHIO
    $vecchia = (Test-Path -LiteralPath $prima) -and $ws.CreateShortcut($prima).TargetPath -eq $env:ANON_AVVIA
    if ($env:ANON_RINOMINA -and -not $vecchia) { continue }
    $c = $ws.CreateShortcut((Join-Path $base $env:ANON_NOME))
    if (-not $env:ANON_FORZA -and $c.TargetPath -and $c.TargetPath -ne $env:ANON_AVVIA -and (Test-Path -LiteralPath $c.TargetPath)) { continue }
    $c.TargetPath = $env:ANON_AVVIA
    $c.WorkingDirectory = $env:ANON_CARTELLA
    $c.IconLocation = $env:ANON_ICONA + ',0'
    $c.Description = 'Plico - Editor PDF: PDF e Word, tutto su questo PC'
    $c.WindowStyle = 7
    $c.Save()
    if ($vecchia) { Remove-Item -LiteralPath $prima -Force }
    $dove
}
"""


def crea(forza=False):
    """Restituisce dove l'ha messa; [] se l'aveva gia' fatto (forza = lo chiede l'utente dal menu: si rimette sempre). Non ferma mai il programma."""
    prova = os.environ.get("ANONIMIZZATORE_COLLEGAMENTI")          # nei test: mai il Desktop vero
    if os.name != "nt" or (os.environ.get("ANONIMIZZATORE_NO_BROWSER") == "1" and not prova):
        return []
    if os.environ.get("ANON_PORTATILE") and not forza:             # la portatile non lascia niente sul PC, se non glielo chiedi
        return []
    try:
        dati = cartella_dati.cartella()
        segno = dati / "collegamenti.json"
        try:
            fatte = json.loads(segno.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            fatte = []
        gia, nuovo = str(QUI) in fatte, f"{QUI}|{NOME}"
        if nuovo in fatte and not forza:
            return []
        dati.mkdir(parents=True, exist_ok=True)
        icona = dati / "icona.ico"                                  # copia su questo PC: si vede anche col NAS spento
        shutil.copyfile(QUI / "icona.ico", icona)
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", COMANDO], capture_output=True, timeout=60, creationflags=0x08000000,
                           env={**os.environ, "ANON_PROVA": prova or "", "ANON_FORZA": "1" if forza else "", "ANON_NOME": NOME, "ANON_NOME_VECCHIO": NOME_VECCHIO, "ANON_RINOMINA": "1" if gia and not forza else "", "ANON_AVVIA": str(QUI / "AVVIA.bat"),
                                "ANON_CARTELLA": str(QUI), "ANON_ICONA": str(icona)})
        if r.returncode:
            raise OSError(r.stderr.decode("utf-8", "replace").strip()[:300])
        segno.write_text(json.dumps(sorted({*fatte, str(QUI), nuovo}), ensure_ascii=False), encoding="utf-8")
        return r.stdout.decode("utf-8", "replace").split()
    except Exception as e:
        print(f"Icona sul Desktop non creata: {e}")
        return []
