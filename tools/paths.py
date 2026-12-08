"""Shared locations and helpers for the REAPER screen reader video tools.

Every tool imports this. install.ps1 writes settings.json next to the tools with the
REAPER it found (portable REAPER copies work too). Environment variables win over it:
  REAPER_EXE        full path to reaper.exe
  REAPER_RESOURCE   REAPER's resource folder (the one with Scripts and reaper.ini)
  REAPER_MEDIA_DIR  folder that holds "Sound Effects", "Music" and "Subtitles"
                    (default: Documents\\REAPER, using OneDrive Documents if it exists)
"""
import json, os, subprocess, sys, time

TOOLS = os.path.dirname(os.path.abspath(__file__))
JOBS = os.path.join(TOOLS, "jobs")


def _settings():
    try:
        return json.load(open(os.path.join(TOOLS, "settings.json"), encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


SETTINGS = _settings()


def _reaper_exe():
    for p in (os.environ.get("REAPER_EXE"), SETTINGS.get("reaper_exe")):
        if p and os.path.exists(p):
            return p
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("LOCALAPPDATA", "")):
        for sub in ("REAPER (x64)", "REAPER", os.path.join("Programs", "REAPER (x64)")):
            p = os.path.join(base, sub, "reaper.exe")
            if base and os.path.exists(p):
                return p
    return r"C:\Program Files\REAPER (x64)\reaper.exe"


def _docs():
    env = os.environ.get("REAPER_MEDIA_DIR") or SETTINGS.get("media_dir")
    if env:
        return env
    home = os.environ["USERPROFILE"]
    for d in (os.path.join(home, "OneDrive", "Documents"), os.path.join(home, "Documents")):
        if os.path.isdir(d):
            return os.path.join(d, "REAPER")
    return os.path.join(home, "Documents", "REAPER")


REAPER = _reaper_exe()
DOCS = _docs()
SFX_DIR = os.path.join(DOCS, "Sound Effects")
MUSIC_DIR = os.path.join(DOCS, "Music")
SUBS_DIR = os.path.join(DOCS, "Subtitles")
RESOURCE = os.environ.get("REAPER_RESOURCE") or SETTINGS.get("resource_path") or os.path.join(os.environ["APPDATA"], "REAPER")
SCRIPTS = os.path.join(RESOURCE, "Scripts")


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def fwd(p):
    """Path with forward slashes, safe to put inside a Lua string."""
    return p.replace("\\", "/")


def run_lua(code, timeout=120, name="job"):
    """Run Lua code inside the open REAPER and return what it writes.

    The code may call write_result(text) (defined here) once; the text is returned.
    Raises SystemExit if REAPER does not answer (usually a dialog is open in REAPER).
    """
    os.makedirs(JOBS, exist_ok=True)
    stamp = f"{name}_{int(time.time() * 1000)}"
    lua = os.path.join(JOBS, stamp + ".lua")
    res = os.path.join(JOBS, stamp + ".result")
    pre = ('local RESULT = "%s"\n'
           'local function write_result(t) local f = io.open(RESULT .. ".tmp", "w") f:write(t) f:close() '
           'os.rename(RESULT .. ".tmp", RESULT) end\n'
           'local ok, err = pcall(function()\n') % fwd(res)
    post = '\nend)\nif not ok then write_result("LUA ERROR: " .. tostring(err)) end\n'
    with open(lua, "w", encoding="utf-8") as f:
        f.write(pre + code + post)
    subprocess.Popen([REAPER, "-nonewinst", lua])
    end = time.time() + timeout
    while time.time() < end:
        if os.path.exists(res):
            time.sleep(0.05)
            text = open(res, encoding="utf-8").read()
            for p in (lua, res):
                try:
                    os.remove(p)
                except OSError:
                    pass
            if text.startswith("LUA ERROR"):
                sys.exit(text)
            return text
        time.sleep(0.25)
    sys.exit("REAPER did not answer. A dialog may be open in REAPER: close it and try again.")


def run_lua_json(code, timeout=120, name="job"):
    return json.loads(run_lua(code, timeout, name))


def lua_str(s):
    """Quote a Python string as a Lua string literal."""
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def parse_time(t):
    """'1:02.5' or '62.5' -> seconds."""
    t = str(t).strip()
    if ":" in t:
        parts = [float(x) for x in t.split(":")]
        sec = 0.0
        for p in parts:
            sec = sec * 60 + p
        return sec
    return float(t)


def fmt_time(s):
    m, sec = divmod(max(0.0, s), 60)
    return f"{int(m)}:{sec:06.3f}"
