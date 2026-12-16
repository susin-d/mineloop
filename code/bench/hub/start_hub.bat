@echo off
rem Starts the MineLoop hub on a Windows laptop. Double-click it, or run it with options:
rem   start_hub.bat --port COM5     start_hub.bat --port none     start_hub.bat --no-uno
cd /d "%~dp0"
py -3 -c "import flask, serial" 2>nul
if errorlevel 1 (
  echo Installing what the hub needs ^(once, needs internet^)...
  py -3 -m pip install flask pyserial
)
if not exist grade_limits.json (
  copy grade_limits.example.json grade_limits.json >nul
  echo Created grade_limits.json. Fill in the two bench limits, save it, then run this again.
  notepad grade_limits.json
  pause
  exit /b 1
)
py -3 mineloop_hub.py %*
echo.
echo The hub has stopped. The Uno moves the outlet to C by itself within 5 s.
pause
