"""Run the "Clean up selected clip" action on one clip in the open REAPER project and wait.

Usage: python run_cleanup.py TRACK ITEM      (0-based track and item index)
       python run_cleanup.py selected        (whatever clip is selected)
Add --mode tight|balanced|natural|light|gameplay, --snap 1-5 or --sounds off|few|many to change the clean-up mode
first (it is saved and used from then on; see modes.py).

Prints the summary when done. Exit code 0 on success.
"""
import os, subprocess, sys, time

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import paths  # noqa: E402
REAPER = paths.REAPER
ACTION = paths.fwd(os.path.join(paths.SCRIPTS, "Clean up selected clip.lua"))
JOBS = os.path.join(BASE, "jobs")


def main():
    import modes
    argv = sys.argv
    opts = {}
    for flag in ("--mode", "--snap", "--sounds"):
        if flag in argv:
            k = argv.index(flag)
            opts[flag[2:]] = argv[k + 1]
            argv = argv[:k] + argv[k + 2:]
    sys.argv = argv
    if opts:
        modes.save(opts.get("mode"), opts.get("snap"), opts.get("sounds"))
    print(modes.describe(), flush=True)
    if len(sys.argv) == 3:
        track, item = int(sys.argv[1]), int(sys.argv[2])
        select = f"""
local tr = reaper.GetTrack(0, {track})
local it = tr and reaper.GetTrackMediaItem(tr, {item})
if not it then reaper.MB("Clip {item} on track {track} was not found.", "Clean up", 0) return end
reaper.SelectAllMediaItems(0, false)
reaper.SetMediaItemSelected(it, true)
reaper.UpdateArrange()
"""
    elif len(sys.argv) == 2 and sys.argv[1] == "selected":
        select = ""
    else:
        sys.exit(__doc__)
    lua = os.path.join(BASE, f"trigger_{int(time.time())}.lua")
    with open(lua, "w", encoding="utf-8") as f:
        f.write(select + f'\ndofile("{ACTION}")\n')
    os.makedirs(JOBS, exist_ok=True)
    before = set(os.listdir(JOBS))
    subprocess.Popen([REAPER, "-nonewinst", lua])

    job = None
    deadline = time.time() + 30
    while time.time() < deadline and job is None:
        new = sorted(set(os.listdir(JOBS)) - before)
        if new:
            job = os.path.join(JOBS, new[-1])
        time.sleep(0.5)
    if job is None:
        print("REAPER did not start the clean-up. A dialog may be open in REAPER, or no clip was selected.")
        sys.exit(1)
    print("job:", job, flush=True)

    deadline = time.time() + 3600
    while time.time() < deadline:
        if os.path.exists(os.path.join(job, "summary.txt")):
            print(open(os.path.join(job, "summary.txt"), encoding="utf-8").read())
            os.remove(lua)
            return
        if os.path.exists(os.path.join(job, "error.txt")):
            print("FAILED:\n" + open(os.path.join(job, "error.txt"), encoding="utf-8").read()[-2000:])
            sys.exit(1)
        time.sleep(1)
    print("Timed out waiting for the clean-up.")
    sys.exit(1)


if __name__ == "__main__":
    main()
