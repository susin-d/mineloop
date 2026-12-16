@echo off
rem Starts the MineLoop hub agent (CRM link) on a Windows laptop.
rem It does not enable live SMS; that stays a manual hub.env change (AGENTS.md).
cd /d "%~dp0"
if not exist config\site_devices.json (
  copy config\site_devices.example.json config\site_devices.json >nul
  echo Created config\site_devices.json from the example; check it matches this bench.
)
if not exist config\hub.env (
  copy config\hub.env.example config\hub.env >nul
  echo Created config\hub.env. Fill in the CRM URL, key, site and hub id, save it, then run this again.
  notepad config\hub.env
  pause
  exit /b 1
)
py -3 -m hub_agent doctor
if errorlevel 1 (
  echo doctor found a FAIL above. Fix it and run this again.
  pause
  exit /b 1
)
py -3 -m hub_agent run
pause
