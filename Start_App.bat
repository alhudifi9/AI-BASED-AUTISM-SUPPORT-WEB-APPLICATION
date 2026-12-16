@echo off
rem ============================================================
rem  AI-Based Autism Support - start the website (double-click this file)
rem  This copy carries its own Python 3.10 and all libraries in App\runtime,
rem  so nothing needs to be installed on the computer and no internet is needed.
rem  The browser opens http://127.0.0.1:5000 automatically.
rem  Close this window (or press CTRL+C) to stop the website.
rem ============================================================
setlocal
cd /d "%~dp0App"
title Autism Support

rem Keep any Python already installed on this computer out of the way.
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"

set "PY=%~dp0App\runtime\python.exe"
if not exist "%PY%" (
    echo App\runtime\python.exe is missing. Copy the whole folder again, including App\runtime.
    pause
    exit /b 1
)
"%PY%" -s -c "import flask, sklearn, pandas" >nul 2>&1
if errorlevel 1 (
    echo The bundled Python in App\runtime could not load the libraries.
    echo Copy the whole folder again. This copy runs on 64-bit Windows 10 or 11.
    pause
    exit /b 1
)

echo.
echo Starting ... the browser opens automatically. Parent area: the Parent button, password admin
echo Close this window or press CTRL+C to stop.
"%PY%" -s app.py --open-browser
pause
exit /b 0
