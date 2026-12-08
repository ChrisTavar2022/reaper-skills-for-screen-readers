@echo off
rem Turn the kit's iMovie-style keys back ON (Space, arrows, brackets, Delete and the others).
rem Asks you to close REAPER if it is open, then reopens it.
"%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe" "%~dp0setup\bind_keys.py" --wait
echo.
pause
