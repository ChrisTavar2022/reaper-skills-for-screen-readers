"""Make an SRT subtitle file for the current REAPER project, timed to the edited video.

Usage: python make_subtitles.py OUTPUT.srt [TRACK]

Asks REAPER to list its clips, rebuilds the speech track's audio exactly as edited
(no render needed), transcribes it and writes readable caption lines.
TRACK (0-based) is the speech track; by default the track with the most clip time.
"""
import glob, json, os, re, site, subprocess, sys, time

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import paths  # noqa: E402
REAPER = paths.REAPER
SR = 16000
MAX_LINE, MAX_CUE_SECONDS, MAX_GAP = 42, 6.0, 0.7
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def dump_items():
    """Every media item in the open project (track, item, position, length, offset, rate, file, ...)."""
    code = open(os.path.join(BASE, "dump_items.lua"), encoding="utf-8").read()
    return json.loads(paths.run_lua(code, timeout=60, name="items"))


def build_audio(items, total):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    buf = np.zeros(int(total * SR) + SR, np.float32)
    for it in items:
        if abs(it["rate"] - 1) > 1e-4:
            print("skipping a clip with changed speed at", round(it["position"], 2))
            continue
        cmd = [ff, "-nostdin", "-v", "error", "-ss", f"{it['offset']:.6f}", "-t", f"{it['length']:.6f}",
               "-i", it["file"], "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
        a = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True, creationflags=NOWIN).stdout, np.float32)
        s = int(round(it["position"] * SR))
        a = a[:max(0, len(buf) - s)]
        buf[s:s + len(a)] += a
    return buf


def cues_from(words):
    cues, cur = [], []

    def text_of(ws):
        return "".join(w["word"] for w in ws).strip()

    def flush():
        if cur:
            cues.append((cur[0]["start"], cur[-1]["end"], text_of(cur)))
            cur.clear()

    for w in words:
        if cur:
            gap = w["start"] - cur[-1]["end"]
            too_long = len(text_of(cur + [w])) > MAX_LINE * 2 or w["end"] - cur[0]["start"] > MAX_CUE_SECONDS
            if gap > MAX_GAP or too_long:
                flush()
        cur.append(w)
        if re.search(r"[.!?]$", w["word"].strip()) and len(text_of(cur)) > 15:
            flush()
    flush()

    out = []
    for i, (s, e, t) in enumerate(cues):
        e = max(e, s + 1.0)  # keep each caption up at least a second
        if i + 1 < len(cues):
            e = min(e, cues[i + 1][0] - 0.05)
        out.append((s, e, wrap(t)))
    return out


def wrap(t):
    if len(t) <= MAX_LINE:
        return t
    words = t.split()
    best, best_diff = None, 1e9
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        if len(a) <= MAX_LINE + 6 and len(b) <= MAX_LINE + 6 and abs(len(a) - len(b)) < best_diff:
            best, best_diff = a + "\n" + b, abs(len(a) - len(b))
    return best or t


def stamp(x):
    ms = int(round(x * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


VOICEOVER_NAMES = ("voiceover", "voice over", "voice-over", "narration")


def speech_track(items):
    """The speech track: a track named Voiceover (or Narration) if it has clips; otherwise the one with the
    most cleaned clip time, else the most clip time.
    Never a track named Music, Sound effects, Title cards or Fade, never files from the music or sound folders."""
    vo = [i["track"] for i in items if i["track_name"].strip().lower() in VOICEOVER_NAMES]
    if vo:
        return vo[0]
    skip_dirs = tuple(os.path.normcase(d) for d in (paths.SFX_DIR, paths.MUSIC_DIR))
    cands = [i for i in items if i["track_name"].strip().lower() not in ("music", "sound effects", "title cards", "fade", "zooms", "captions", "vertical")
             and not os.path.normcase(i["file"]).startswith(skip_dirs)] or items
    per, clean = {}, {}
    for i in cands:
        per[i["track"]] = per.get(i["track"], 0) + i["length"]
        if i["cleaned"]:
            clean[i["track"]] = clean.get(i["track"], 0) + i["length"]
    pick = clean or per
    return max(pick, key=pick.get)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out = sys.argv[1]
    data = dump_items()
    items = [i for i in data["items"] if not i["mute"] and not i["track_mute"] and os.path.exists(i["file"])]
    if not items:
        sys.exit("No audio or video clips found in the project.")
    if len(sys.argv) > 2:
        track = int(sys.argv[2])
    else:
        track = speech_track(items)
    items = [i for i in items if i["track"] == track]
    total = max(i["position"] + i["length"] for i in items)
    print(f"track {track + 1}: {len(items)} clips, {total:.1f} s", flush=True)
    audio = build_audio(items, total)

    for sp in site.getsitepackages():
        for d in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
            os.add_dll_directory(d)
            os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]
    from faster_whisper import WhisperModel
    try:
        model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    except Exception:
        model = WhisperModel("large-v3", device="cpu", compute_type="int8")
    segs, info = model.transcribe(audio, word_timestamps=True, beam_size=5, vad_filter=True,
                                  condition_on_previous_text=True)
    words = [{"start": w.start, "end": w.end, "word": w.word} for s in segs for w in s.words]
    cues = cues_from(words)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for n, (s, e, t) in enumerate(cues, 1):
            f.write(f"{n}\n{stamp(s)} --> {stamp(e)}\n{t}\n\n")
    words_out = os.path.splitext(out)[0] + ".words.json"
    json.dump([[w["word"].strip().lower().strip(".,!?\"'"), round(w["start"], 3), round(w["end"], 3)]
               for w in words], open(words_out, "w", encoding="utf-8"))
    if not words:
        print(f"No speech found on track {track + 1} ({total:.0f} s). If you do talk in this video, the sound on that"
              " track may be mostly game or music: record your microphone on its own track (in OBS, a second audio"
              " track) and put it on its own REAPER track, or name the track Voiceover so the tools use it.")
    print(f"{len(cues)} captions written to {out}")
    print(f"word times (for title cards and sound effects) written to {words_out}")


if __name__ == "__main__":
    main()
