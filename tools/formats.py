"""Video formats: one choice that sets the whole style of the edit.

Usage:
    python formats.py                  say the current format and the choices
    python formats.py podcast          choose a format (also sets the clean-up mode, snappiness and sounds)
    python formats.py --plan           the steps for the current format, one per line (for Claude)

The formats:
  podcast     Natural, minimal cuts. No sounds added. Studio voice. No zooms, no title cards, no music.
  youtube     Balanced cuts. Standard voice. Title cards for each topic, quiet background music.
              Sound effects only where you ask for them.
  commentary  YouTube commentary: snappy balanced cuts, a whoosh at the biggest cuts, studio voice,
              punch-ins at the cuts, sound effects at the jokes, title cards and quiet music.
  social      Social media style: tight, quick cuts, a whoosh at most jump cuts, studio voice,
              quick gliding zooms at the cuts, title cards and music. For TikTok, Shorts and Reels.
  vlog        Minimal clean-up: the words are left alone, but breaths, coughs and throat clearing are
              cut quickly and only long pauses are shortened. Standard voice, cards and music.
  gameplay    Only coughs and throat clearing are cut; pauses are kept because the game keeps going.
              No noise remover (it would treat the game sound as noise), cards, no extra music.
  music       A music recording: never cut. Silence trimmed at the ends, fades, loudness.
  voiceover   You talk over footage (sports, jiu-jitsu, vlogs, tutorials): the footage is never cut, your
              voice is recorded on a Voiceover track and cleaned on its own, the footage ducks under it.
  story       Calm storytelling: natural cuts, warm theater voice, a slow push-in on the picture,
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
        "label": "Social media (quick cuts, sounds, zooms and captions on the video)",
        "cleanup": "tight", "snap": 5, "sounds": "many",
        "voice": "studio", "zooms": "pop", "cards": True, "music": True, "sfx": True,
    },
    "commentary": {
        "label": "YouTube commentary (snappy balanced cuts, sound effects at jokes, cards, quiet music)",
        "cleanup": "balanced", "snap": 4, "sounds": "few",
        "voice": "studio", "zooms": "punch", "cards": True, "music": True, "sfx": True,
    },
    "vlog": {
        "label": "Vlog (minimal clean-up, quick cuts on breaths and throat clearing)",
        "cleanup": "light", "snap": 3, "sounds": "off",
        "voice": "standard", "zooms": "off", "cards": True, "music": True, "sfx": "ask",
    },
    "gameplay": {
        "label": "Gameplay (only coughs and throat clearing cut, game sound untouched)",
        "cleanup": "gameplay", "snap": 3, "sounds": "off",
        "voice": "off", "zooms": "off", "cards": True, "music": False, "sfx": "ask",
    },
    "music": {
        "label": "Music recording (no cuts at all; trimmed ends, fades and loudness only)",
        "cleanup": None, "snap": None, "sounds": None,
        "voice": "off", "zooms": "off", "cards": False, "music": False, "sfx": False,
    },
    "voiceover": {
        "label": "Voiceover (you talk over footage: sports, jiu-jitsu, vlogs, tutorials; the footage is never cut)",
        "cleanup": None, "snap": None, "sounds": None,
        "voice": "studio", "zooms": "off", "cards": True, "music": "ask", "sfx": "ask",
    },
    "story": {
        "label": "Story (calm, warm, slow push-ins)",
        "cleanup": "natural", "snap": 1, "sounds": "off",
        "voice": "open theater", "zooms": "push", "cards": True, "music": True, "sfx": "ask",
    },
}
ALIASES = {"blog": "vlog", "vlogs": "vlog", "video blog": "vlog", "daily vlog": "vlog",
           "gaming": "gameplay", "game": "gameplay", "lets play": "gameplay", "let's play": "gameplay", "stream": "gameplay",
           "song": "music", "music recording": "music", "cover": "music", "singing": "music", "band": "music",
           "youtube commentary": "commentary", "reaction": "commentary", "review": "commentary", "rant": "commentary",
           "tiktok": "social", "shorts": "social", "reels": "social", "social media": "social", "instagram": "social",
           "standard": "youtube", "interview": "podcast", "talk": "podcast",
           "documentary": "story", "tutorial": "story", "cinematic": "story",
           "voice over": "voiceover", "voice-over": "voiceover", "narration": "voiceover", "narrate": "voiceover",
           "breakdown": "voiceover", "jiu-jitsu": "voiceover", "jiu jitsu": "voiceover", "jujitsu": "voiceover",
           "bjj": "voiceover", "sports": "voiceover", "sports breakdown": "voiceover", "talk over": "voiceover"}


def current():
    try:
        name = json.load(open(FILE, encoding="utf-8")).get("format")
    except (OSError, ValueError):
        name = None
    return name if name in FORMATS else None


def plan(name):
    f = FORMATS[name]
    if name == "voiceover":
        steps = ["If the user wants the footage itself shortened (slow parts cut), do that with them first, "
                 "before recording, because cutting later would cut the voice too",
                 "Set up the Voiceover track under the footage, armed to record  (voiceover skill: voiceover.py setup)",
                 "The user records, in as many pieces as they like (headphones on)",
                 "Clean the voice only: ums, breaths and coughs become silence; the footage never moves  (voiceover.py clean)"]
    elif f["cleanup"]:
        steps = [f"Clean-up: {f['cleanup']} mode, snappiness {f['snap']}, sounds at cuts {f['sounds']}  (start-cleanup skill)"]
    else:
        steps = ["No clean-up and no cuts: music is never cut. Trim the silence before the first note and after the "
                 "last one, with a short fade in and a 2.5 s fade out  (music_finish.py, then music_finish.py --apply)"]
    if name == "gameplay":
        steps.append("Voice sound: none by default, because the noise remover would also treat game sound as noise. "
                     "If the voice is on its own track (for example OBS with separate tracks), offer voice_sound.py standard on that track")
    elif name == "music":
        steps.append("No noise remover or voice tone: they would change the music. Loudness: about -14 LUFS, "
                     "true peak below -1 dB (a limiter on the master if needed)")
    else:
        steps.append(f"Voice sound: {f['voice']}  (voice-sound skill: voice_sound.py {f['voice']})")
    if name == "voiceover":
        steps.append("Turn the footage's own sound down while the user talks  (voiceover.py duck; --amount 8 to 20 dB)")
    if f["zooms"] != "off":
        steps.append(f"Zooms: {f['zooms']} after the clean-up  (zooms.py {f['zooms']})")
    steps.append("Title cards for each topic  (title-cards skill)" if f["cards"] else "No title cards unless asked")
    steps.append({True: "Sound effects at jokes and topic changes  (sound-effects skill)",
                  "ask": "Sound effects only where the user asks",
                  False: "No sound effects unless asked"}[f["sfx"]])
    steps.append({True: "Background music  (add-music skill)", "ask": "Ask whether they want quiet background music",
                  False: "No music unless asked"}[f["music"]])
    if name == "social":
        steps.append("Captions on the video, the spoken word lit up, after the last cut and make_subtitles.py  "
                     "(captions.py VIDEO.words.json --style pop)")
        steps.append("If the recording is widescreen: make it vertical 9:16 (vertical.py on --focus where the face is; "
                     "for gameplay with a facecam, vertical.py split --cam x,y,w,h). Look at a frame first to choose")
    elif name in ("commentary", "gameplay", "vlog", "voiceover"):
        steps.append("Offer captions on the video (captions.py VIDEO.words.json --style subtitle, or pop), and a vertical "
                     "Shorts version (vertical.py) if they want one")
    steps.append("Final check and render  (render-video skill)")
    return steps


def main():
    args = sys.argv[1:]
    if args and args[0] == "--plan":
        args = ["--plan"]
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
        sys.exit("Choose " + ", ".join(FORMATS) + ".")
    f = FORMATS[name]
    json.dump({"format": name}, open(FILE, "w", encoding="utf-8"))
    print(f"Video format: {f['label']}.")
    if f["cleanup"]:
        modes.save(f["cleanup"], f["snap"], f["sounds"])
        print(modes.describe())
    print("Steps:")
    for s in plan(name):
        print("- " + s)


if __name__ == "__main__":
    main()
