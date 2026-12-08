@echo off
rem Turn OFF the kit's iMovie-style keys and go back to REAPER's and OSARA's own keys.
rem Asks you to close REAPER if it is open, then reopens it.
"%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe" "%~dp0setup\bind_keys.py" --off --wait
echo.
pause
