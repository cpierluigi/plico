"""Scrive INSTALLA.bat, AVVIA.bat e LEGGIMI.txt della versione personale (CRLF)."""
from pathlib import Path
QUI = Path(__file__).resolve().parent

COMUNE = r'''@echo off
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
'''

INSTALLA = COMUNE + r'''if defined ANON_PORTATILE echo  Questa e' la versione portatile: non serve installare niente, apri AVVIA.bat. & pause & popd & exit /b 0
echo.
echo  === Installazione Plico - Editor PDF ===
echo  Servono Python (se manca lo installo io) e internet, solo questa volta (pochi minuti).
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
rem L'intelligenza artificiale di Anonimizza (oltre 3 GB) non si mette qui: la installa la sua pagina, a chi serve (motore_ia.py)
echo  [1/3] Lettori di PDF e Word...
"%PY%" -m pip install pymupdf==2.3 python-docx pillow --quiet || goto errore
echo  [2/3] Lettore delle scansioni...
"%PY%" -m pip install rapidocr==3.10.1 onnxruntime opencv-python-headless --quiet || echo  Il lettore nuovo delle scansioni non si e' installato: uso quello di riserva.
echo  [3/3] Firme digitali e PDF/A...
"%PY%" -m pip install asn1crypto cryptography fonttools --quiet || echo  Le librerie per le firme digitali e il PDF/A non si sono installate: ci riprovo al prossimo avvio.
echo.
echo  Tutto pronto. Da ora usa AVVIA.bat (funziona anche senza internet).
echo  Per anonimizzare i documenti serve l'intelligenza artificiale: si installa dalla pagina Anonimizza.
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
'''

AVVIA = COMUNE + r'''title Plico - Editor PDF: avvio...
if not exist "%PY%" (
  echo  Su questo PC manca l'installazione: parte INSTALLA.bat ^(una volta sola^).
  call "%~dp0INSTALLA.bat" || (popd & exit /b 1)
)
rem PyMuPDF: la versione provata (se manca o e' un'altra, la sistemo; se non c'e' internet si continua con quella che c'e')
"%PY%" -c "import pymupdf, docx; assert pymupdf.VersionBind == '2.3'" >nul 2>nul || (
  echo  Aggiorno la libreria dei PDF alla versione provata ^(una volta sola^)...
  "%PY%" -m pip install pymupdf==2.3 python-docx --quiet
)
rem Pillow serve alla compressione in JPEG 2000 (se manca si comprime lo stesso, ma meno): la aggiungo una volta sola
"%PY%" -c "import PIL" >nul 2>nul || (
  echo  Aggiungo la libreria per comprimere meglio le immagini ^(una volta sola^)...
  "%PY%" -m pip install pillow --quiet
)
rem Lettore delle scansioni (PP-OCRv6): se manca si usa Tesseract, meno preciso. Senza internet si riprova la volta dopo
"%PY%" -c "import importlib.metadata as m, importlib.util as u; assert m.version('rapidocr') == '3.10.1' and u.find_spec('onnxruntime') and u.find_spec('cv2')" >nul 2>nul || (
  echo  Installo il lettore nuovo delle scansioni ^(circa 80 MB, una volta sola^)...
  "%PY%" -m pip install rapidocr==3.10.1 onnxruntime opencv-python-headless --quiet
)
rem Per controllare le firme digitali in Leggi e per i caratteri dei PDF/A (se manca, il resto funziona lo stesso)
"%PY%" -c "import importlib.util as u; assert all(map(u.find_spec, ('asn1crypto', 'cryptography', 'fontTools')))" >nul 2>nul || (
  echo  Aggiungo le librerie per le firme digitali e il PDF/A ^(una volta sola^)...
  "%PY%" -m pip install asn1crypto cryptography fonttools --quiet
)
rem Se il programma e' sul NAS, il modello letto dalla rete e' lento (oltre 2 minuti):
rem lo copio su questo PC (solo la prima volta o se e' cambiato) e lo uso da qui.
set "CARTELLA=%~dp0"
if "%CARTELLA:~0,2%"=="\\" if exist "modello\config.json" (
  echo  Controllo la copia locale del modello ^(la prima volta la crea: circa 2,8 GB^)...
  robocopy "modello" "%ANON_DATI%\modello" /E /NFL /NDL /NJH /NJS /NP >nul
  if exist "%ANON_DATI%\modello\config.json" set "ANONIMIZZATORE_MODELLO=%ANON_DATI%\modello"
)
'''

# AVVIA: senza finestra (pythonw). Il percorso completo (anche \\NAS\...) perche' popd toglie l'unita' temporanea.
AVVIA_SENZA = AVVIA + r'''set "PYW=%PY:~0,-4%w.exe"
if not exist "%PYW%" set "PYW=%PY%"
start "" /D "%CARTELLA%" "%PYW%" "%CARTELLA%app.py"
popd
exit /b 0
'''

# Per i problemi: stessa cosa ma con la finestra nera, che mostra i messaggi e gli errori
AVVIA_CON_FINESTRA = AVVIA + r'''echo  Versione con finestra (per vedere gli errori). Per chiudere: chiudi questa finestra.
rem una riga sola: cosi' questo file si puo' sostituire durante un aggiornamento
"%PY%" "%CARTELLA%app.py" & pause & popd & exit /b
'''
AVVIA = AVVIA_SENZA

AGGIORNA = COMUNE + r'''title Aggiornamenti Plico - Editor PDF
if not exist "%PY%" (echo  Su questo PC manca l'installazione: lancia prima AVVIA.bat. & pause & popd & exit /b 1)
rem una riga sola: cosi' questo file si puo' sostituire mentre lavora
"%PY%" -B aggiorna.py & pause & popd & exit /b
'''

CREA_ZIP = r'''@echo off
chcp 65001 >nul
pushd "%~dp0"
echo.
echo  Crea uno zip con il minimo indispensabile per spostare il programma.
echo.
echo   1 = SENZA modello: circa 20 MB. Sul nuovo PC, se serve, si installa da Anonimizza.
echo   2 = CON modello: circa 2,7 GB. Da Anonimizza si scarica solo il motore (circa 200 MB).
echo.
choice /c 12 /n /m "  Scegli 1 o 2: "
set "PYZ=python"
for %%D in (Anonimizzatore_dati Plico_dati) do if exist "%USERPROFILE%\%%D\venv\Scripts\python.exe" set "PYZ=%USERPROFILE%\%%D\venv\Scripts\python.exe"
if exist "%LOCALAPPDATA%\Anonimizzatore_personale\venv\Scripts\python.exe" set "PYZ=%LOCALAPPDATA%\Anonimizzatore_personale\venv\Scripts\python.exe"
if exist "%~dp0python\python.exe" set "PYZ=%~dp0python\python.exe"
if errorlevel 2 ("%PYZ%" crea_zip.py con_modello) else ("%PYZ%" crea_zip.py)
pause
popd
'''

PROVA_TUTTO = r'''@echo off
chcp 65001 >nul
pushd "%~dp0.."
cls
if not defined ANON_VENV for %%D in (Anonimizzatore_dati Plico_dati) do if exist "%USERPROFILE%\%%D\venv\Scripts\python.exe" set "ANON_VENV=%USERPROFILE%\%%D\venv"
if not defined ANON_VENV set "ANON_VENV=%LOCALAPPDATA%\Anonimizzatore_personale\venv"
title Prova tutto Plico
echo.
echo  Provo tutto il programma con documenti inventati: circa un minuto.
echo.
"%ANON_VENV%\Scripts\python.exe" -B test\prova_tutto.py
echo.
if not "%1"=="senza_pausa" pause
popd
'''

LEGGIMI = """PLICO - EDITOR PDF (copia del prof, fuori dal corso)

Doppio clic su AVVIA.bat. Si apre il browser su http://127.0.0.1:8771
(la prima volta su un PC nuovo parte da solo INSTALLA.bat: serve internet una volta).
Al primo avvio compare l'icona «Plico - Editor PDF» (il procione) sul Desktop e nel menu Start: da li' in poi
basta quella, senza entrare in questa cartella. Se la cancelli non torna da sola: la rimetti dal logo, in «Informazioni».
Il programma lavora senza finestre aperte. Per spegnerlo: pulsante «⏻ Chiudi il programma»
in alto a destra in ogni pagina. Il logo in alto a sinistra apre il menu con informazioni, novita',
guida e aggiornamenti. Se lo riapri mentre e' acceso, si apre solo il browser.
Se qualcosa non va: nella cartella «strumenti», AVVIA_CON_FINESTRA.bat mostra i messaggi e gli errori
(che finiscono comunque anche in %LOCALAPPDATA%\\Anonimizzatore_personale\\registro.txt;
con il Python del Microsoft Store tutto questo sta invece in Plico_dati, nella cartella utente).

PAGINA INIZIALE. Si apre con Plico, e ci torni con la casetta in alto:
   - «Che cosa vuoi fare?»: scrivi una parola («timbro», «password», «word», «unire»…) e premi Invio:
     Plico ti porta fino al comando. Ctrl+K mette il cursore li';
   - trascina uno o piu' file (PDF, .p7m, Word, testi, foto) e scegli che cosa farne: il file viene con te.
     Lo portano con se' anche le voci del menu in alto e quelle dell'elenco «Tutte le funzioni»;
   - a destra trovi gli ultimi PDF aperti da qui o in Leggi, e i lavori lasciati a meta'. La × ne toglie uno;
     «Svuota» cancella i recenti e, se vuoi, le copie temporanee dei lavori. I tuoi PDF restano dove sono.
MENU IN ALTO: Leggi, Modifica, Pagine e Moduli si aprono subito; in «Strumenti» ci sono Anonimizza,
Dati nascosti, Comprimi, Sblocca e Immagini.

STRUMENTI, tutto su questo PC: nessun file va su internet. Fa eccezione l'assistente di Leggi,
solo se lo colleghi tu a un servizio e solo quando gli chiedi qualcosa:

1) 🕵️ ANONIMIZZA (http://127.0.0.1:8771/anonimizza)
   - la prima volta la pagina ti propone di installare l'intelligenza artificiale (circa 3 GB da scaricare, 4 sul disco).
     Serve solo qui, per questo non arriva con Plico. Intanto puoi usare il resto; se la interrompi, riprende da dov'era.
     Con «Elimina» la togli e recuperi lo spazio;
   - trascina un PDF (anche scansionato), un Word .docx o un .txt, oppure incolla un testo;
   - controlla l'elenco dei dati trovati: togli la spunta agli errori, aggiungi cio' che manca;
     con ⭐ e 🚫 li metti nelle liste «copri sempre» / «non coprire mai» (file liste_personali.json);
   - scegli pseudonimi («Persona A»...) o segnaposto ([PERSONA]);
     per i PDF: testo sostituito oppure riquadro nero;
   - Anteprima, poi «Crea e scarica»: il file va nella cartella Download.
   I dati vengono TOLTI davvero dal file (anche dai pixel delle scansioni).
   Rileggi sempre il file prima di condividerlo.

2) 🗜️ COMPRIMI PDF (http://127.0.0.1:8771/comprimi)
   - Senza perdita / Qualita' alta (consigliata) / Equilibrata / Massima;
   - riduce soprattutto le immagini; il testo resta testo, nitido e copiabile;
   - se il PDF e' gia' compresso al massimo, ti restituisce l'originale;
   - puoi scegliere PIU' PDF insieme: le copie vanno in una cartella nuova. Se uno non va, gli altri si fanno;
   - «Password»: le copie si aprono solo con quella. «Non comprimere» mette solo la password.

   Nell'anteprima dei PDF: «✏️ Copri una zona a mano» per firme, timbri e foto
   (trascini un rettangolo; quante zone vuoi; ognuna con la sua ✕).

3) 📑 PAGINE (http://127.0.0.1:8771/pagine)
   - trascina piu' PDF e foto: compaiono le miniature di tutte le pagine;
   - trascina le miniature per cambiare l'ordine, ↻ per girarle, ✕ per toglierle,
     «Tieni solo le pagine» (es. 3-5) per estrarne alcune, «Annulla» se sbagli;
   - «Salva tutto in un unico PDF» oppure «Dividi: un PDF per ogni pagina» (zip).

4) 🧹 DATI NASCOSTI (http://127.0.0.1:8771/pulisci)
   - per PDF e Word (.docx): mostra autore, programma, commenti, revisioni non accettate
     (anche il testo cancellato che resta dentro!), allegati, script;
   - «Togli tutto» scarica una copia pulita (nome_pulito.pdf/.docx) e la ricontrolla.
     Le revisioni vengono accettate. L'originale non si tocca.

5) 🖼️ IMMAGINI (http://127.0.0.1:8771/immagini)
   - FOTO -> PDF: trova da solo i 4 angoli del foglio e lo raddrizza; se sbaglia, sposti
     i pallini. «Effetto scanner»: sfondo bianco e scritta nera, anche con le ombre;
   - PDF -> IMMAGINI: ogni pagina diventa un JPG o PNG (zip se sono piu' pagine).
   Le foto .HEIC dell'iPhone vanno prima salvate come JPG.

6) 🔄 AGGIORNAMENTI (clic sul logo in alto, poi «Aggiornamenti»)
   - «Controlla adesso» cerca versioni nuove del programma e dei componenti
     (nessun documento esce dal PC). Quando esce una versione nuova Plico ti avvisa: una volta al giorno
     chiede a GitHub solo il numero dell'ultima versione; se non vuoi, togli la spunta «Avvisami»;
   - «Aggiorna tutto» le installa: il programma si chiude, salva una copia dei file che
     cambiano (_vecchio_<data>), si riapre e controlla di funzionare. Se qualcosa va storto
     rimette la versione di prima. Resta solo l'ultima copia _vecchio_, che poi puoi
     eliminare da questa stessa pagina. Liste, lingue e modello restano;
   - strumenti\\AGGIORNA.bat fa la stessa cosa dalla finestra nera;
   - PyMuPDF e' tenuta alla 2.3, l'ultima provata a fondo. Le 2.x hanno un difetto che fa
     scivolare il testo dopo le cancellazioni: il programma lo corregge da solo (spezza_testo.py).
     Le versioni nuove vanno provate prima di usarle.

7) 📝 MODULI (http://127.0.0.1:8771/moduli)
   - trascina un PDF: il programma trova da solo righe, puntini, caselle e celle delle tabelle
     e ci mette i campi da compilare (puoi spostarli, allargarli, toglierli, aggiungerne);
   - per ogni campo scegli carattere (Helvetica, Times, Courier), grassetto/corsivo, dimensione,
     colore e allineamento;
   - ¶ PARAGRAFO: piu' righe con l'INTERLINEA che vuoi (singola, 1,5, doppia o in punti);
     chi compila scrive e il testo va a capo da solo sulla riga sotto (nei lettori PDF con
     gli script; nel browser le righe si compilano una per una);
   - FORMATI: numero, euro, percentuale, CAP, telefono, data. CALCOLI: somma, media, prodotto,
     differenza, minimo e massimo dei campi che scegli; il risultato si aggiorna da solo;
   - AIUTO (la scritta che compare passando sul campo), SOLA LETTURA, e «Ripeti su altre pagine»:
     si scrive una volta e il campo si riempie dappertutto;
   - ✍ FIRMA: la disegni a mano o carichi una o piu' immagini, lo sfondo della foto si toglie da solo, sposti e
     ridimensioni. Oppure un campo vuoto: chi compila clicca e mette la sua immagine (serve un
     lettore PDF completo, nel browser puo' non funzionare) o la firma digitale;
   - «Crea il modulo PDF» scarica nome_compilabile.pdf. L'originale non si tocca.

   UN PDF PER OGNI ALUNNO (attestati, autorizzazioni...)
   1. apri l'attestato in Moduli e premi «Da elenco»;
   2. scegli l'Excel (.xlsx) o il CSV con i nomi;
   3. con «Metti sul foglio» aggiungi i campi che mancano: si chiude la finestra, trascini il campo
      al suo posto e scegli carattere, dimensione e colore a destra;
   4. riapri «Da elenco», controlla con «Anteprima» o «Vedi», togli la spunta a chi non serve;
   5. «Crea»: un PDF per ogni nome in una cartella nuova (in Download, sul Desktop o in Documenti),
      oppure gli stessi PDF in uno ZIP, oppure un solo PDF con tutti, da stampare.
   Meglio l'Excel del CSV: il CSV di Excel perde le lettere straniere (come s, l, d con i segni).

8) ✏️ MODIFICA (http://127.0.0.1:8771/modifica)
   - PDF NUOVO: parti da una pagina bianca oppure da una o piu' immagini (anche trascinandole sulla pagina);
   - PARAGRAFI: clicca e scrivi, il testo va a capo da solo. Seleziona alcune parole per cambiare solo
     quelle (grassetto, colore, misura). Il pallino in basso a destra cambia la larghezza. Per correggere
     una riga sola: tasto destro, «Modifica solo questa riga»;
   - clicca una riga del PDF per riscriverla, trascinala per spostarla; le immagini del PDF si
     spostano, si ridimensionano e si tolgono. Quello che togli sparisce davvero dal file;
   - CARATTERI E COLORI ORIGINALI: a destra vedi quelli del PDF. Se un carattere manca su questo PC
     te lo dice col suo nome; «Cerca» lo cerca su Internet. Dopo averlo installato riapri il PDF.
     Di ogni scritta vedi il codice del colore, da copiare o cambiare, e i valori da stampa (CMYK, Pantone):
     se il colore non lo tocchi, nel file salvato restano gli stessi;
   - aggiungi testo, LOGO o immagini (sfondo trasparente se vuoi), FILIGRANA (testo o immagine),
     numeri di pagina, evidenziature, riquadri; anche su tutte le pagine insieme;
   - PENNA: disegni a mano libera; a destra scegli colore e spessore. Esc per smettere;
   - ✍ FIRMA: la disegni col mouse, col dito o con la penna, oppure carichi la foto della tua firma
     (lo sfondo si toglie da solo). Poi clicchi sul foglio
     dove la vuoi e la ridimensioni. E' un'immagine, non una firma digitale con certificato;
   - PAGINE: «Pagine» mostra le miniature. Trascinale per cambiare l'ordine (Ctrl o Maiusc per
     sceglierne piu' di una), Canc le elimina, Ctrl + Z le rimette;
   - ESTRAI: salva solo le pagine che vuoi («2, 4-6») in un PDF, o uno per pagina in uno zip;
   - RITAGLIA: trascina i bordi o scrivi i millimetri, per una pagina o per tutte. Quello che resta
     fuori viene tolto davvero dal file, non solo nascosto;
   - ESPORTA in WORD (testo, immagini e tabelle da riscrivere) o in EXCEL (tabelle in celle, numeri
     veri) o come TESTO semplice (.txt). Le scansioni si leggono con l'OCR: ricontrolla il testo. Nelle scansioni colori e
     immagini non passano; nei PDF complicati l'impaginazione puo' chiedere un ritocco;
   - SELEZIONA qualsiasi cosa: clicca una linea, un disegno o un'immagine, oppure trascina un riquadro
     da un punto vuoto. Verso destra prende quello che sta tutto dentro, verso sinistra anche quello
     che tocca. Maiusc aggiunge o toglie, Ctrl + A sceglie tutto, Canc elimina.
     Trascina quello che hai scelto, o usa le frecce, per spostarlo. Con il pulsante
     «Seleziona» prendi anche gli sfondi e le scansioni a tutta pagina;
   - TAGLIA, COPIA, INCOLLA (Ctrl + X, C, V): uno o piu' oggetti, nella stessa pagina, in un'altra o in un
     altro PDF aperto in Plico. In Word le scritte arrivano come testo, disegni e immagini come figura.
     Testi e immagini copiati da altri programmi si incollano nel PDF. Per avere solo le parole di un
     gruppo: tasto destro, «Copia solo il testo». Note e link non si copiano;
   - INGRANDISCI, RUOTA, DUPLICA: con uno o piu' oggetti scelti, il pallino nell'angolo cambia la misura
     e quello in alto il giro (Maiusc: di 15 in 15 gradi). A destra e col tasto destro trovi anche
     «Davanti», «Dietro», «Spazi uguali» e, per le foto, «Sostituisci l'immagine». Note e link non si ruotano;
   - DOPO AVER SALVATO quello che hai aggiunto si puo' ancora cambiare: riapri il PDF e cliccaci sopra.
     Non vale per le filigrane con un'immagine, per le pagine ritagliate e per i PDF firmati. Per rendere tutto
     definitivo passa il PDF da «Dati nascosti»;
   - CERCA (Ctrl + F): trova una parola in tutto il documento, senza badare a maiuscole e accenti.
     Con «Sostituisci» (Ctrl + H) la cambi, una alla volta o tutte insieme;
   - LEGGI IL TESTO: nelle scansioni riconosce le parole e te le mostra in risalto. Trascina sopra
     per sceglierle: poi le copi, le cerchi nel PDF o su Google (escono dal PC solo le parole scelte).
     Il foglio resta uguale. Ci vogliono circa 5 secondi a pagina;
   - ALTRO: qui trovi penna, forme, link, timbri, QR code, ritaglio, estrai, numeri di pagina, filigrana e password;
   - TASTO DESTRO sul foglio, su un oggetto o su una miniatura: i comandi adatti a quel punto
     (c'e' anche in «Leggi», in «Moduli» e in «Pagine»);
   - Ctrl + S salva il PDF, Ctrl + P lo stampa con le modifiche fatte;
   - PAGINE: con i pulsanti sopra le miniature, o col tasto destro, aggiungi una pagina bianca o le pagine
     di un altro PDF, giri, duplichi, tagli, copi e incolli le pagine. Quelle girate tengono dentro le modifiche già fatte;
   - In «Altro»: riquadri, ellissi, linee e frecce (Maiusc le tiene dritte). «Evidenzia»: sottolinea, barra e note;
   - «Link»: trascina sopra una scritta e scegli il sito, l'email o la pagina che si apre. Quelli che ci
     sono gia' si cambiano o si tolgono col tasto destro;
   - In «Altro» ci sono anche «Password» e «Titolo e autore». Una password dimenticata non si recupera;
   - se un paragrafo si allunga, quello che c'e' sotto scende da solo (a destra c'e' la spunta per
     spegnerlo). Non passa alla pagina dopo: se non ci sta piu', il programma te lo dice;
   - LIMITI: nelle tabelle le righe non si allargano da sole. Nelle scansioni il testo e' una foto:
     usa «Cancella» e poi «Testo».
   - «Esporta»: Word, Excel, PowerPoint (una diapositiva per pagina, da ritoccare), immagini JPG o PNG,
     pagina web e testo semplice, sempre con le modifiche fatte fin li';
   - «Esporta», PDF/A: la copia da conservare o da mandare agli uffici che la chiedono (PDF/A-2b).
     Le pagine che non si possono convertire diventano immagini, e il programma ti dice quali. Moduli
     compilati e annotazioni diventano fissi; una firma digitale non vale piu' sulla copia: tieni
     anche l'originale. Se serve la garanzia ufficiale, controlla il file con veraPDF, che e' gratuito;
   - «Altro», LETTURA COMODA: testo, immagini e tabelle in una colonna, con lettere e carta a scelta;
   - «Altro», CONFRONTA PRIMA E DOPO: trascini una linea sulla pagina e vedi che cosa e' cambiato;
   - «Salva PDF» scarica nome_modificato.pdf. L'originale non si tocca.

9) 🔓 SBLOCCA (http://127.0.0.1:8771/sblocca)
   - trascina uno o piu' PDF: ottieni una copia senza password, nome_senza_password.pdf;
   - se il PDF si apre da solo ma non lascia stampare, copiare o modificare, i blocchi si tolgono
     subito, senza chiederti niente;
   - se serve una password per aprirlo DEVI CONOSCERLA: il programma non la cerca. Non viene salvata;
   - una firma digitale nella copia non e' piu' valida: conserva l'originale;
   - usalo solo con documenti tuoi o che hai il diritto di modificare.
   I PDF con password si aprono anche negli altri strumenti: la password ti viene chiesta li'.

10) 📖 LEGGI (http://127.0.0.1:8771/leggi)
   - trascina un PDF: le pagine scorrono una sotto l'altra. L'originale non viene mai cambiato;
   - in alto: numero di pagina, ingrandimento (anche Ctrl e la rotella), ricerca in tutto il documento
     (Ctrl+F, poi Invio per la parola dopo), segnalibro, stampa (Ctrl+P), schermo intero;
   - il primo pulsante a sinistra apre miniature, indice, segnalibri e parole trovate;
   - trascina sulle parole per selezionarle, poi Ctrl+C per copiarle. I link funzionano, e dopo un salto
     c'e' «Torna a pagina…»;
   - «Vista»: due pagine affiancate o come un libro, carta seppia o scura, pagine girate, lettura comoda,
     informazioni sul PDF;
   - «Leggi le scansioni»: riconosce il testo delle pagine fotografate, per cercarlo e copiarlo;
   - MODULI DA COMPILARE: se il PDF ha dei campi compare «Compila»: si risponde a un campo alla volta (Invio
     passa al successivo), i totali si aggiornano, alla fine vedi che cosa manca e salvi nome_compilato.pdf,
     se vuoi con le risposte bloccate;
   - CONTROLLA IL PDF (menu «Vista» o tasto destro): «Accessibilita'» dice se il documento si legge bene
     con una sintesi vocale e salva una copia con titolo, lingua, descrizioni delle figure e nomi dei campi;
     «Tipografia» guarda abbondanza, caratteri, foto, colori e linee sottili prima della stampa. Sono aiuti
     pratici, non certificazioni: per una tipografia vale sempre quello che chiede lei;
   - FIRME DIGITALI: se il PDF e' firmato lo dice in alto, e il pulsante «Firme» mostra a nome di chi,
     quando, chi ha rilasciato il certificato e se il documento e' cambiato dopo la firma.
     «Verifica identita'», solo quando lo premi, usa internet: controlla negli elenchi ufficiali europei
     che il certificato venga da un gestore autorizzato e chiede al gestore se e' stato revocato. Il PDF
     non esce dal PC; il gestore vede solo che qualcuno controlla quel certificato. Se il certificato e'
     scaduto e manca la marca temporale, lo dice: la data della firma non e' sicura.
     Per un controllo con valore legale usa il programma di un gestore accreditato;
   - ASSISTENTE: riassume il PDF, elenca date e importi, lo spiega in parole semplici e risponde alle
     domande, con le pagine da cui viene ogni informazione (clicca il numero per andarci). Serve una tua
     chiave di Google Gemini, OpenRouter o FreeLLM (o di un altro servizio compatibile con OpenAI, anche
     sul tuo PC): si incolla una volta nel menu del logo, voce «Assistente e chiave», resta cifrata su questo
     PC e si cancella quando vuoi. Li' si sceglie anche il modello, dall'elenco del servizio o scrivendone il nome. ATTENZIONE: quando gli chiedi qualcosa, il testo delle pagine scelte
     va a quel servizio, che ha le sue regole e i suoi costi. Email, telefoni, codici fiscali, IBAN e carte
     riconosciuti vengono sostituiti prima di partire; NOMI E INDIRIZZI NO: per quelli usa prima Anonimizza.
     Se di un PDF hai creato la copia anonimizzata, l'assistente rifiuta l'originale e accetta solo la copia.
     Le risposte possono essere sbagliate: controllale sulle pagine;
   - FILE .P7M: sono buste firmate con dentro un documento. Trascinali come un PDF: vedi le pagine e chi ha
     firmato. «Salva senza firma» ti da' il documento originale, identico a prima della firma, anche quando
     dentro c'e' un Word o un XML; il .p7m resta com'e'. Li aprono anche gli altri strumenti, ma le copie che
     fai da li' non sono piu' firmate. Plico controlla le firme, non ne mette di nuove;
   - FILE RECENTI: riaprendo un PDF riparti da dove eri. Si ricordano nome, pagina e segnalibri, non il
     contenuto, e solo in questo browser: «Svuota recenti» cancella l'elenco, la spunta lo spegne.
     Con Firefox il file va scelto di nuovo, poi la pagina e' quella giusta;
   - «Modifica» apre lo stesso PDF nello strumento 8.

CONTINUARE CON LO STESSO PDF IN UN ALTRO STRUMENTO
   Con un PDF aperto clicca un'altra voce del menu (per esempio da Leggi a Modifica): lo ritrovi
   aperto li', nella stessa scheda. Se hai modifiche in corso scegli «Continua con il PDF»: passano
   anche quelle. Per tenere aperti tutti e due gli strumenti c'e' «Continua in una nuova scheda».
   Quando hai finito scarica il PDF: finche' non lo scarichi la copia nuova sta solo nel programma.

SALVATAGGIO AUTOMATICO (in Modifica e Moduli)
   Finche' ci sono modifiche non salvate, il programma ne tiene una copia su questo PC, aggiornata
   ogni pochi secondi. Se si chiude la scheda, il programma o il PC, riapri lo strumento e premi
   «Riprendi». La copia e' cifrata (la legge solo il tuo utente di Windows), comprende il PDF e le
   immagini messe, firme comprese, e sparisce quando salvi il PDF, quando la elimini o dopo 7 giorni.
   Per non tenerla togli la spunta «Salvataggio automatico» nella pagina iniziale dello strumento.
   Se il programma viene riavviato con la scheda aperta, la scheda continua da dove eri.

NUMERO DI VERSIONE
   E' accanto al titolo di ogni pagina (per esempio v1.0). «Aggiornamenti» lo confronta con quello
   pubblicato.

CALCOLI E CONTROLLI NEI MODULI
   Un campo «Numero», «Euro» o «Percentuale» puo' calcolarsi da solo: somma, media, prodotto, differenza,
   il piu' piccolo, il piu' grande, oppure una FORMULA scritta da te. Scegli i campi e usa le loro lettere:
   A * B, A * (1 + 22%), (A + B) / 2. I campi vuoti in una formula valgono zero.
   «Numeri ammessi» fa accettare solo i valori da un minimo a un massimo.
   I totali partono vuoti e li calcola il lettore PDF, se ha JavaScript attivo. Per un documento
   definitivo spunta «Fissa importi e risultati nel PDF»: i valori restano scritti e bloccati.

SPOSTARE IL PROGRAMMA: strumenti\\CREA_ZIP.bat
   Crea sul Desktop uno zip con il minimo indispensabile:
   1 = senza modello (circa 20 MB, sul nuovo PC l'IA si installa da Anonimizza, se serve);
   2 = con modello (circa 2,7 GB: da Anonimizza si scarica solo il motore, circa 200 MB).
   Sul nuovo PC: estrai lo zip e fai doppio clic su AVVIA.bat.
   Lo zip e' PULITO (come la copia pubblica, con licenza e note legali): si puo' dare
   a chiunque. Le tue liste «copri sempre / non coprire mai» NON ci sono: restano qui.

VERSIONE PORTATILE (cartella «Plico portatile», circa 4 GB: chiavetta, disco esterno, PC senza diritti di amministratore)
   Ha gia' dentro Python, librerie e modello: apri AVVIA.bat e basta, anche senza internet. Non installa niente,
   non mette icone e tiene liste, copie automatiche e registro nella sua cartella (liste_personali.json e dati\\).
   I file recenti di «Leggi» restano invece nel browser del PC: su un PC non tuo togli la spunta o premi «Svuota recenti».
   Si aggiorna come le altre: logo, «Aggiornamenti» (serve internet). Per toglierla, cancella la cartella.
   Prima di staccare la chiavetta chiudi il programma con «⏻». Copiala su un disco veloce: da una chiavetta lenta
   il modello puo' metterci qualche minuto. Se il PC blocca i programmi non approvati, serve il permesso di chi lo gestisce.
   Se la dai a qualcuno, togli prima liste_personali.json e la cartella dati.

SUL NAS
   Puoi tenere questa cartella sul NAS e avviare AVVIA.bat da qualsiasi PC di casa/scuola:
   l'ambiente Python si crea su ogni PC (in %LOCALAPPDATA%\\Anonimizzatore_personale),
   il programma e il modello restano sul NAS. Quando lo carichi da Anonimizza, il modello (2,7 GB) viene letto
   dal NAS: con la rete via cavo ci mette circa mezzo minuto in piu'.
   Il programma gira sul PC che lo avvia (non sul NAS) e risponde solo a quel PC.

CARTELLE
   strumenti\\      quello che serve di rado: avvio con la finestra, aggiornamento, zip, disinstallazione
   modello\\        il modello di OpenAI Privacy Filter (2,7 GB), se hai installato l'IA da Anonimizza
   privacy-filter\\ il codice open source del filtro
   tessdata\\       lettore di riserva delle scansioni: italiano e inglese
"""


def in_strumenti(testo):
    """I .bat che si usano di rado stanno in «strumenti»: per loro la cartella del programma e' quella sopra."""
    return (testo.replace('pushd "%~dp0"', 'pushd "%~dp0.."').replace('%~dp0python', '%~dp0..\\python').replace('%~dp0dati', '%~dp0..\\dati').replace('call "%~dp0INSTALLA.bat"', 'call "%~dp0..\\INSTALLA.bat"')
            .replace('set "CARTELLA=%~dp0"', 'for %%I in ("%~dp0..") do set "CARTELLA=%%~fI\\"'))


for nome, testo in (("INSTALLA.bat", INSTALLA), ("AVVIA.bat", AVVIA), ("strumenti/AVVIA_CON_FINESTRA.bat", in_strumenti(AVVIA_CON_FINESTRA)), ("strumenti/AGGIORNA.bat", in_strumenti(AGGIORNA)),
                    ("strumenti/CREA_ZIP.bat", in_strumenti(CREA_ZIP)), ("test/PROVA_TUTTO.bat", PROVA_TUTTO), ("LEGGIMI.txt", LEGGIMI)):
    with open(QUI / nome, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(testo)
print("ok")
