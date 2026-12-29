# Installa (o aggiorna) Plico scaricandolo da GitHub.
# Uso, in PowerShell:
#   irm https://raw.githubusercontent.com/cpierluigi/plico/main/installa.ps1 | iex
# Cartella: %USERPROFILE%\Plico (oppure quella in $env:ANONIMIZZATORE_CARTELLA).
# Se il programma c'e' gia', i file vecchi del programma vengono copiati in una cartella
# '_vecchio_<data>' e poi sostituiti; le liste personali, il modello e le lingue OCR restano.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
# Windows vecchi: GitHub accetta solo TLS 1.2
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
# Salva il riferimento esatto dello ZIP effettivamente scaricato.
# GitHub limita le richieste per rete (es. tanti PC di una scuola insieme): in quel caso scarico
# comunque l'ultima versione, senza registrarne il numero.
$rev = $null
try { $rev = (Invoke-RestMethod -Uri 'https://api.github.com/repos/cpierluigi/plico/commits/main' -UseBasicParsing -TimeoutSec 30).sha } catch {}
if ($rev -cmatch '^[0-9a-f]{40}$') { $url = "https://github.com/cpierluigi/plico/archive/$rev.zip" }
else { $rev = $null; $url = 'https://github.com/cpierluigi/plico/archive/refs/heads/main.zip' }
$dest = if ($env:ANONIMIZZATORE_CARTELLA) { $env:ANONIMIZZATORE_CARTELLA } else { Join-Path $env:USERPROFILE 'Plico' }
$tmp  = Join-Path $env:TEMP ('anonimizzatore_' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
    Write-Host "Scarico l'ultima versione di Plico..."
    $zip = Join-Path $tmp 'programma.zip'
    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
    # ZipFile invece di Expand-Archive: funziona in tutte le versioni di PowerShell
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($zip, (Join-Path $tmp "estratto"))
    $tmp2 = Join-Path $tmp "estratto"
    $src = Get-ChildItem -Path $tmp2 -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'app.py') } | Select-Object -First 1
    if (-not $src) { throw "Lo zip scaricato non contiene il programma." }
    # Fino alla 1.12 la cartella si chiamava Anonimizzatore: si rinomina, con dentro liste e modello. Se non ci si riesce si aggiorna li'.
    $prima = Join-Path $env:USERPROFILE 'Anonimizzatore'
    if (-not $env:ANONIMIZZATORE_CARTELLA -and (Test-Path (Join-Path $prima 'app.py')) -and -not (Test-Path (Join-Path $prima '.git')) -and -not (Test-Path (Join-Path $dest 'app.py'))) {
        if (Test-Path $dest) { $dest = $prima }                  # c'e' gia' una cartella Plico che non e' nostra
        else {
            $porta = if ($env:ANONIMIZZATORE_PORTA) { $env:ANONIMIZZATORE_PORTA } else { 8771 }
            try { Invoke-WebRequest -Uri "http://127.0.0.1:$porta/chiudi" -Method Post -UseBasicParsing -TimeoutSec 5 | Out-Null } catch {}
            for ($n = 1; $n -le 20; $n++) {
                try { Rename-Item -LiteralPath $prima -NewName 'Plico' -ErrorAction Stop; break } catch { Start-Sleep -Milliseconds 700 }
            }
            if (Test-Path (Join-Path $dest 'app.py')) { Write-Host "La cartella del programma ora si chiama $dest" }
            else { $dest = $prima; Write-Host "Non riesco a rinominare la cartella (forse e' aperta): aggiorno quella che c'e'." }
        }
    }
    $aggiorna = Test-Path (Join-Path $dest 'app.py')
    # mai dentro una cartella che c'e' gia' e contiene altro: potrebbero essere file tuoi
    if (-not $aggiorna -and (Test-Path $dest) -and (Get-ChildItem -LiteralPath $dest -Force | Select-Object -First 1)) {
        throw "La cartella $dest esiste gia' e non contiene Plico: scegli un'altra cartella (variabile ANONIMIZZATORE_CARTELLA) oppure svuotala."
    }
    if ($aggiorna) {
        # copia di TUTTO quello che verra' sostituito (file e cartelle), in una cartella col nome sempre nuovo
        $vecchio = Join-Path $dest ('_vecchio_' + (Get-Date -Format 'yyyy-MM-dd_HHmmss'))
        $n = 2; $base = $vecchio
        while (Test-Path $vecchio) { $vecchio = "$base`_$n"; $n++ }
        New-Item -ItemType Directory -Path $vecchio | Out-Null
        Get-ChildItem -Path $src.FullName -Force | Where-Object { $_.Name -ne 'tessdata' } | ForEach-Object {
            $p = Join-Path $dest $_.Name
            if (Test-Path $p) { Copy-Item -LiteralPath $p -Destination $vecchio -Recurse -Force }
        }
        Write-Host "Programma aggiornato. Copia dei file vecchi in: $vecchio"
    } else {
        New-Item -ItemType Directory -Path $dest -Force | Out-Null
        Write-Host "Programma installato in: $dest"
    }
    Copy-Item -Path (Join-Path $src.FullName '*') -Destination $dest -Recurse -Force
    $fileRev = Join-Path $dest '.versione-github'
    if ($rev) { Set-Content -LiteralPath $fileRev -Value $rev -Encoding ASCII }
    elseif (Test-Path $fileRev) { Remove-Item -LiteralPath $fileRev -Force }
    # segno che questa cartella l'ha creata l'installazione: la disinstallazione tocca solo cartelle cosi'
    Set-Content -LiteralPath (Join-Path $dest '.installato_da_anonimizzatore') -Value 'Cartella creata da installa.ps1' -Encoding ASCII
} finally {
    Remove-Item -Path $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
if ($env:ANONIMIZZATORE_NON_AVVIARE) { return }
# collegamento sul Desktop e primo avvio (la prima volta installa Python e le librerie; il modello lo mette Anonimizza, a chi serve)
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Plico - Editor PDF.lnk'))
$lnk.TargetPath = Join-Path $dest 'AVVIA.bat'
$lnk.WorkingDirectory = $dest
$lnk.IconLocation = (Join-Path $dest 'icona.ico') + ',0'
$lnk.WindowStyle = 7
$lnk.Save()
# icona col nome di prima (fino alla 1.11): si toglie solo se portava a questa installazione
foreach ($dove in 'Desktop', 'Programs') {
    $vecchia = Join-Path ([Environment]::GetFolderPath($dove)) 'Anonimizzatore.lnk'
    if ((Test-Path -LiteralPath $vecchia) -and $ws.CreateShortcut($vecchia).TargetPath -in $lnk.TargetPath, (Join-Path $prima 'AVVIA.bat')) { Remove-Item -LiteralPath $vecchia -Force }
}
Write-Host "Avvio il programma (icona 'Plico - Editor PDF' sul Desktop)..."
Start-Process -FilePath (Join-Path $dest 'AVVIA.bat') -WorkingDirectory $dest
