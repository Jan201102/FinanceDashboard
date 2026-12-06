@echo off
rem Starts FinanceDashboard. On the first start, installs it into .venv.
setlocal
chcp 65001 >nul
cd /d "%~dp0"

if exist ".venv\.installed" goto start

echo Erster Start: FinanceDashboard wird eingerichtet. Das dauert einige Minuten.
echo.
set "PYTHON="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "PYTHON=py -3"
if not defined PYTHON python -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "PYTHON=python"
if not defined PYTHON goto no_python

if not exist ".venv\Scripts\python.exe" %PYTHON% -m venv .venv || goto failed
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -e . || goto failed
echo.>".venv\.installed"

:start
start "" ".venv\Scripts\pythonw.exe" -m finance_dashboard
exit /b 0

:no_python
echo Python 3.12 oder neuer wurde nicht gefunden.
echo Installiere Python von https://www.python.org/downloads/ und starte diese Datei erneut.
echo Setze bei der Installation den Haken bei "Add python.exe to PATH".
goto wait

:failed
echo.
echo Die Einrichtung ist fehlgeschlagen. Die Meldungen oben nennen den Grund.
echo Starte diese Datei erneut, sobald das Problem behoben ist.

:wait
echo.
pause
exit /b 1
