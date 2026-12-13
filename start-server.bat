@echo off
rem Natural Type Emulator: start the server and open the web UI.
rem
rem Double-click to run. Extra arguments go to "natural-type serve", e.g.
rem   start-server.bat --port 9000
rem   start-server.bat --dry-run        (record keystrokes, type nothing)
rem
rem The access token is kept in .token next to this file (delete it to get a
rem new one), unless the NATURAL_TYPE_TOKEN environment variable is set.

setlocal
cd /d "%~dp0"
title Natural Type Emulator
set "VENV_PY=.venv\Scripts\python.exe"

if exist "%VENV_PY%" goto :check_install

echo First run: setting up the Python environment, this takes a minute...
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo Python 3.10 or newer is required: https://www.python.org/downloads/
    goto :fail
)
%PY% -m venv .venv || goto :fail

:check_install
"%VENV_PY%" -c "import natural_type" >nul 2>nul && goto :token
echo Installing Natural Type Emulator...
"%VENV_PY%" -m pip install --disable-pip-version-check --quiet -e . || goto :fail

:token
if defined NATURAL_TYPE_TOKEN goto :run
if not exist ".token" (
    "%VENV_PY%" -c "import secrets; print(secrets.token_urlsafe(16))" > ".token" || goto :fail
)
set /p NATURAL_TYPE_TOKEN=<".token"

:run
"%VENV_PY%" -m natural_type serve --open %*
if errorlevel 1 goto :fail
exit /b 0

:fail
echo.
echo Something went wrong; see the messages above.
pause
exit /b 1
