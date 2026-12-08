@echo off
rem Double-click this file to install or update the REAPER screen reader video tools.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\install.ps1" %*
echo.
pause
