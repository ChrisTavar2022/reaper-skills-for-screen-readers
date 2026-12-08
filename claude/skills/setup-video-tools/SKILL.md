---
name: setup-video-tools
description: Install, update, check or repair the REAPER screen reader video tools (keys, clean-up, sound effects, cards, music, render) on this computer, including a new laptop or a portable REAPER. Use when the user says set up, install, update the tools, check my setup, something is not working, the keys stopped working, Claude cannot reach REAPER, or REAPER did not answer.
---

# Set up, update and repair the video tools

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

The user is blind and uses a screen reader: short lines, lists, no tables. Each step below says one line before it starts.

## Check first

1. If `%LOCALAPPDATA%\clip-cleanup\check_setup.py` exists, run it with `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe`. It prints one OK, Missing or Note line per item and says how to fix each Missing one. Read the Missing lines to the user, not the whole list.
2. If it does not exist, the tools are not installed: go to Install.

## Install or update

- The kit is a git repository, usually cloned to `Documents\reaper-skills-for-screen-readers` (ask where if you cannot find `setup\install.ps1`). To update it: `git pull` in that folder first.
- Before running the installer, tell the user: it can take 10 to 20 minutes the first time (Python packages), and REAPER has to close once for the keys. If REAPER is open, they will be asked to save and close it, and it opens again by itself.
- Run: `powershell -NoProfile -ExecutionPolicy Bypass -File "<kit>\setup\install.ps1"` with a long timeout (30 minutes). Add `-NoMemory` if Claude already has memory files about this user. For a portable REAPER that is not open, add `-ReaperExe "<path>\reaper.exe"` (or ask them to open that REAPER first: the installer uses the open one).
- It installs uv with winget if missing (uv brings its own Python 3.12), copies the tools and scripts, connects Claude Code to REAPER (TwelveTake REAPER MCP bridge started from `__startup.lua`), copies the skills, binds the keys and runs `check_setup.py` at the end.
- After installing the MCP server for the first time, Claude Code must be restarted to see the `reaper` tools: tell the user to type `/exit` and start Claude again.

## Things the installer cannot do (the user does them once)

- REAPER itself (reaper.fm), OSARA (osara.reaperaccessibility.com) and SWS (sws-extension.org). Walk the user through `docs\Setting up REAPER, OSARA and SWS.md` in the kit one step at a time (REAPER closed while installing OSARA and SWS; for a portable REAPER, pick its folder in each installer). `check_setup.py` says which of them are missing.
- An unlicensed REAPER shows a "still evaluating" window when it starts. It blocks scripts until the user closes it, so if the installer says REAPER did not answer, that window is the usual reason.

## Turning the kit's keys off or on

- "Turn my custom keys off" or "go back to normal REAPER keys": run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe <kit>\setup\bind_keys.py --off --wait`. It asks the user to save and close REAPER, waits, removes only the kit's 10 keys, puts back the shortcuts they had replaced, and reopens REAPER. Without `--off` it turns them on again. `--check` says whether they are on. Tell the user before running it that REAPER will close.
- Everything else (clean-up, sound effects, cards, music, render) keeps working with the keys off.

## Common repairs

- REAPER did not answer: a window is open in REAPER (a message, script error, render window, the evaluation reminder). Ask the user to press Escape in REAPER, then try again.
- Keys stopped working: REAPER rewrites its key file when it closes; run the installer again (it only rebinds what is missing).
- `reaper` MCP tools missing in Claude: `claude mcp get reaper`; if missing, run the installer again, then restart Claude Code.
- No sound effects: `python get_starter_sfx.py` (about 230 free CC0 sounds, 10 to 20 minutes).
- Slow clean-up: no NVIDIA graphics card; it works on the processor, several times slower. Nothing to fix.
