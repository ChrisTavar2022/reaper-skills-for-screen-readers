"""Clean-up modes: how much the clean-up cuts, how snappy the cuts are, and whether sounds are added.

Usage:
    python modes.py                          say the current settings and the choices
    python modes.py tight|balanced|natural|light|gameplay   choose a mode (its usual snappiness and sounds come with it)
    python modes.py balanced --snap 4 --sounds few
        --snap 1 to 5      1 = relaxed pauses (0.6 s) ... 5 = super snappy (0.08 s)
        --sounds off|few|many   add a quick whoosh at the biggest jump cuts automatically

The choice is saved in cleanup_mode.json next to the tools and used by every clean-up until changed.
The modes:
  tight     Aggressive. Every um, uh, hmm, stutter, repeated word, breath, cough and throat clear goes,
            and every pause is cut very short. Fast TikTok and Shorts style.
  balanced  A nice easy cut. Ums, uhs, hmms, coughs, throat clearing and long silences go;
            breaths and short natural pauses stay. Good for most YouTube videos.
  natural   Few cuts. Only long silences, coughs and throat clearing go, plus obvious ums and uhs.
            Repeats, hmms and breaths stay. Good for stories, tutorials and calm videos.
  light     Minimal clean-up: the words are left alone (no ums or repeats cut), but breaths, coughs
            and throat clearing are cut quickly, and only pauses over 1.5 s are shortened. Vlogs.
  gameplay  Only coughs and throat clearing are cut. Pauses are never shortened, because the game
            keeps going while you are quiet. Gameplay and let's plays.
"""
import json, os, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(TOOLS, "cleanup_mode.json")

# Pause left at every cut, by snappiness 1 (relaxed) to 5 (super snappy); and the fade at each join.
SNAP_GAP = {1: 0.60, 2: 0.40, 3: 0.25, 4: 0.15, 5: 0.08}
SNAP_FADE = {1: 0.030, 2: 0.025, 3: 0.018, 4: 0.012, 5: 0.008}

MODES = {
    "tight": {
        "label": "Tight (aggressive, super tight cuts)",
        "snap": 5, "sounds": "few",
        # clip clean-up
        "fillers": True, "hidden_fillers": True, "repeats": True, "breaths": True, "max_pause": 0.45,
        # whole-timeline pass
        "pass_fillers": True, "pass_hmms_and_stutters": True, "pass_breaths": True, "pass_noises": True,
    },
    "balanced": {
        "label": "Balanced (a nice easy cut)",
        "snap": 3, "sounds": "off",
        "fillers": True, "hidden_fillers": True, "repeats": True, "breaths": False, "max_pause": 0.8,
        "pass_fillers": True, "pass_hmms_and_stutters": True, "pass_breaths": False, "pass_noises": True,
    },
    "light": {
        "label": "Light (minimal clean-up, quick cuts on breaths and throat clearing)",
        "snap": 3, "sounds": "off",
        "fillers": False, "hidden_fillers": False, "repeats": False, "breaths": True, "max_pause": 1.5,
        "pass_fillers": False, "pass_hmms_and_stutters": False, "pass_breaths": True, "pass_noises": True,
        "pass_pause_min": 1.5,
    },
    "gameplay": {
        "label": "Gameplay (only coughs and throat clearing cut; pauses kept, because the game keeps going)",
        "snap": 3, "sounds": "off",
        "fillers": False, "hidden_fillers": False, "repeats": False, "breaths": False, "max_pause": 9999,
        "pass_fillers": False, "pass_hmms_and_stutters": False, "pass_breaths": False, "pass_noises": True,
        "pass_pause_min": 9999,
    },
    "natural": {
        "label": "Natural (few cuts)",
        "snap": 1, "sounds": "off", "only_um_uh": True,
        "fillers": True, "hidden_fillers": False, "repeats": False, "breaths": False, "max_pause": 1.2,
        "pass_fillers": False, "pass_hmms_and_stutters": False, "pass_breaths": False, "pass_noises": True,
    },
}
SOUNDS = {"off": None, "few": {"spacing": 20.0, "min_cut": 0.8}, "many": {"spacing": 8.0, "min_cut": 0.5}}


def current():
    """The saved settings with everything filled in: mode fields plus gap, fade and sounds."""
    try:
        saved = json.load(open(FILE, encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    name = saved.get("mode") if saved.get("mode") in MODES else "balanced"
    s = dict(MODES[name], mode=name)
    s["snap"] = int(saved.get("snap", s["snap"]))
    s["snap"] = min(5, max(1, s["snap"]))
    s["sounds"] = saved.get("sounds", s["sounds"]) if saved.get("sounds", s["sounds"]) in SOUNDS else "off"
    s["gap"] = SNAP_GAP[s["snap"]]
    s["fade"] = SNAP_FADE[s["snap"]]
    # The clip clean-up keeps at most the pause the snappiness allows, and never less than 0.12 s.
    s["keep_pause"] = max(0.12, min(0.4, s["gap"]))
    return s


def describe(s=None):
    s = s or current()
    sounds = {"off": "no automatic sounds", "few": "a whoosh at the biggest jump cuts, at most one every 20 seconds",
              "many": "a whoosh at most jump cuts, at most one every 8 seconds"}[s["sounds"]]
    m = s.get("pass_pause_min", 0)
    pauses = ("pauses kept" if m >= 60 else f"pauses over {m:.1f} s cut to {s['gap']:.2f} s" if m > 0
              else f"pauses cut to {s['gap']:.2f} s")
    return (f"Clean-up mode: {s['label']}. Snappiness {s['snap']} of 5 ({pauses}). "
            f"Sounds: {sounds}.")


def save(mode=None, snap=None, sounds=None):
    s = current()
    out = {"mode": mode or s["mode"]}
    if mode and mode != s["mode"]:
        out["snap"], out["sounds"] = MODES[mode]["snap"], MODES[mode]["sounds"]
    else:
        out["snap"], out["sounds"] = s["snap"], s["sounds"]
    if snap is not None:
        out["snap"] = min(5, max(1, int(snap)))
    if sounds is not None:
        if sounds not in SOUNDS:
            sys.exit("Sounds must be off, few or many.")
        out["sounds"] = sounds
    json.dump(out, open(FILE, "w", encoding="utf-8"), indent=1)
    return current()


def main():
    args = sys.argv[1:]
    mode = next((a for a in args if a in MODES), None)
    snap = args[args.index("--snap") + 1] if "--snap" in args else None
    sounds = args[args.index("--sounds") + 1] if "--sounds" in args else None
    if mode or snap or sounds:
        print(describe(save(mode, snap, sounds)))
    else:
        print(describe())
        print("Modes: tight (aggressive), balanced (nice easy cut), natural (few cuts). "
              "Snappiness 1 to 5. Sounds off, few or many.")


if __name__ == "__main__":
    main()
