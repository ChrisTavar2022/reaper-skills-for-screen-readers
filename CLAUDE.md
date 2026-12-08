# REAPER skills for screen readers

This repository is a kit that lets a blind creator edit YouTube videos in REAPER by talking to Claude Code. The person using it is most likely blind and uses a screen reader (NVDA or JAWS) with OSARA.

## How to talk to the user

- Short plain sentences and lists. Never use tables. Say times as m:ss.
- Say in one line what you are about to do before long steps.

## If the user asks to set up, install or update

Follow the `setup-video-tools` skill in `claude/skills/setup-video-tools/SKILL.md` (it may not be installed yet, so read it from this folder). In short: `git pull`, then run `setup\install.ps1`, then restart Claude Code if the `reaper` MCP server was just added.

## Layout

- `setup/`: install.ps1 (the installer; `install.cmd` in the main folder starts it), register_scripts.lua and bind_keys.py (keys), requirements.txt.
- `tools/`: Python and Lua tools, installed to `%LOCALAPPDATA%\clip-cleanup`. `paths.py` holds every location. Each tool prints its usage with no arguments.
- `reaper-scripts/`: REAPER actions, installed to REAPER's Scripts folder.
- `claude/skills/`: skills installed to `~/.claude/skills`. `edit-video` is the main workflow.
- `claude/memory/`: starter memory files for a new user.

## Changing the kit

- Keep everything free of personal details (names, emails, private paths, video titles).
- Test Lua with `python tools/luacheck.py file.lua`, Python with `python -m py_compile`, and the installer with `setup\install.ps1 -DryRun`.
- Test tools in a new REAPER project tab, never in the user's open project; close the tab without saving prompts.
- Write files that contain backslashes with the file Write tool, not Bash heredocs.
