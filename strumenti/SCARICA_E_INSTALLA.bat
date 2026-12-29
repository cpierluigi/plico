@echo off
chcp 65001 >nul
title Installa Plico - Editor PDF
echo.
echo  Scarico e installo (o aggiorno) Plico - Editor PDF da GitHub.
echo  Va nella cartella %USERPROFILE%\Plico; le tue liste e il modello restano.
echo  La prima volta servono internet e pochi minuti.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/cpierluigi/plico/main/installa.ps1 | iex"
if not errorlevel 1 exit /b 0
echo.
echo  Qualcosa non e' andato: chiudi Plico se e' aperto, controlla internet e riprova.
echo.
pause
exit /b 1
