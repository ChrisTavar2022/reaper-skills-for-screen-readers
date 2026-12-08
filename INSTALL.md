# Installing

You need Windows 10 or 11. Setup takes about 20 minutes, mostly downloads. Every step works with a screen reader.

## 1. Install these yourself first

If you don't have REAPER, OSARA or SWS yet, follow "Setting up REAPER, OSARA and SWS" in the docs folder. It walks through each installer with a screen reader.

1. REAPER, from reaper.fm. Open it once and close it again. A portable copy, for example on a laptop or a USB drive, works too.
2. OSARA, the screen reader extension for REAPER, from osara.reaperaccessibility.com. Its installer also offers a screen reader friendly key map.
3. SWS extension, from sws-extension.org.
4. Claude Code, from claude.com/claude-code.
5. Optional: js_ReaScriptAPI, through ReaPack (ReaTeam Extensions). It makes holding the arrow keys smoother.

You don't need to install Python yourself. The installer installs uv with winget if it's missing, and uv downloads Python.

## 2. Get this kit

Either:
- With git: in a terminal, type `git clone https://github.com/ChrisTavar2022/reaper-skills-for-screen-readers` and press Enter.
- Without git: go to github.com/ChrisTavar2022/reaper-skills-for-screen-readers, choose Code, then Download ZIP, and extract it, for example into Documents.

## 3. Run the installer

1. If you use a portable REAPER, open it first so the installer finds it. Otherwise it doesn't matter whether REAPER is open.
2. In the kit folder, press Enter on install.cmd.
3. Listen to the lines it prints. Each step says one short line.
   - The Python packages take several minutes the first time.
   - For the keys, REAPER has to close once. If REAPER is open, the installer beeps and asks you to save your project and close REAPER. It then reopens REAPER for you.
   - If REAPER was closed, it opens by itself for a few seconds and closes again. If you have an unlicensed copy, close the "still evaluating" window when it appears.
4. At the end it checks everything. Each item is read as OK, Missing or Note. Missing lines say how to fix them.
5. Start Claude Code again, so it picks up its new connection to REAPER.

Or let Claude do it: open Claude Code in the kit folder and say "set me up".

## 4. Sound effects and music

Ask Claude:
- "Get a starter sound effects library". This downloads about 230 free sounds from Freesound that need no credit, and takes 10 to 20 minutes.
- "Download music for future videos". This gets Kevin MacLeod songs and ccMixter instrumentals, each with a credits file.

## 5. First video

Open REAPER, then tell Claude "let's edit a new video", or "start cleanup" if the recording is already in REAPER. The first clean-up downloads the speech recognition model, about 3 GB, once.

## Turning the kit's keys off

Press Enter on "Turn custom keys off.cmd" in the kit folder to go back to REAPER's and OSARA's standard keys. "Turn custom keys on.cmd" turns them on again. Both close and reopen REAPER after asking you to save.

## Updating

Say "update the video tools" to Claude. Or, in the kit folder, run `git pull` and then install.cmd again. Updates keep your keys, memory files and libraries.

## Installer options

Add these after `install.ps1` when running it from PowerShell:
- `-DryRun`: only say what it would do.
- `-ReaperExe "D:\REAPER\reaper.exe"`: use this REAPER.
- `-NoMemory`: don't add the starter Claude memory files.
- `-SkipPython`: skip the speech recognition tools.
- `-NoWinget`: don't install uv automatically.

## Where things go

- Tools: %LOCALAPPDATA%\clip-cleanup
- REAPER scripts: REAPER's Scripts folder. That's %APPDATA%\REAPER\Scripts, or the Scripts folder inside a portable copy.
- Claude skills: %USERPROFILE%\.claude\skills
- Sound effects, music and subtitles: Documents\REAPER. Set the REAPER_MEDIA_DIR environment variable to use another folder.
- Nothing is deleted. Files that are replaced keep a .bak copy, and your old key file is saved as reaper-kb.ini.backup-before-screen-reader-keys.
