"""Video formats: one choice that sets the whole style of the edit.

Usage:
    python formats.py                  say the current format and the choices
    python formats.py podcast          choose a format (also sets the clean-up mode, snappiness and sounds)
    python formats.py --plan           the steps for the current format, one per line (for Claude)

The formats:
  podcast   Natural, minimal cuts. No sounds added. Studio voice. No zooms, no title cards, no music.
  youtube   Balanced cuts. Standard voice. Title cards for each topic, quiet background music.
            Sound effects only where you ask for them.
  social    Social media style: tight, quick cuts, a whoosh at most jump cuts, studio voice,
            quick gliding zooms at the cuts, title cards and music. For TikTok, Shorts and Reels.
  story     Calm storytelling: natural cuts, warm theater voice, a slow push-in on the picture,
            soft music. For stories, documentaries and tutorials.

Each part can still be changed on its own afterwards ("snappier", "no music", "turn off the zooms").
The format is saved in video_format.json next to the tools.
"""
import json, os, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import modes  # noqa: E402

FILE = os.path.join(TOOLS, "video_format.json")

FORMATS = {
    "podcast": {
        "label": "Podcast (natural, minimal cuts, no sounds)",
        "cleanup": "natural", "snap": 2, "sounds": "off",
        "voice": "studio", "zooms": "off", "cards": False, "music": False, "sfx": False,
    },
    "youtube": {
        "label": "YouTube (balanced cuts, title cards and music)",
        "cleanup": "balanced", "snap": 3, "sounds": "off",
        "voice": "standard", "zooms": "off", "cards": True, "music": True, "sfx": "ask",
    },
    "social": {
        "label": "Social media (quick cuts, sounds and zooms)",
        "cleanup": "tight", "snap": 5, "sounds": "many",
        "voice": "studio", "zooms": "pop", "cards": True, "music": True, "sfx": True,
    },
    "story": {
        "label": "Story (calm, warm, slow push-ins)",
        "cleanup": "natural", "snap": 1, "sounds": "off",
        "voice": "open theater", "zooms": "push", "cards": True, "music": True, "sfx": "ask",
    },
}
ALIASES = {"tiktok": "social", "shorts": "social", "reels": "social", "social media": "social", "instagram": "social",
           "standard": "youtube", "vlog": "youtube", "interview": "podcast", "talk": "podcast",
           "documentary": "story", "tutorial": "story", "cinematic": "story"}


def current():
    try:
        name = json.load(open(FILE, encoding="utf-8")).get("format")
    except (OSError, ValueError):
        name = None
    return name if name in FORMATS else None


def plan(name):
    f = FORMATS[name]
    steps = [f"Clean-up: {f['cleanup']} mode, snappiness {f['snap']}, sounds at cuts {f['sounds']}  (start-cleanup skill)",
             f"Voice sound: {f['voice']}  (voice-sound skill: voice_sound.py {f['voice']})"]
    if f["zooms"] != "off":
        steps.append(f"Zooms: {f['zooms']} after the clean-up  (zooms.py {f['zooms']})")
    steps.append("Title cards for each topic  (title-cards skill)" if f["cards"] else "No title cards unless asked")
    steps.append({True: "Sound effects at jokes and topic changes  (sound-effects skill)",
                  "ask": "Sound effects only where the user asks",
                  False: "No sound effects unless asked"}[f["sfx"]])
    steps.append("Background music  (add-music skill)" if f["music"] else "No music unless asked")
    steps.append("Final check and render  (render-video skill)")
    return steps


def main():
    args = sys.argv[1:]
    if not args or args == ["--plan"]:
        name = current()
        if not args:
            print(f"Video format: {FORMATS[name]['label']}." if name else "No video format chosen yet.")
            print("Choices:")
            for k, f in FORMATS.items():
                print(f"- {k}: {f['label']}")
            return
        if not name:
            sys.exit("No video format chosen yet.")
        for s in plan(name):
            print(s)
        return
    key = " ".join(args).lower().strip()
    name = ALIASES.get(key, key)
    if name not in FORMATS:
        sys.exit("Choose podcast, youtube, social or story.")
    f = FORMATS[name]
    json.dump({"format": name}, open(FILE, "w", encoding="utf-8"))
    modes.save(f["cleanup"], f["snap"], f["sounds"])
    print(f"Video format: {f['label']}.")
    print(modes.describe())
    print("Steps:")
    for s in plan(name):
        print("- " + s)


if __name__ == "__main__":
    main()
