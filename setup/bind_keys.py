"""Turn the kit's iMovie-style keys on or off in REAPER.

    python bind_keys.py           turn the keys on (bind them)
    python bind_keys.py --off     turn them off: REAPER's and OSARA's own keys come back
    python bind_keys.py --check   only say whether they are all on (exit code 0 if yes)
    add --wait                    if REAPER is open: ask to close it, wait, then reopen it afterwards

REAPER must be closed while the key file changes (it rewrites reaper-kb.ini when it exits).
Needs registered_scripts.json from register_scripts.lua (install.ps1 makes it).
Keys that were on these shortcuts before are kept in replaced_keys.txt and put back by --off.
The first time, the whole key file is also copied to reaper-kb.ini.backup-before-screen-reader-keys.

Keys (main section):
  Space              Play or stop here (plays from the cursor; stop leaves the cursor where it stopped)
  Left / Right       Step the cursor 0.05 s and play a short preview (hold to scrub, needs SWS)
  [ and ]            Mark the start / end of a section (spoken)
  Delete             Remove the marked section on all tracks and close the gap
  Shift+Space        Play the marked section
  Alt+Delete         Hear what the cut would sound like (1.5 s before and after, without the section)
  Alt+Shift+Space    Stop and move the cursor to where playback stopped
  Ctrl+Alt+Shift+J   Copy the cursor position (m:ss.mmm) to the clipboard, to tell Claude
"""
import json, os, shutil, subprocess, sys, time

KEYS = [  # (flags, key code, script)  flags: 1 = plain, +4 Shift, +8 Ctrl, +16 Alt
    (1, 32, "iMovie style/Play or stop here.lua"),
    (1, 32805, "iMovie style/Step cursor back.lua"),
    (1, 32807, "iMovie style/Step cursor forward.lua"),
    (1, 219, "iMovie style/Mark selection start.lua"),
    (1, 221, "iMovie style/Mark selection end.lua"),
    (1, 32814, "iMovie style/Delete selection.lua"),
    (5, 32, "iMovie style/Play marked section.lua"),
    (17, 32814, "iMovie style/Hear the cut.lua"),
    (21, 32, "Stop and move cursor here.lua"),
    (29, 74, "Copy cursor position.lua"),
]
TOOLS = os.path.expandvars(r"%LOCALAPPDATA%\clip-cleanup")
REG = os.path.join(TOOLS, "registered_scripts.json")
REPLACED = os.path.join(TOOLS, "replaced_keys.txt")


def load():
    if not os.path.exists(REG):
        sys.exit("The scripts are not registered yet. Run install.cmd first.")
    ids = json.load(open(REG, encoding="utf-8"))
    res = ids.get("resource_path") or os.path.expandvars(r"%APPDATA%\REAPER")
    return ids, os.path.join(os.path.normpath(res), "reaper-kb.ini")


def ours(ids):
    return [(str(f), str(k), ids.get(s, "")) for f, k, s in KEYS]


def read_lines(kb):
    if not os.path.exists(kb):
        return []
    return open(kb, encoding="utf-8", errors="surrogateescape").read().splitlines()


def write_lines(kb, lines):
    open(kb, "w", encoding="utf-8", errors="surrogateescape").write("\n".join(lines) + "\n")


def key_of(line):
    p = line.split()
    return (p[1], p[2]) if line.startswith("KEY ") and len(p) >= 5 and p[4] == "0" else None


def reaper_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq reaper.exe"], capture_output=True, text=True).stdout
    return "reaper.exe" in out.lower()


def reaper_exe():
    try:
        return json.load(open(os.path.join(TOOLS, "settings.json"), encoding="utf-8-sig"))["reaper_exe"]
    except (OSError, ValueError, KeyError):
        return None


def check():
    ids, kb = load()
    have = {tuple(l.split()[1:4]) for l in read_lines(kb) if l.startswith("KEY ")}
    missing = [s for (f, k, s), want in zip(KEYS, ours(ids)) if want not in have]
    if len(missing) == len(KEYS):
        print("The kit's keys are off.")
        return 1
    if missing:
        print("Keys not on yet: " + ", ".join(m.split("/")[-1][:-4] for m in missing))
        return 1
    print("All 10 keys are on.")
    return 0


def turn_on():
    ids, kb = load()
    lines = read_lines(kb)
    if lines and not os.path.exists(kb + ".backup-before-screen-reader-keys"):
        shutil.copy(kb, kb + ".backup-before-screen-reader-keys")
    taken = {(f, k) for f, k, _ in ours(ids)}
    mine = {w for w in ours(ids)}
    kept = open(REPLACED, encoding="utf-8").read().splitlines() if os.path.exists(REPLACED) else []
    new, removed = [], []
    for l in lines:
        if key_of(l) in taken:
            if tuple(l.split()[1:4]) not in mine and l not in kept:
                removed.append(l)
            continue
        new.append(l)
    if removed:
        open(REPLACED, "a", encoding="utf-8").write("\n".join(removed) + "\n")
    missing = []
    for (f, k, s), (_, _, cmd) in zip(KEYS, ours(ids)):
        if not cmd or cmd == "_":
            missing.append(s)
            continue
        new.append(f"KEY {f} {k} {cmd} 0")
    write_lines(kb, new)
    print(f"{len(KEYS) - len(missing)} keys are on.")
    if missing:
        print("Not registered (run install.cmd again):", ", ".join(missing))
        return 1
    return 0


def turn_off():
    ids, kb = load()
    mine = {w for w in ours(ids)}
    lines = [l for l in read_lines(kb) if tuple(l.split()[1:4]) not in mine or not l.startswith("KEY ")]
    back = open(REPLACED, encoding="utf-8").read().splitlines() if os.path.exists(REPLACED) else []
    present = set(lines)
    restored = [l for l in back if l.strip() and l not in present]
    write_lines(kb, lines + restored)
    print("The kit's keys are off. REAPER's and OSARA's own keys are back"
          + (f" ({len(restored)} earlier shortcuts restored)." if restored else "."))
    print("To turn them on again: Turn custom keys on.cmd in the kit folder.")
    return 0


def main():
    if "--check" in sys.argv:
        return check()
    load()
    wait = "--wait" in sys.argv
    reopen = False
    if reaper_running():
        if not wait:
            sys.exit("REAPER is still running. Close it, then run this again.")
        print("Save your project and close REAPER. I am waiting for it to close.", flush=True)
        try:
            import winsound
            winsound.Beep(880, 200)
        except Exception:
            pass
        end = time.time() + 900
        while reaper_running() and time.time() < end:
            time.sleep(1)
        if reaper_running():
            sys.exit("REAPER is still open, so nothing was changed. Run this again when you are ready.")
        time.sleep(1)
        reopen = True
    code = turn_off() if "--off" in sys.argv else turn_on()
    exe = reaper_exe()
    if reopen and exe and os.path.exists(exe):
        print("Opening REAPER again.")
        subprocess.Popen([exe])
    return code


if __name__ == "__main__":
    sys.exit(main())
