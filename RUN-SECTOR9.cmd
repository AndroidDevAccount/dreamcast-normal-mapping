@echo off
cd /d "%~dp0"
if not exist "dist\sector9-salvage.cdi" (
  echo Sector 9 release image is missing. Run build.ps1 first.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0play.ps1"
