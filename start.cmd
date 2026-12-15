@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Creating the PhishGuard Python environment...
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
    if errorlevel 1 goto fail
)
"%PYTHON%" -c "import sys; sys.exit(sys.version_info < (3,11))"
if errorlevel 1 (
    echo Use Python 3.11 or newer. Python 3.14 is recommended.
    goto fail
)
"%PYTHON%" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto fail
if /i "%~1"=="test" goto test
if /i "%~1"=="offline" goto offline
if /i "%~1"=="setup" exit /b 0
echo Load unpacked from "%CD%\extension"
echo Keep this window open. Press Ctrl+C to stop.
"%PYTHON%" run.py
if errorlevel 1 goto fail
exit /b 0
:test
"%PYTHON%" -m unittest discover -v
exit /b %errorlevel%
:offline
"%PYTHON%" demo.py
exit /b %errorlevel%
:fail
echo Startup failed. Read the error above. See README.md for help.
if "%~1"=="" pause
exit /b 1
