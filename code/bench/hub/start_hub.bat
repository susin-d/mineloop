@echo off
setlocal
cd /d "%~dp0"
py -3 -c "import flask, serial" 2>nul
if errorlevel 1 (
  py -3 -m pip install flask pyserial || exit /b 1
)
if "%~1"=="" (
  py -3 mineloop_hub.py --port none
) else (
  py -3 mineloop_hub.py %*
)
pause
