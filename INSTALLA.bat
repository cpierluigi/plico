@echo off
chcp 65001 >nul
rem pushd funziona anche se la cartella e' sul NAS (\\NAS\cartella)
pushd "%~dp0"
rem dal NAS Windows stampa un avviso sui "percorsi UNC": e' innocuo, pushd lo risolve. Pulisco lo schermo.
cls
rem L'ambiente Python sta su QUESTO PC (piu' veloce, anche se il programma e' sul NAS)
rem Con il Python del Microsoft Store sta in Plico_dati (Anonimizzatore_dati fino alla 1.12), nella cartella dell'utente (vedi INSTALLA.bat)
if not defined ANON_DATI (
  set "ANON_DATI=%LOCALAPPDATA%\Anonimizzatore_personale"
  if not exist "%LOCALAPPDATA%\Anonimizzatore_personale\venv\Scripts\python.exe" for %%D in (Anonimizzatore_dati Plico_dati) do if exist "%USERPROFILE%\%%D\venv\Scripts\python.exe" set "ANON_DATI=%USERPROFILE%\%%D"
)
if not defined ANON_VENV set "ANON_VENV=%ANON_DATI%\venv"
set "PY=%ANON_VENV%\Scripts\python.exe"
rem Versione portatile: Python e dati stanno nella cartella del programma, sul PC non resta niente
set "ANON_PORTATILE="
if exist "%~dp0python\python.exe" (
  set "ANON_PORTATILE=1"
  set "ANON_DATI=%~dp0dati"
  set "ANON_VENV=%~dp0python"
  set "PY=%~dp0python\python.exe"
)
if defined ANON_PORTATILE echo  Questa e' la versione portatile: non serve installare niente, apri AVVIA.bat. & pause & popd & exit /b 0
echo.
echo  === Installazione Plico - Editor PDF ===
echo  Servono Python (se manca lo installo io) e internet, solo questa volta (5-15 minuti).
echo.
set "PYBASE="
set "NORMALE=not"
call :prova python
call :cerca
if defined PYBASE goto python_ok
rem Il Python del Microsoft Store: Windows sposta di nascosto in un'altra cartella quello che scrive in AppData, e l'ambiente
rem non si troverebbe piu'. Ambiente e dati vanno allora nella cartella dell'utente.
set "NORMALE="
call :prova python
if defined PYBASE goto store
rem Dalla 3.15 in poi: si usa appena sono uscite le librerie che servono (PyTorch e il lettore delle scansioni)
set "PYNUOVO="
call :nuova python
call :nuova "%LOCALAPPDATA%\Programs\Python\Python315\python.exe"
call :nuova "%ProgramFiles%\Python315\python.exe"
if not defined PYBASE goto senza_python
"%PYBASE%" -c "import sys; sys.exit('WindowsApps' not in sys.base_prefix)" >nul 2>nul || goto python_ok
:store
echo  Uso il Python del Microsoft Store che c'e' gia'.
if /i not "%ANON_VENV%"=="%LOCALAPPDATA%\Anonimizzatore_personale\venv" goto python_ok
set "ANON_DATI=%USERPROFILE%\Plico_dati"
if exist "%USERPROFILE%\Anonimizzatore_dati\" set "ANON_DATI=%USERPROFILE%\Anonimizzatore_dati"
set "ANON_VENV=%ANON_DATI%\venv"
set "PY=%ANON_DATI%\venv\Scripts\python.exe"
goto python_ok
:senza_python
if defined PYNUOVO echo  Per il tuo Python PyTorch e il lettore delle scansioni non sono ancora usciti: gli affianco la versione 3.14.
if not defined PYNUOVO echo  Python non trovato: installo la versione 3.14, l'ultima che va bene con tutte le librerie...
winget install -e --id Python.Python.3.14 --source winget --scope user --silent --accept-package-agreements --accept-source-agreements 2>nul
set "NORMALE=not"
call :cerca
if defined PYBASE goto python_ok
echo  Lo scarico da python.org ^(circa 30 MB^)...
rem si installa solo se il file porta la firma di chi fa Python; solo per questo utente, senza toccare il PATH
powershell -NoProfile -ExecutionPolicy Bypass -Command "$env:PSModulePath=$PSHOME+'\Modules'; $ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $f=Join-Path $env:TEMP ('python_'+[guid]::NewGuid().ToString('N')+'.exe'); try { $b='https://www.python.org/ftp/python/'; $v=[regex]::Matches((Invoke-WebRequest $b -UseBasicParsing).Content,'3\.14\.\d+(?=/)') | ForEach-Object { [version]$_.Value } | Sort-Object -Unique -Descending; $ok=$false; foreach ($x in $v) { try { Invoke-WebRequest ($b+$x+'/python-'+$x+'-amd64.exe') -OutFile $f -UseBasicParsing; $ok=$true; break } catch {} }; if (-not $ok) { throw 'file non trovato' }; $s=Get-AuthenticodeSignature -LiteralPath $f; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'CN=Python Software Foundation') { throw 'firma non valida' }; Write-Host ('  Installo Python '+$x+'...'); $p=Start-Process $f '/quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0' -Wait -PassThru; if ($p.ExitCode) { throw ('codice '+$p.ExitCode) } } catch { Write-Host ('  Non riuscito: '+$_.Exception.Message); exit 1 } finally { Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue }"
call :cerca
if defined PYBASE goto python_ok
echo.
echo  Non sono riuscito a installare Python. Scarica la versione 3.14 da https://www.python.org/downloads/windows/
echo  installala e riapri questo file.
pause
popd
exit /b 1
:python_ok
echo  Le librerie di Plico vanno in: %ANON_VENV%
echo.
if not exist "%PY%" "%PYBASE%" -m venv "%ANON_VENV%" || goto errore_ambiente
if not exist "%PY%" goto errore_ambiente
rem Se l'ambiente esiste ma e' senza pip (installazione interrotta), lo ripara o lo rifa'
"%PY%" -m pip --version >nul 2>nul && goto pip_ok
echo  Ambiente senza pip: lo riparo...
"%PY%" -m ensurepip --upgrade >nul 2>nul
"%PY%" -m pip --version >nul 2>nul && goto pip_ok
echo  Riparazione non riuscita: ricreo l'ambiente da zero...
rmdir /s /q "%ANON_VENV%"
"%PYBASE%" -m venv "%ANON_VENV%" || goto errore_ambiente
"%PY%" -m pip --version >nul 2>nul || goto errore_ambiente
:pip_ok
"%PY%" -m pip install --upgrade pip --quiet
echo  [1/3] PyTorch (il motore dell'IA)...
"%PY%" -m pip install torch --index-url https://download.pytorch.org/whl/cpu || goto errore
echo  [2/3] OpenAI Privacy Filter...
"%PY%" -m pip install .\privacy-filter || goto errore
echo  [3/3] Lettori di PDF e Word...
"%PY%" -m pip install pymupdf==2.3 python-docx pillow || goto errore
"%PY%" -m pip install rapidocr==3.10.1 onnxruntime opencv-python-headless --quiet || echo  Il lettore nuovo delle scansioni non si e' installato: uso quello di riserva.
"%PY%" -m pip install asn1crypto cryptography fonttools --quiet || echo  Le librerie per le firme digitali e il PDF/A non si sono installate: ci riprovo al prossimo avvio.
if not exist "modello\config.json" (
  echo  Scarico il modello ^(2,7 GB^)...
  "%PY%" scarica_modello.py || goto errore
)
echo.
echo  Tutto pronto. Da ora usa AVVIA.bat (funziona anche senza internet).
pause
popd
exit /b 0
:errore
echo.
echo  Qualcosa e' andato storto: controlla internet e riprova.
pause
popd
exit /b 1
:errore_ambiente
echo.
echo  Non riesco a creare l'ambiente Python in: %ANON_VENV%
echo  Internet non c'entra. Python usato: %PYBASE%
echo  Chiudi Plico se e' aperto, controlla lo spazio sul disco e riprova.
pause
popd
exit /b 1
:cerca
for %%V in (314 313 312 311 310) do (
  call :prova "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
  call :prova "%ProgramFiles%\Python%%V\python.exe"
)
exit /b 0
:nuova
if defined PYBASE exit /b 0
"%~1" -c "import sys; sys.exit(sys.version_info < (3, 15))" >nul 2>nul || exit /b 0
echo  Controllo se ci sono le librerie per il tuo Python...
set "PYNUOVO=1"
"%~1" -m pip install --dry-run --ignore-installed --only-binary=:all: torch --index-url https://download.pytorch.org/whl/cpu >nul 2>nul || exit /b 0
"%~1" -m pip install --dry-run --ignore-installed --only-binary=:all: pymupdf==2.3 python-docx pillow rapidocr==3.10.1 onnxruntime opencv-python-headless >nul 2>nul || exit /b 0
set "PYBASE=%~1"
exit /b 0
:prova
if defined PYBASE exit /b 0
"%~1" -c "import sys; sys.exit(not ((3, 10) <= sys.version_info[:2] <= (3, 14) and 'WindowsApps' %NORMALE% in sys.base_prefix))" >nul 2>nul && set "PYBASE=%~1"
exit /b 0
