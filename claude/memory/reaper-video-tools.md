---
name: reaper-video-tools
description: Where the REAPER video editing tools, skills, keys and media library live, and how Claude drives REAPER
metadata:
  type: reference
---

- Tools: `%LOCALAPPDATA%\clip-cleanup` (Python in `.venv`). Clean-up: `run_cleanup.py`, `fast_pass.py`, `make_subtitles.py`. Media: `add_sfx.py`, `title_cards.py`, `add_music.py`, `render_video.py`, `video_frame.py`, `check_tl.py`. Downloads: `get_starter_sfx.py`, `get_more_sfx.py`, `build_sfx_pages.py`, `get_kevin_macleod.py`, `get_ccmixter.py`. Each prints its usage with no arguments.
- Skills: edit-video (workflow and rules), start-cleanup, sound-effects, title-cards, add-music, render-video, setup-video-tools (install, update, repair). `check_setup.py` lists anything missing.
- REAPER control: the `reaper` MCP server (TwelveTake REAPER MCP, bridge started from `Scripts\__startup.lua`), plus Lua run in the open REAPER (`paths.run_lua`). A dialog open in REAPER blocks both.
- Media: `Documents\REAPER\Sound Effects` (numbered library, `sound-index.json`, player page `Documents\REAPER\Sound effects player.html`), `Documents\REAPER\Music` (credits files per source), `Documents\REAPER\Subtitles` (SRT + words.json per video).
- Keys added by the package: Space play/stop here, Left/Right step and preview, [ and ] mark, Delete remove marked section, Shift+Space play marked, Alt+Delete hear the cut, Alt+Shift+Space stop and move cursor, Ctrl+Alt+Shift+J copy cursor time.
- Edit `reaper-kb.ini` only while REAPER is closed.

Related: [[screen-reader-user]], [[video-style-preferences]]
