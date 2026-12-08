"""Check that everything the screen reader video tools need is installed and working.

Usage: python check_setup.py
One line per item, starting with OK, Missing or Note, so it reads well with a screen reader.
Missing lines say how to fix them. Exit code 1 if anything is missing.
"""
import glob, importlib.util, json, os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

problems = 0


def ok(t):
    print("OK: " + t)


def missing(t):
    global problems
    problems += 1
    print("Missing: " + t)


def note(t):
    print("Note: " + t)


def reaper_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq reaper.exe"], capture_output=True, text=True).stdout
    return "reaper.exe" in out.lower()


def main():
    # REAPER itself
    if os.path.exists(paths.REAPER):
        ok(f"REAPER at {paths.REAPER}")
    else:
        missing("REAPER was not found. Install it from reaper.fm, or run setup\\install.ps1 -ReaperExe \"path to reaper.exe\".")
    res = paths.RESOURCE
    portable = os.path.normcase(os.path.dirname(paths.REAPER)) == os.path.normcase(os.path.normpath(res))
    ok(f"REAPER settings folder {res}" + (" (portable copy)" if portable else ""))
    plugins = os.path.join(res, "UserPlugins")
    for name, pattern, need, how in (
            ("OSARA", "reaper_osara*", True, "install it from osara.reaperaccessibility.com"),
            ("SWS extension", "reaper_sws*", True, "install it from sws-extension.org"),
            ("js_ReaScriptAPI", "reaper_js_ReaScriptAPI*", False, "optional, makes holding the arrow keys smoother (ReaPack, ReaTeam Extensions)")):
        if glob.glob(os.path.join(plugins, pattern)):
            ok(name)
        elif need:
            missing(f"{name}: {how}, then restart REAPER.")
        else:
            note(f"{name} not installed: {how}.")

    # Scripts and startup
    scripts = paths.SCRIPTS
    wanted = ["Clean up selected clip.lua", "Copy cursor position.lua", "Stop and move cursor here.lua",
              "iMovie style/common.lua", "iMovie style/preview service.lua", "iMovie style/Play or stop here.lua"]
    lost = [w for w in wanted if not os.path.exists(os.path.join(scripts, w))]
    if lost:
        missing("REAPER scripts (" + ", ".join(lost) + "): run setup\\install.ps1.")
    else:
        ok("REAPER scripts")
    fx = os.path.join(res, "Effects", "Screen reader kit")
    if all(os.path.exists(os.path.join(fx, f)) for f in ("Noise remover.jsfx", "Voice tone.jsfx")):
        ok("noise remover and voice tone effects")
    else:
        missing("noise remover effects: run install.cmd.")
    startup = os.path.join(scripts, "__startup.lua")
    text = open(startup, encoding="utf-8", errors="replace").read() if os.path.exists(startup) else ""
    if "preview service.lua" in text:
        ok("arrow-key preview helper starts with REAPER")
    else:
        missing("arrow-key preview helper in __startup.lua: run setup\\install.ps1.")
    if "reaper_mcp_bridge" in text:
        ok("Claude's REAPER bridge starts with REAPER")
    else:
        missing("Claude's REAPER bridge does not start with REAPER: run setup\\install.ps1 (needs uv).")

    # Keys
    reg = os.path.join(paths.TOOLS, "registered_scripts.json")
    if not os.path.exists(reg):
        missing("keys: the scripts are not registered. Run setup\\install.ps1.")
    else:
        ids = json.load(open(reg, encoding="utf-8"))
        kb = os.path.join(res, "reaper-kb.ini")
        kbtext = open(kb, encoding="utf-8", errors="replace").read() if os.path.exists(kb) else ""
        need = [ids.get(s) for s in ("iMovie style/Play or stop here.lua", "iMovie style/Step cursor forward.lua",
                                     "iMovie style/Delete selection.lua", "Copy cursor position.lua")]
        if all(n and (" " + n + " ") in kbtext for n in need):
            ok("keys bound (Space, arrows, brackets, Delete and the others)")
        else:
            missing("keys are not bound: run setup\\install.ps1 again; it closes and reopens REAPER for you if needed.")

    # Python packages
    for mod, why in (("faster_whisper", "speech recognition"), ("numpy", "audio"), ("imageio_ffmpeg", "video and audio files"),
                     ("cv2", "face finding and the picture check"), ("PIL", "thumbnails")):
        if importlib.util.find_spec(mod):
            ok(f"Python package {mod} ({why})")
        else:
            missing(f"Python package {mod}: run setup\\install.ps1.")
    if shutil.which("nvidia-smi"):
        ok("NVIDIA graphics card: clean-up runs fast")
    else:
        note("no NVIDIA graphics card found: clean-up still works, several times slower.")

    # Claude
    skills = os.path.join(os.environ["USERPROFILE"], ".claude", "skills")
    lost = [s for s in ("edit-video", "start-cleanup", "sound-effects", "title-cards", "add-music", "render-video",
                        "setup-video-tools", "voice-sound", "voiceover", "video-extras") if not os.path.exists(os.path.join(skills, s, "SKILL.md"))]
    if lost:
        missing("Claude skills " + ", ".join(lost) + ": run setup\\install.ps1.")
    else:
        ok("Claude skills")
    claude = shutil.which("claude")
    if not claude:
        missing("Claude Code is not installed (claude.com/claude-code).")
    else:
        r = subprocess.run([claude, "mcp", "get", "reaper"], capture_output=True, text=True, timeout=60)
        if r.returncode == 0 and "twelvetake-reaper-mcp" in r.stdout:
            ok("Claude can control REAPER (reaper MCP server added)")
        else:
            missing("the reaper MCP server is not added to Claude Code: run setup\\install.ps1.")

    # Live test
    if reaper_running():
        try:
            answer = paths.run_lua('write_result(reaper.GetAppVersion())', timeout=15, name="check")
            ok(f"REAPER answers the tools (version {answer.strip()})")
        except SystemExit:
            missing("REAPER is open but did not answer. A window is probably open in REAPER (for example the audio device question, the evaluation reminder or an error message). Close it and check again.")
    else:
        note("REAPER is closed, so the live test was skipped. Open REAPER and check again to test it.")

    # Media
    sfx = paths.SFX_DIR
    count = len([f for f in glob.glob(os.path.join(sfx, "*", "*")) if f.lower().endswith((".wav", ".mp3", ".ogg", ".flac"))])
    if count and os.path.exists(os.path.join(sfx, "sound-index.json")):
        ok(f"{count} sound effects in {sfx}")
    else:
        missing("sound effects library: ask Claude to get a starter sound effects library (tools\\get_starter_sfx.py).")
    songs = len(glob.glob(os.path.join(paths.MUSIC_DIR, "**", "*.mp3"), recursive=True))
    if songs:
        ok(f"{songs} songs in {paths.MUSIC_DIR}")
    else:
        note("no music yet: ask Claude to download music for future videos (optional).")

    print("Everything is ready." if not problems else f"{problems} thing(s) to fix, listed above as Missing.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
