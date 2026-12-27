@echo off
chcp 65001 >nul
title Plico - disinstallazione
rem Toglie il programma che sta nella cartella sopra questa, l'ambiente Python, il modello e l'icona sul Desktop e nel menu Start.
rem Prima di cancellare mostra l'elenco e chiede di scrivere SI.
for %%I in ("%~dp0..") do set "ANONIMIZZATORE_CARTELLA=%%~fI"
set "COPIA=%TEMP%\anonimizzatore_disinstalla.ps1"
if exist "%~dp0..\disinstalla.ps1" (copy /y "%~dp0..\disinstalla.ps1" "%COPIA%" >nul) else (
  powershell -NoProfile -Command "irm https://raw.githubusercontent.com/cpierluigi/anonimizzatore/main/disinstalla.ps1 -OutFile '%COPIA%'"
)
cd /d "%USERPROFILE%"
rem (goto) chiude subito questo file .bat: cosi' la sua cartella si puo' cancellare
(goto) 2>nul & powershell -NoProfile -ExecutionPolicy Bypass -File "%COPIA%" & del "%COPIA%" 2>nul & pause
