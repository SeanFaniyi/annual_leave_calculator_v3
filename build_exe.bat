@echo off
rem Builds "Annual Leave Calculator.exe" in this folder.
rem It uses the config and database folders next to it, and never changes them.

cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"

if not exist "%PY%" (
    echo First time on this PC, setting up Python...
    py -m venv .venv
)
if not exist "%PY%" (
    echo Python was not found. Install it from python.org, then try again.
    pause
    exit /b 1
)

echo Installing what is needed...
"%PY%" -m pip install -q --disable-pip-version-check -r requirements.txt pyinstaller
if errorlevel 1 goto failed

echo Building. This takes a few minutes...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --log-level ERROR --name "Annual Leave Calculator" --distpath . --workpath build --specpath build --add-data "%~dp0ui\pages\tutorial\tutorial_faq.json;ui/pages/tutorial" main.py
if errorlevel 1 goto failed

echo.
echo Done. Open "Annual Leave Calculator.exe" in this folder.
pause
exit /b 0

:failed
echo.
echo BUILD FAILED. If the app is open, close it and try again.
pause
exit /b 1
