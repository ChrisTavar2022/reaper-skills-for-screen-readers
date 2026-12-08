"""Build a starter sound effects library from Freesound CC0 sounds (public domain, no credit needed).

Usage: python get_starter_sfx.py
About 230 short sounds into <Documents>\\REAPER\\Sound Effects, in folders by kind, then numbers them
and builds the accessible player page (Sound effects player.html). Safe to run again: sounds already
downloaded are skipped. Takes about 10 to 20 minutes.
"""
import json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

PLAN = {  # folder: ["query:count:max seconds", ...]
    "Whooshes and transitions": ["whoosh:12:4", "swoosh transition:10:4", "whoosh fast:8:2", "golf swing:2:2",
                                 "glitch transition:4:3", "sci-fi whoosh:4:3"],
    "Quick transitions": ["swoosh short:12:1.2", "swish:10:1", "swipe:8:1", "quick whoosh:8:1", "ui slide:4:1"],
    "Pops and clicks": ["pop:6:1", "bubble pop:3:1", "ui click:4:1", "pop up:3:1"],
    "Notifications and dings": ["notification:10:3", "ding:6:3", "bell ding:3:3", "message notification:4:3",
                                "level up:3:2", "chime:3:2"],
    "Impacts and booms": ["boom impact:6:5", "bass drop:3:6", "golf hit:4:3", "golf putt:2:3", "punch impact:4:2",
                          "explosion:4:5", "riser hit:3:4", "bass impact deep hit:2:6"],
    "Comedy": ["rimshot:2:4", "crickets:2:12", "drum roll:2:10", "slide whistle:3:4", "bruh:3:3", "cartoon boing:3:2",
               "meme:3:4", "fail trombone:2:5"],
    "Game show": ["correct answer:3:4", "wrong buzzer:3:4", "quiz:2:3"],
    "Glitches": ["glitch:6:3", "digital glitch:4:2"],
    "Record scratches": ["record scratch:5:4", "vinyl stop:2:2"],
    "Risers and builds": ["riser:5:10", "reverse cymbal:3:4"],
    "Camera shutters": ["camera shutter:3:2"],
    "Money": ["cash register:2:4", "coins:2:3"],
    "Crowd": ["applause:3:10", "crowd laugh:2:10", "crowd cheer:2:8"],
    "Typing": ["keyboard typing:3:10"],
}


def main():
    os.makedirs(paths.SFX_DIR, exist_ok=True)
    cred = os.path.join(paths.SFX_DIR, "credits.json")
    if not os.path.exists(cred):
        json.dump([], open(cred, "w", encoding="utf-8"))
    py = sys.executable
    for folder, specs in PLAN.items():
        print(f"{folder}...", flush=True)
        subprocess.run([py, os.path.join(paths.TOOLS, "get_more_sfx.py"), paths.SFX_DIR, folder] + specs)
    subprocess.run([py, os.path.join(paths.TOOLS, "build_sfx_pages.py")])
    print("Done. Open Documents\\REAPER\\Sound effects player.html to browse and play the sounds by number.")


if __name__ == "__main__":
    main()
