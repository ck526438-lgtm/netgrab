@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo [ERREUR] Python 3.12 est introuvable.
    echo Installe-le depuis https://www.python.org/downloads/ puis relance ce script.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creation de l'environnement Python...
    py -3.12 -m venv .venv
    if errorlevel 1 goto :fail
)

echo Installation des dependances...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto :fail

echo Preparation de l'icone et de FFmpeg...
".venv\Scripts\python.exe" make_assets.py
if errorlevel 1 goto :fail

echo Compilation de NetGrab (patiente quelques minutes)...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean netgrab.spec
if errorlevel 1 goto :fail

echo Creation de l'archive ZIP...
if exist "dist\NetGrab-Windows.zip" del "dist\NetGrab-Windows.zip"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'dist\NetGrab\*' -DestinationPath 'dist\NetGrab-Windows.zip'"
if errorlevel 1 goto :fail

echo.
echo ============================================
echo   Termine !
echo   Dossier : dist\NetGrab\NetGrab.exe
echo   Archive : dist\NetGrab-Windows.zip
echo ============================================
pause
exit /b 0

:fail
echo.
echo [ERREUR] La compilation a echoue. Lis le message ci-dessus.
pause
exit /b 1
