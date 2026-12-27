@echo off
chcp 65001 >nul
rem pushd funziona anche se la cartella e' sul NAS (\\NAS\cartella)
pushd "%~dp0.."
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
if exist "%~dp0..\python\python.exe" (
  set "ANON_PORTATILE=1"
  set "ANON_DATI=%~dp0..\dati"
  set "ANON_VENV=%~dp0..\python"
  set "PY=%~dp0..\python\python.exe"
)
title Aggiornamenti Plico - Editor PDF
if not exist "%PY%" (echo  Su questo PC manca l'installazione: lancia prima AVVIA.bat. & pause & popd & exit /b 1)
rem una riga sola: cosi' questo file si puo' sostituire mentre lavora
"%PY%" -B aggiorna.py & pause & popd & exit /b
