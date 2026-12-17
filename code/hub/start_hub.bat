@echo off
setlocal
cd /d "%~dp0.."
if not exist target\release\mineloop-hub.exe (
  cargo build --release -p mineloop-hub || (pause & exit /b 1)
)
if "%~1"=="" (
  target\release\mineloop-hub.exe --port none
) else (
  target\release\mineloop-hub.exe %*
)
pause
