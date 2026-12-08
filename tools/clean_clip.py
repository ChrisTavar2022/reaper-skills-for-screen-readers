"""Plan an automatic speech clean-up for one clip.

Usage: python clean_clip.py SOURCE OFFSET LENGTH WORKDIR

Looks at SOURCE from OFFSET for LENGTH seconds and writes WORKDIR/plan.lua with:
  cuts   - {start, end} pairs in source seconds: filler words (um, uh, hmm, ah),
           repeated words, long pauses and breaths
  gain_db - volume change that brings the clip to the level the voice chain expects
  summary - one line describing what was found
Progress goes to WORKDIR/status.txt; on failure WORKDIR/error.txt is written.
"""
import glob, json, os, re, site, subprocess, sys, time, traceback

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modes  # noqa: E402

SR = 16000
FILLERS = {"um", "umm", "uh", "uhh", "er", "erm", "uhm", "hmm", "hm", "mm", "mmm", "ah", "ahh",
           "eh", "ehm", "uhhuh", "mhm"}
EMPHASIS = {"very", "really", "so", "no", "yes", "yeah", "go", "bye", "ha", "haha", "more", "much",
            "many", "far", "too", "now", "come", "please", "okay", "ok"}
HALLUCINATIONS = {"", "thankyou", "thanks", "thanksforwatching", "you", "bye", "hmm", "ah", "oh", "uh",
                  "hey", "yeah", "okay"}
MODE = modes.current()  # tight, balanced or natural, and the snappiness (python modes.py)
MAX_PAUSE, KEEP_PAUSE = MODE["max_pause"], MODE["keep_pause"]
UM_UH = {"um", "umm", "uh", "uhh", "er", "erm", "uhm"}
CUT_WORDS = UM_UH if MODE.get("only_um_uh") else FILLERS  # natural mode keeps hmms and ahs
# The voice chain was tuned on a clip measuring -25.7 LUFS, giving -14.3 LUFS out.
CHAIN_INPUT_LUFS = -25.4

norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())


def setup_cuda():
    for sp in site.getsitepackages():
        for d in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
            os.add_dll_directory(d)
            os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def load_segment(path, offset, length):
    cmd = [ffmpeg(), "-nostdin", "-v", "error", "-ss", str(offset), "-t", str(length), "-i", path,
           "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def measure_lufs(path, offset, length):
    cmd = [ffmpeg(), "-nostdin", "-hide_banner", "-ss", str(offset), "-t", str(length), "-i", path,
           "-vn", "-af", "ebur128=framelog=quiet", "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stderr
    m = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", err)
    return float(m[-1]) if m else None


class Analysis:
    def __init__(self, audio):
        self.audio = audio
        self.dur = len(audio) / SR
        hop, win = 160, 480
        self.hop = hop
        nf = (len(audio) - win) // hop
        fr = np.lib.stride_tricks.sliding_window_view(audio, win)[::hop][:nf]
        self.nf = nf
        self.rms_db = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
        fz = fr - fr.mean(1, keepdims=True)
        ac = np.fft.irfft(np.abs(np.fft.rfft(fz, n=1024)) ** 2)[:, :241]
        self.voiced = ac[:, 40:201].max(1) / (ac[:, 0] + 1e-12)
        self.t = (np.arange(nf) * hop + win / 2) / SR
        self.rms10 = np.sqrt(np.convolve(audio ** 2, np.ones(160) / 160, mode="same"))
        self.floor = np.percentile(self.rms_db, 10)
        self.speech = np.percentile(self.rms_db[self.voiced > 0.6], 50) if (self.voiced > 0.6).any() else -30

    def quiet_point(self, x, lo, hi, span=0.06):
        a, b = max(lo, x - span, 0), min(hi, x + span, self.dur)
        i, j = int(a * SR), int(b * SR)
        if j - i < 16:
            return x
        return (i + int(np.argmin(self.rms10[i:j]))) / SR

    def mask(self, regions, pad=0.0):
        m = np.zeros(self.nf, bool)
        for s, e in regions:
            m |= (self.t >= s - pad) & (self.t <= e + pad)
        return m


# Word-ending protection: a cut may only start once the previous word has fully died away
# (TAIL seconds of near-silence just before the cut) and must stop before the next word
# begins (ATTACK seconds of near-silence just before where the audio resumes).
TAIL, ATTACK, QUIET_DB = 0.04, 0.03, 8.0


def protect(an, s, e, tail=None, attack=None):
    """Return a safe (s, e) inside the requested cut, or None if no safe cut exists."""
    def quiet(a, b):
        m = (an.t >= a) & (an.t <= b)
        return bool(m.any()) and bool((an.rms_db[m] < an.floor + QUIET_DB).all())
    step = 0.005
    tail = TAIL if tail is None else tail
    attack = ATTACK if attack is None else attack
    while s < e and not quiet(s - tail, s):
        s += step
    while e > s and not quiet(e - attack, e):
        e -= step
    return (s, e) if e - s >= 0.04 else None


def runs_of(flags, t, bridge=3):
    out, i, n = [], 0, len(flags)
    while i < n:
        if flags[i]:
            j = i
            while j + 1 < n and (flags[j + 1] or flags[j + 2:j + 2 + bridge].any()):
                j += 1
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def snippet_text(model, audio, a, b, prompt=None, pad_silence=False):
    clip = audio[int(max(0, a) * SR):int(b * SR)]
    if pad_silence:
        z = np.zeros(int(0.2 * SR), np.float32)
        clip = np.concatenate([z, clip, z])
    segs = list(model.transcribe(clip, language="en", beam_size=5, initial_prompt=prompt,
                                 condition_on_previous_text=False, without_timestamps=True)[0])
    text = " ".join(s.text for s in segs).strip()
    nsp = max([s.no_speech_prob for s in segs], default=1.0)
    return text, nsp


def plan(model, an, words, status):
    cuts = []
    W = words
    n = len(W)

    # 1. Filler words Whisper wrote down, with the dead air around them.
    i = 0
    while i < n and MODE["fillers"]:
        if norm(W[i]["word"]) in CUT_WORDS:
            j = i
            while j + 1 < n and norm(W[j + 1]["word"]) in CUT_WORDS:
                j += 1
            prev_end = W[i - 1]["end"] if i > 0 else 0.0
            next_start = W[j + 1]["start"] if j + 1 < n else an.dur
            gap = next_start - prev_end
            keep = min(KEEP_PAUSE, max(0.12, gap * 0.3))
            s = an.quiet_point(prev_end + keep / 2, prev_end, W[i]["start"])
            e = an.quiet_point(next_start - keep / 2, W[j]["end"], next_start)
            if e - s > 0.08:
                cuts.append((s, e, "filler"))
            i = j + 1
        else:
            i += 1

    real = [w for w in W if norm(w["word"]) and norm(w["word"]) not in FILLERS]

    # 2. Long pauses, trimmed to a natural gap.
    for a, b in zip(real, real[1:]):
        gap = b["start"] - a["end"]
        if gap > MAX_PAUSE:
            s = an.quiet_point(a["end"] + KEEP_PAUSE / 2, a["end"], b["start"])
            e = an.quiet_point(b["start"] - KEEP_PAUSE / 2, a["end"], b["start"])
            if e - s > 0.15:
                cuts.append((s, e, "pause"))

    # 3. Repeated words ("I I I can't" -> "I can't"): keep the last one.
    i = 0
    while MODE["repeats"] and i < len(real) - 1:
        j = i
        while j + 1 < len(real) and norm(real[j + 1]["word"]) == norm(real[i]["word"]):
            j += 1
        if j > i and norm(real[i]["word"]) not in EMPHASIS:
            s0, e0 = real[i]["start"], real[j]["start"]
            if e0 - s0 < 0.08:
                e0 = max(real[i]["end"], s0 + 0.15)
            cuts.append((an.quiet_point(s0, s0 - 0.06, s0 + 0.02), an.quiet_point(e0, e0 - 0.04, e0 + 0.03), "repeat"))
        i = j + 1 if j > i else i + 1

    # 4. Fillers Whisper left out: voiced sounds outside every word, confirmed one by one.
    status("Checking for hidden ums and hmms")
    inword = an.mask([(w["start"], w["end"]) for w in real], 0.03)
    done = an.mask([(s, e) for s, e, _ in cuts])
    cand = []
    for lvl, vth, minlen in ((16, 0.55, 0.15), (20, 0.5, 0.12)):
        flags = (~inword) & (~done) & (an.rms_db > an.speech - lvl) & (an.voiced > vth)
        for i, j in runs_of(flags, an.t, bridge=4):
            a, b = an.t[i], an.t[j]
            if b - a >= minlen and not any(a < cb and b > ca for ca, cb in cand):
                cand.append((a, b))
    starts = np.array([w["start"] for w in real]) if real else np.array([0.0])
    ends = np.array([w["end"] for w in real]) if real else np.array([0.0])
    for a, b in (sorted(cand) if MODE["hidden_fillers"] else []):
        text, _ = snippet_text(model, an.audio, a - 0.12, b + 0.12, prompt="Hmm. Ahh. Uh. Um. Mm. Erm. Ah.")
        toks = [norm(x) for x in text.split() if norm(x)]
        if not toks or not all(x in FILLERS for x in toks):
            continue
        k = np.searchsorted(ends, a + 0.03) - 1
        prev_end = ends[k] if k >= 0 else 0.0
        nk = np.searchsorted(starts, b - 0.03)
        next_start = starts[nk] if nk < len(starts) else an.dur
        s = an.quiet_point(a - 0.04, max(prev_end + 0.02, a - 0.1), a)
        e = an.quiet_point(b + 0.04, b, min(next_start - 0.02, b + 0.1))
        if e - s > 0.1:
            cuts.append((s, e, "filler"))

    # 5. Breaths: airy, unvoiced, quieter than speech, next to a pause. Confirmed one by one.
    status("Finding breaths")
    done = an.mask([(s, e) for s, e, _ in cuts], 0.02)
    quiet = an.rms_db < an.floor + 6
    flags = (~done) & (~quiet) & (an.rms_db < an.speech - 6) & (an.voiced < 0.45)
    for i, j in (runs_of(flags, an.t, bridge=2) if MODE["breaths"] else []):
        a, b = an.t[i], an.t[j]
        if not (0.12 <= b - a <= 1.2):
            continue
        if not (quiet[max(0, i - 35):i].any() or quiet[j + 1:j + 36].any()):
            continue
        # Real breaths are soft and mid-range. "s"/"sh" sounds are bright and louder, "h" sounds
        # at word starts are louder, nasal hums are dull: none of those are cut.
        seg = an.audio[int(a * SR):int(b * SR)]
        level = 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)
        sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
        fq = np.fft.rfftfreq(len(seg), 1 / SR)
        centroid = (sp * fq).sum() / (sp.sum() + 1e-12)
        bright = sp[fq > 4000].sum() / (sp.sum() + 1e-12)
        if level > an.speech - 17 or bright > 0.25 or not (900 <= centroid <= 3200):
            continue
        text, nsp = snippet_text(model, an.audio, a, b, pad_silence=True)
        letters = re.sub(r"[^a-z]", "", text.lower())
        if letters == "" or (letters in HALLUCINATIONS and nsp > 0.75):
            cuts.append((a - 0.01, b + 0.01, "breath"))

    # Merge overlaps.
    cuts.sort()
    merged = []
    for s, e, r in cuts:
        s, e = max(0.0, s), min(an.dur, e)
        if e - s < 0.05:
            continue
        if merged and s <= merged[-1][1] + 0.06:
            merged[-1][1] = max(merged[-1][1], e)
            merged[-1][2].add(r)
        else:
            merged.append([s, e, {r}])
    return merged


def main():
    src, offset, length, work = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    t0 = time.time()

    def status(msg):
        with open(os.path.join(work, "status.txt"), "w", encoding="utf-8") as f:
            f.write(msg)

    try:
        setup_cuda()
        from faster_whisper import WhisperModel
        status("Measuring loudness")
        lufs = measure_lufs(src, offset, length)
        audio = load_segment(src, offset, length)
        an = Analysis(audio)
        status("Loading speech recognition")
        try:
            model = WhisperModel("large-v3", device="cuda", compute_type="float16")
        except Exception:
            model = WhisperModel("large-v3", device="cpu", compute_type="int8")
        status("Transcribing")
        prompt = "Umm, so, uh, I was like, hmm, you know, uh, erm... Okay, um, let me, uh, think."
        segs, _ = model.transcribe(audio, language=None, word_timestamps=True, initial_prompt=prompt,
                                   vad_filter=False, condition_on_previous_text=False, beam_size=5)
        words, text = [], []
        for seg in segs:
            text.append(seg.text)
            words += [{"start": w.start, "end": w.end, "word": w.word} for w in seg.words]
        with open(os.path.join(work, "transcript.txt"), "w", encoding="utf-8") as f:
            f.write("".join(text).strip() + "\n")
        cuts = plan(model, an, words, status)
        safe = []
        for c_s, c_e, c_r in cuts:
            r = protect(an, c_s, c_e)
            if r:
                safe.append((r[0], r[1], c_r))
        with open(os.path.join(work, "protect.txt"), "w", encoding="utf-8") as f:
            f.write(f"{len(cuts)} planned, {len(safe)} kept, {sum(e - s for s, e, _ in cuts) - sum(e - s for s, e, _ in safe):.2f} s left in for word endings\n")
        cuts = safe

        counts = {}
        for _, _, rs in cuts:
            for r in rs:
                counts[r] = counts.get(r, 0) + 1
        removed = sum(e - s for s, e, _ in cuts)
        gain = 0.0 if lufs is None else max(-20.0, min(20.0, CHAIN_INPUT_LUFS - lufs))
        names = [("filler", "filler word"), ("repeat", "repeated word"), ("breath", "breath"), ("pause", "long pause")]
        parts = [f"{counts[k]} {label}{'' if counts[k] == 1 else 's'}" for k, label in names if counts.get(k)]
        summary = (f"{MODE['label']} mode. Removed {', '.join(parts) if parts else 'nothing'}: {removed:.1f} seconds in {len(cuts)} cut{'' if len(cuts) == 1 else 's'}. "
                   f"Clip was {'unknown' if lufs is None else f'{lufs:.1f}'} LUFS, volume changed by {gain:+.1f} dB. "
                   f"Took {time.time() - t0:.0f} seconds.")
        with open(os.path.join(work, "cuts.json"), "w", encoding="utf-8") as f:
            json.dump([{"start": s + offset, "end": e + offset, "why": sorted(r)} for s, e, r in cuts], f, indent=1)
        lua = ["return {", f"  gain_db = {gain:.3f},", f"  summary = {json.dumps(summary)},", "  cuts = {"]
        lua += [f"    {{{s + offset:.4f}, {e + offset:.4f}}}," for s, e, _ in cuts]
        lua += ["  },", "}"]
        tmp = os.path.join(work, "plan.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(lua) + "\n")
        os.replace(tmp, os.path.join(work, "plan.lua"))
        status("Done")
    except Exception:
        with open(os.path.join(work, "error.txt"), "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())


if __name__ == "__main__":
    main()
