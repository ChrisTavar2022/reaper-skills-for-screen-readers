"""Keep the video tools up to date from GitHub.

Usage:
    python update_kit.py            check (at most every 6 hours) and update if there is a new version
    python update_kit.py --now      check now, even if it checked recently
    python update_kit.py --check    only say whether there is a new version; change nothing

Every Claude video skill runs this first, so the tools are always current. It is quick when there is
nothing new (one small request to GitHub, or none within 6 hours of the last check).
When there is a new version:
  - a kit that is a git clone is updated with "git pull" (only if that is safe: never over your own changes)
  - a kit that was downloaded as a ZIP is downloaded again into %LOCALAPPDATA%\\clip-cleanup\\kit
  - then the installer runs in update mode: tools, REAPER scripts, effects and skills are refreshed;
    your keys, memory files, sound effects, music and settings are kept, and REAPER is never closed.
It prints what is new (the change notes from GitHub).
"""
import io, json, os, shutil, subprocess, sys, time, urllib.request, zipfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(TOOLS, "settings.json")
STATE = os.path.join(TOOLS, "update_state.json")
DEFAULT_REPO = "ChrisTavar2022/reaper-skills-for-screen-readers"
EVERY = 6 * 3600
UA = {"User-Agent": "reaper-skills-for-screen-readers-updater", "Accept": "application/vnd.github+json"}


def load(path):
    try:
        return json.load(open(path, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def save_settings(s):
    json.dump(s, open(SETTINGS, "w", encoding="utf-8"), indent=1)


def api(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def latest(repo):
    try:
        return api(f"https://api.github.com/repos/{repo}/commits/main")["sha"]
    except Exception:
        r = git("ls-remote", f"https://github.com/{repo}", "refs/heads/main") if shutil.which("git") else None
        if r and r.returncode == 0 and r.stdout.split():
            return r.stdout.split()[0]
        return None


def news(repo, old, new):
    try:
        data = api(f"https://api.github.com/repos/{repo}/compare/{old}...{new}")
        return [c["commit"]["message"].splitlines()[0] for c in data.get("commits", [])][-10:]
    except Exception:
        return []


def run_installer(kit, commit):
    ps1 = os.path.join(kit, "setup", "install.ps1")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1,
                        "-Update", "-NoMemory", "-KitCommit", commit],
                       capture_output=True, text=True, errors="replace")
    lines = [l for l in r.stdout.splitlines() if l.startswith(("Missing", "Everything", "  keys", "Update"))]
    return r.returncode == 0, lines


def main():
    args = sys.argv[1:]
    s = load(SETTINGS)
    state = load(STATE)
    repo = s.get("repo") or DEFAULT_REPO
    if "--now" not in args and "--check" not in args and time.time() - state.get("checked", 0) < EVERY:
        print("The video tools were checked for updates recently.")
        return 0
    new = latest(repo)
    json.dump({"checked": time.time()}, open(STATE, "w"))
    if not new:
        print("Could not reach GitHub to check for updates (no internet?). Carrying on with the installed tools.")
        return 0
    old = s.get("kit_commit", "")
    kit = s.get("kit_path", "")
    is_git = kit and os.path.isdir(os.path.join(kit, ".git")) and shutil.which("git")
    if is_git:
        git("fetch", "--quiet", "origin", cwd=kit)
        head = git("rev-parse", "HEAD", cwd=kit).stdout.strip()
        if head and git("merge-base", "--is-ancestor", new, head, cwd=kit).returncode == 0:
            if head == old:
                print("The video tools are up to date.")
                return 0
            new = head  # the clone already has it (or is ahead): just install what it has
        elif "--check" in args:
            print("A new version of the video tools is available.")
            return 0
        else:
            r = git("pull", "--ff-only", "--quiet", cwd=kit)
            if r.returncode != 0:
                print("A new version is on GitHub, but the kit folder has changes of its own, so it was not "
                      f"updated automatically. In {kit}, run: git pull")
                return 1
            new = git("rev-parse", "HEAD", cwd=kit).stdout.strip()
    elif new == old:
        print("The video tools are up to date.")
        return 0
    elif "--check" in args:
        print("A new version of the video tools is available.")
        return 0
    else:
        print("Downloading the new version of the video tools...", flush=True)
        req = urllib.request.Request(f"https://github.com/{repo}/archive/{new}.zip", headers={"User-Agent": UA["User-Agent"]})
        data = urllib.request.urlopen(req, timeout=120).read()
        kit = os.path.join(TOOLS, "kit")
        tmp = kit + ".new"
        shutil.rmtree(tmp, ignore_errors=True)
        zipfile.ZipFile(io.BytesIO(data)).extractall(tmp)
        inner = os.path.join(tmp, os.listdir(tmp)[0])
        shutil.rmtree(kit, ignore_errors=True)
        shutil.move(inner, kit)
        shutil.rmtree(tmp, ignore_errors=True)
    if "--check" in args:
        print("A new version of the video tools is available.")
        return 0
    ok, lines = run_installer(kit, new)
    notes = news(repo, old, new) if old else []
    print(f"The video tools were updated{' (' + str(len(notes)) + ' changes)' if notes else ''}.")
    for n in notes:
        print("- " + n)
    for l in lines:
        print(l.strip())
    if not ok:
        print("The update installer reported a problem; run install.cmd from the kit to see it.")
        return 1
    print("Claude: the skills may have changed. Read the skill file again from %USERPROFILE%\\.claude\\skills before using it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
