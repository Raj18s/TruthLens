@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYEXE=.venv\Scripts\python.exe"
if not exist "%PYEXE%" py -3.12 -m venv .venv
if not exist "%PYEXE%" goto fail
"%PYEXE%" -m pip install -r requirements-local.txt
if errorlevel 1 goto fail
:launch
"%PYEXE%" scripts\download_models.py
if errorlevel 1 goto fail
"%PYEXE%" launch.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo TruthLens could not start. Check the message above. Python 3.12 is required for first-time setup.
pause
exit /b 1
