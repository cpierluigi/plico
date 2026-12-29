@echo off
chcp 65001 >nul
title Plico - installazione
echo.
echo  Scarico e installo (o aggiorno) Plico da GitHub.
echo  Va nella cartella %USERPROFILE%\Plico; le tue liste e il modello restano.
echo  La prima volta servono internet e pochi minuti.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/cpierluigi/plico/main/installa.ps1 | iex"
if errorlevel 1 (
  echo.
  echo  Qualcosa non e' andato: controlla la connessione a internet e riprova.
)
echo.
pause
