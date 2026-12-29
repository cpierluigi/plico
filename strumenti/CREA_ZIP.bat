@echo off
chcp 65001 >nul
pushd "%~dp0.."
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
if exist "%~dp0..\python\python.exe" set "PYZ=%~dp0..\python\python.exe"
if errorlevel 2 ("%PYZ%" crea_zip.py con_modello) else ("%PYZ%" crea_zip.py)
pause
popd
