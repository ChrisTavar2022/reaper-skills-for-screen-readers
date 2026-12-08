"""Fast-paced clean-up pass over the whole edited timeline (run after the per-clip clean-up).

Usage: python fast_pass.py [KEEP_GAP] [--plan-only]

What it cuts, the pause it leaves (KEEP_GAP) and the fade at joins follow the clean-up mode
(python modes.py: tight, balanced or natural, snappiness 1 to 5), and so do the automatic
whooshes at the biggest jump cuts (sounds off, few or many).

Rounds, applied in REAPER one undo step each, until nothing is left (at most 4):
  - breaths: unvoiced, quieter than speech, not bright hiss (an "s" in a word), and speech
    recognition hears nothing or only a stock phrase it invents for noise ("Thank you.")
  - ums and uhs (first round): only those heard as fillers both with and without an "um" hint;
    on an already-cut timeline Whisper invents fillers at the joins, so one listen is not enough
  - throat clearing, coughs and similar noises between pauses, when two listens hear no words
  - every noise or um cut is first tried on the few seconds around it: if removing it changes
    the real words heard there (a word ending can sound like "um" on its own), it is kept
  - pauses: every silence (plus any breath or filler in it) is shortened to KEEP_GAP (0.15 s)
Gaps are found from the sound, not from Whisper's word timings, which run together on edits.
Cuts are made with REAPER's "remove contents of time selection" (all tracks ripple), from the
end backwards, with 12 ms fades at each join. Writes jobs/fast_pass/summary.txt.
"""
import json, os, re, subprocess, sys, time

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import clean_clip as cc  # noqa: E402
import modes  # noqa: E402
import paths  # noqa: E402
import make_subtitles as ms  # noqa: E402

SR = cc.SR
WORK = os.path.join(BASE, "jobs", "fast_pass")
NOT_SPEECH = {"thankyou", "thanks", "thanksforwatching", "thanksforlistening", "bye", "byebye", "goodbye",
              "peace", "oof", "shh", "imsorry", "excuseme", "seeyou", "alright", "yeah", "you", "hmm", "ah", "oh"}
OK_PLAIN = {"", "bye", "thankyou", "thanks", "seeyounexttime"}
FILLER_HINT = "Hmm. Ahh. Uh. Um. Mm. Erm. Ah."


def log(msg):
    print(msg, flush=True)
    with open(os.path.join(WORK, "log.txt"), "a", encoding="utf-8") as f:
        f.write(msg + "\n")


FADE = 0.012  # fade at each join; set from the snappiness in main()
AVOID = []  # (start, end) of items on other tracks (sound effects, music); cuts must not touch them


def timeline():
    data = ms.dump_items()
    items = [i for i in data["items"] if not i["mute"] and not i["track_mute"] and os.path.exists(i["file"])]
    if not items:
        sys.exit("No clips in the project.")
    track = ms.speech_track(items)
    AVOID[:] = [(i["position"], i["position"] + i["length"]) for i in items if i["track"] != track]
    items = [i for i in items if i["track"] == track]
    total = max(i["position"] + i["length"] for i in items)
    return ms.build_audio(items, total)[:int(total * SR)], total


def find_breaths(model, an, quiet):
    audio = an.audio
    flags = (~quiet) & (an.rms_db < an.speech - 6) & (an.voiced < 0.5)
    out = []
    for i, j in cc.runs_of(flags, an.t, bridge=3):
        a, b = an.t[i], an.t[j]
        if not (0.15 <= b - a <= 1.3):
            continue
        seg = audio[int(a * SR):int(b * SR)]
        level = 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)
        sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
        fq = np.fft.rfftfreq(len(seg), 1 / SR)
        bright = sp[fq > 4000].sum() / (sp.sum() + 1e-12)
        if level > an.speech - 7 or bright > 0.45:
            continue
        text, nsp = cc.snippet_text(model, audio, a, b, pad_silence=True)
        letters = re.sub(r"[^a-z0-9]", "", text.lower())
        if letters == "" or (letters in NOT_SPEECH and nsp >= 0.7):
            out.append((a - 0.015, b + 0.015))
    return out


NOISE_WORDS = {"", "ahem", "hm", "hmm", "mm", "mmm", "cough", "coughs", "coughing", "clearsthroat",
               "clearingthroat", "throatclearing", "clearthroat", "ugh", "uh", "um", "ah", "eh"}
NOISE_HINT = "Ahem. (coughs) (clears throat) Hm."


def noise_text(text):
    """Letters of what was heard, ignoring sound labels such as (coughs) or [clears throat]."""
    labels = " ".join(re.findall(r"[\(\[\*]([^\)\]\*]*)[\)\]\*]", text))
    words = re.sub(r"[\(\[\*][^\)\]\*]*[\)\]\*]", " ", text)
    return re.sub(r"[^a-z0-9]", "", words.lower()), re.sub(r"[^a-z]", "", labels.lower())


def real_words(model, clip):
    segs = list(model.transcribe(clip, language="en", beam_size=5, condition_on_previous_text=False,
                                 without_timestamps=True)[0])
    words = [cc.norm(x) for s in segs for x in s.text.split()]
    return [w for w in words if w and w not in cc.FILLERS]


def loses_words(model, audio, a, b, around=1.5):
    """True if removing a..b changes the real words heard in the seconds around it.
    A word ending heard on its own can sound like "um"; this catches that."""
    i0, i1, j0, j1 = int(max(0, a - around) * SR), int(a * SR), int(b * SR), int(min(len(audio) / SR, b + around) * SR)
    full = audio[i0:j1]
    xf = min(int(0.012 * SR), i1 - i0, j1 - j0)
    head, tail = audio[i0:i1].copy(), audio[j0:j1].copy()
    if xf > 0:
        w = np.linspace(0, 1, xf, dtype=np.float32)
        head[-xf:] = head[-xf:] * (1 - w) + tail[:xf] * w
        tail = tail[xf:]
    return real_words(model, full) != real_words(model, np.concatenate([head, tail]))


def find_noises(model, an, quiet):
    """Throat clearing, coughs and similar short noises standing on their own between pauses.
    Kept only if two listens (with and without a hint) both hear no real words in them."""
    out = []
    for i, j in cc.runs_of(~quiet, an.t, bridge=2):
        a, b = an.t[i], an.t[j]
        if not (0.15 <= b - a <= 1.2):
            continue
        seg = an.audio[int(a * SR):int(b * SR)]
        if 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9) < an.speech - 20:
            continue  # faint: breaths and room noise are handled elsewhere
        heard = []
        for prompt in (None, NOISE_HINT):
            text, _ = cc.snippet_text(model, an.audio, a - 0.03, b + 0.03, prompt=prompt, pad_silence=True)
            words, labels = noise_text(text)
            heard.append(words in NOISE_WORDS or (labels and words in NOISE_WORDS))
        if all(heard) and not loses_words(model, an.audio, a - 0.02, b + 0.02):
            out.append((a - 0.02, b + 0.02))
    return out


def find_fillers(model, an):
    prompt = "Umm, so, uh, I was like, hmm, you know, uh, erm... Okay, um, let me, uh, think."
    segs, _ = model.transcribe(an.audio, language="en", word_timestamps=True, initial_prompt=prompt,
                               vad_filter=False, condition_on_previous_text=False, beam_size=5)
    words = [{"start": w.start, "end": w.end, "word": w.word} for s in segs for w in s.words]
    with open(os.path.join(WORK, "transcript.txt"), "w", encoding="utf-8") as f:
        f.write("".join(w["word"] for w in words).strip() + "\n")
    out = []
    for w in words:
        if cc.norm(w["word"]) not in cc.FILLERS:
            continue
        a, b = w["start"], w["end"]
        p, _ = cc.snippet_text(model, an.audio, a - 0.05, b + 0.05, prompt=FILLER_HINT, pad_silence=True)
        q, _ = cc.snippet_text(model, an.audio, a - 0.05, b + 0.05, pad_silence=True)
        p = [cc.norm(x) for x in p.split() if cc.norm(x)]
        q = [cc.norm(x) for x in q.split() if cc.norm(x)]
        if p and all(x in cc.FILLERS for x in p) and (all(x in cc.FILLERS for x in q) or "".join(q) in OK_PLAIN):
            s_, e_ = an.quiet_point(a, a - 0.06, a + 0.04), an.quiet_point(b, b - 0.04, b + 0.08)
            if not loses_words(model, an.audio, s_, e_):
                out.append((s_, e_))
    return out


HUM_HINT = "Hmm, so, uh, I was like, hmm, mm, you know, um... Okay, hmm, let me, uh, think. Mm."


def filler_count(model, clip):
    segs = model.transcribe(clip, language="en", beam_size=5, initial_prompt=FILLER_HINT,
                            condition_on_previous_text=False, without_timestamps=True)[0]
    return sum(cc.norm(x) in cc.FILLERS for s in segs for x in s.text.split())


def find_hums(model, an):
    """Hmms, mms and ums anywhere in the timeline, including ones the plain transcript skips.
    A cut is kept only if both listens hear a filler there, no real word is lost, and the
    filler is actually gone afterwards (the cut is widened a little if it is not)."""
    audio, total = an.audio, len(an.audio) / SR
    cands = []
    for a in np.arange(0, total, 25.0):
        clip = audio[int(a * SR):int(min(total, a + 30) * SR)]
        segs, _ = model.transcribe(clip, language="en", word_timestamps=True, initial_prompt=HUM_HINT,
                                   vad_filter=False, condition_on_previous_text=False, beam_size=5)
        cands += [(a + w.start, a + w.end) for s in segs for w in s.words if cc.norm(w.word) in cc.FILLERS]
    cands.sort()
    out = []
    for a, b in cands:
        if out and a < out[-1][1] + 0.1:
            continue
        if b - a < 0.05 or any(x - 0.05 < b and a < y + 0.05 for x, y in AVOID):
            continue
        p, _ = cc.snippet_text(model, audio, a - 0.05, b + 0.05, prompt=FILLER_HINT, pad_silence=True)
        q, _ = cc.snippet_text(model, audio, a - 0.05, b + 0.05, pad_silence=True)
        p = [cc.norm(x) for x in p.split() if cc.norm(x)]
        q = [cc.norm(x) for x in q.split() if cc.norm(x)]
        if not (p and all(x in cc.FILLERS for x in p) and (all(x in cc.FILLERS for x in q) or "".join(q) in OK_PLAIN)):
            log(f"  skipped {a:.2f}: heard {' '.join(p)!r} / {' '.join(q)!r}")
            continue
        s0, e0 = an.quiet_point(a, a - 0.06, a + 0.04), an.quiet_point(b, b - 0.04, b + 0.08)
        before = filler_count(model, audio[int(max(0, s0 - 1.5) * SR):int((e0 + 1.5) * SR)])
        for widen in (0.0, 0.08, 0.16):
            s_ = an.quiet_point(s0 - widen, s0 - widen - 0.03, s0 - widen + 0.03) if widen else s0
            e_ = an.quiet_point(e0 + widen, e0 + widen - 0.03, e0 + widen + 0.03) if widen else e0
            if any(x - 0.05 < e_ and s_ < y + 0.05 for x, y in AVOID) or loses_words(model, audio, s_, e_):
                log(f"  skipped {a:.2f}: a word would be lost (widen {widen})")
                break
            i0, i1 = int(max(0, s_ - 1.5) * SR), int((e_ + 1.5) * SR)
            joined = np.concatenate([audio[i0:int(s_ * SR)], audio[int(e_ * SR):i1]])
            if filler_count(model, joined) < before:
                out.append((s_, e_))
                log(f"hmm/um at {s_:.2f}-{e_:.2f} ({' '.join(p)})")
                break
        else:
            log(f"  skipped {a:.2f}: still heard after cutting")
    return out


VERBATIM = "I- I- I was, uh, gonna, gonna say that, that, um, it's- it's not not like that. Hmm. Mm."
OK_REPEATS = {"bye", "very", "no", "yeah", "ha", "haha", "really", "go", "knock", "had"}


def dedup(words):
    out = []
    for w in words:
        if not out or out[-1] != w:
            out.append(w)
    return out


def verbatim_words(model, audio, prompt=VERBATIM):
    """Word timings over the whole timeline in 30 s windows that overlap by 5 s; each window
    keeps only its middle part so no word is counted twice."""
    total = len(audio) / SR
    starts = list(np.arange(0, total, 25.0))
    words = []
    for k, a in enumerate(starts):
        clip = audio[int(a * SR):int(min(total, a + 30) * SR)]
        segs, _ = model.transcribe(clip, language="en", word_timestamps=True, initial_prompt=prompt,
                                   vad_filter=False, condition_on_previous_text=False, beam_size=5)
        lo = 0.0 if k == 0 else 2.5
        hi = 1e9 if k == len(starts) - 1 else 27.5
        for x in segs:
            for w in x.words:
                if lo <= w.start < hi:
                    words.append({"start": a + w.start, "end": a + w.end, "word": w.word.strip()})
    return words


def find_stutters(model, an, words):
    """Repeated words and cut-off starts ("I I", "not not", "acc- accessible"), with ums between
    allowed. The first copy goes; the cut is kept only if the words heard around it are the same
    apart from the repeat."""
    audio = an.audio
    out = []
    n = len(words)
    for i in range(n - 1):
        a = cc.norm(words[i]["word"])
        if not a or a in cc.FILLERS or a in OK_REPEATS:
            continue
        j = i + 1
        while j < n and cc.norm(words[j]["word"]) in cc.FILLERS and words[j]["start"] - words[i]["end"] < 1.5:
            j += 1
        if j >= n:
            continue
        b = cc.norm(words[j]["word"])
        partial = words[i]["word"].endswith("-") and len(a) < len(b) and b.startswith(a)
        if not (a == b or partial) or words[j]["start"] - words[i]["start"] > 2.0:
            continue
        s0 = an.quiet_point(words[i]["start"], words[i]["start"] - 0.06, words[i]["start"] + 0.02)
        e0 = an.quiet_point(words[j]["start"], words[j]["start"] - 0.06, words[j]["start"] + 0.02)
        r = cc.protect(an, s0, e0, tail=0.015, attack=0.02) or (s0, e0)
        if r[1] - r[0] < 0.06 or any(x - 0.05 < r[1] and r[0] < y + 0.05 for x, y in AVOID):
            log(f"  stutter at {words[i]['start']:.2f} ({a} {b}) kept: no room to cut")
            continue
        s_, e_ = r
        i0, i1 = int(max(0, s_ - 1.5) * SR), int(min(len(audio) / SR, e_ + 1.5) * SR)
        full = real_words(model, audio[i0:i1])
        cut = real_words(model, np.concatenate([audio[i0:int(s_ * SR)], audio[int(e_ * SR):i1]]))
        if dedup(full) == dedup(cut) and len(cut) <= len(full):
            out.append((s_, e_))
            log(f"stutter at {s_:.2f}-{e_:.2f} ({words[i]['word']} {words[j]['word']})")
        else:
            log(f"  stutter at {s_:.2f} ({a} {b}) kept: words would change")
    return out


def find_gap_hums(model, an, words):
    """Hmms and mms the transcript leaves out: voiced, dull (little above 1 kHz) sound of 0.15 to
    1.5 s sitting in a gap between words, heard as nothing or a filler on its own."""
    audio = an.audio
    hop = an.hop / SR
    out = []
    spans = [(w["start"], w["end"]) for w in words if cc.norm(w["word"]) not in cc.FILLERS]
    gaps = [(spans[k][1], spans[k + 1][0]) for k in range(len(spans) - 1) if spans[k + 1][0] - spans[k][1] >= 0.18]
    for g0, g1 in gaps:
        m = (an.t > g0 + 0.02) & (an.t < g1 - 0.02)
        idx = np.where(m)[0]
        if len(idx) < 15:
            continue
        flags = (an.rms_db[idx] > an.floor + 10) & (an.voiced[idx] > 0.5)
        for i, j in cc.runs_of(flags, an.t[idx], bridge=3):
            a, b = an.t[idx[i]] - hop, an.t[idx[j]] + hop
            if not 0.15 <= b - a <= 1.5:
                continue
            x = audio[int(a * SR):int(b * SR)]
            F = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
            f = np.fft.rfftfreq(len(x), 1 / SR)
            if F[f > 1000].sum() / (F.sum() + 1e-12) > 0.15:
                continue
            p, _ = cc.snippet_text(model, audio, a - 0.03, b + 0.03, prompt=FILLER_HINT, pad_silence=True)
            q, _ = cc.snippet_text(model, audio, a - 0.03, b + 0.03, pad_silence=True)
            p = [cc.norm(y) for y in p.split() if cc.norm(y)]
            q = [cc.norm(y) for y in q.split() if cc.norm(y)]
            if not (all(y in cc.FILLERS for y in p) and (all(y in cc.FILLERS for y in q) or "".join(q) in OK_PLAIN)):
                continue
            r = cc.protect(an, an.quiet_point(a, a - 0.05, a + 0.02), an.quiet_point(b, b - 0.02, b + 0.05))
            if not r or any(xx - 0.05 < r[1] and r[0] < yy + 0.05 for xx, yy in AVOID):
                continue
            if loses_words(model, audio, r[0], r[1]):
                continue
            out.append(r)
            log(f"hidden hmm at {r[0]:.2f}-{r[1]:.2f} ({' '.join(p) or 'no words'})")
    return out


def disfluencies(model, an):
    words = verbatim_words(model, an.audio)
    plain = verbatim_words(model, an.audio, prompt=None)
    st = find_stutters(model, an, words)
    for c in find_stutters(model, an, plain):
        if not any(c[0] < y and x < c[1] for x, y in st):
            st.append(c)
    return find_hums(model, an) + find_gap_hums(model, an, words) + st


def plan(an, quiet, breaths, fillers, keep, min_pause=0.0):
    """Pauses (with any breaths and fillers in them) longer than min_pause are cut down to `keep`."""
    gone = quiet | an.mask(breaths) | an.mask(fillers)
    cuts = []
    for i, j in cc.runs_of(gone, an.t, bridge=2):
        a, b = an.t[i], an.t[j]
        if b - a <= keep + 0.08 or b - a < min_pause:
            continue
        s = an.quiet_point(a + keep / 2, a + 0.03, a + keep / 2 + 0.03, span=0.03)
        e = an.quiet_point(b - keep / 2, b - keep / 2 - 0.03, b - 0.03, span=0.03)
        if e - s >= 0.06:
            cuts.append([s, e])
    # Breaths and fillers right against speech go too, leaving no gap.
    for a, b in breaths + fillers:
        if not any(c[0] <= a + 0.03 and c[1] >= b - 0.03 for c in cuts):
            cuts.append([max(0.0, a), b])
    cuts.sort()
    merged = []
    for c in cuts:
        if merged and c[0] <= merged[-1][1] + 0.03:
            merged[-1][1] = max(merged[-1][1], c[1])
        else:
            merged.append(c)
    return merged


def pause_note(settings, keep):
    m = settings.get("pass_pause_min", 0.0)
    if m >= 60:
        return "pauses left as they were"
    if m > 0:
        return f"pauses over {m:.1f} s tightened to {keep:.2f} s"
    return f"pauses tightened to {keep:.2f} s"


def apply(cuts, label):
    rows = ",\n".join(f"  {{{s:.4f}, {e:.4f}}}" for s, e in cuts)
    done = os.path.join(WORK, "applied.txt")
    lua = f"""local cuts = {{
{rows}
}}
local FADE = {FADE:.3f}
local before = reaper.GetProjectLength(0)
local cur = reaper.GetCursorPosition()
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
local shift = 0
for k = #cuts, 1, -1 do
  local s, e = cuts[k][1], cuts[k][2]
  reaper.GetSet_LoopTimeRange(true, false, s, e, false)
  reaper.Main_OnCommand(40201, 0) -- remove contents of time selection, moving later items
  if e <= cur then shift = shift + (e - s) end
  for t = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, t)
    for i = 0, reaper.CountTrackMediaItems(tr) - 1 do
      local it = reaper.GetTrackMediaItem(tr, i)
      local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
      local l = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
      if math.abs(p + l - s) < 0.002 then reaper.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", FADE) end
      if math.abs(p - s) < 0.002 then reaper.SetMediaItemInfo_Value(it, "D_FADEINLEN", FADE) end
    end
  end
end
reaper.GetSet_LoopTimeRange(true, false, 0, 0, false)
reaper.SetEditCurPos(math.max(0, cur - shift), false, false)
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock({json.dumps(label)}, -1)
local f = io.open({json.dumps(done.replace(os.sep, "/"))}, "w")
f:write(string.format("%.3f %.3f", before, reaper.GetProjectLength(0)))
f:close()
"""
    path = os.path.join(WORK, "apply.lua")
    open(path, "w", encoding="utf-8").write(lua)
    if os.path.exists(done):
        os.remove(done)
    subprocess.Popen([ms.REAPER, "-nonewinst", path])
    for _ in range(240):
        if os.path.exists(done):
            return [float(x) for x in open(done).read().split()]
        time.sleep(0.5)
    sys.exit("REAPER did not finish applying the cuts. A dialog may be open in REAPER.")


def timeline_joins():
    """Every jump cut in the edited video, from the clips on the speech track: (time, seconds removed).
    Covers cuts from every step (clip clean-up, this pass, cuts made by hand)."""
    data = ms.dump_items()
    items = [i for i in data["items"] if not i["mute"] and os.path.exists(i["file"])]
    if not items:
        return []
    track = ms.speech_track(items)
    clips = sorted([i for i in items if i["track"] == track], key=lambda i: i["position"])
    joins = []
    for a, b in zip(clips, clips[1:]):
        if os.path.normcase(a["file"]) != os.path.normcase(b["file"]):
            continue
        removed = b["offset"] - (a["offset"] + a["length"] * (a["rate"] or 1.0))
        if removed > 0.05:
            joins.append((b["position"], removed))
    return joins


def add_cut_sounds(joins, settings):
    """A quick whoosh at the biggest jump cuts, spaced out, never on top of another sound."""
    rule = modes.SOUNDS.get(settings["sounds"])
    if not rule:
        return "no automatic sounds"
    import random
    import add_sfx
    idx_path = os.path.join(paths.SFX_DIR, "sound-index.json")
    if not os.path.exists(idx_path):
        return "no sound effects library yet, so no sounds were added"
    idx = json.load(open(idx_path, encoding="utf-8"))
    quick = [o["number"] for o in idx if o["folder"].lower() in ("quick transitions", "whooshes and transitions")
             and 0.15 <= (o.get("seconds") or 9) <= 1.0]
    if not quick:
        return "no quick whooshes in the library, so no sounds were added"
    chosen = []
    for t, w in sorted(joins, key=lambda j: -j[1]):
        if w < rule["min_cut"] or t < 1.0:
            continue
        if all(abs(t - c) >= rule["spacing"] for c in chosen):
            chosen.append(t)
    rnd = random.Random(len(chosen))
    pairs, last = [], None
    for t in sorted(chosen):
        num = rnd.choice([q for q in quick if q != last] or quick)
        last = num
        pairs.append((max(0.0, t - 0.15), num, "jump cut"))
    rows, skipped = add_sfx.plan(pairs)
    if rows:
        add_sfx.insert(rows, f"Whooshes at jump cuts ({len(rows)})", tag="cuts")
    return f"{len(rows)} whooshes added at jump cuts" + (f", {len(skipped)} skipped to avoid other sounds" if skipped else "")


def main():
    settings = modes.current()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    keep = float(args[0]) if args else settings["gap"]
    global FADE
    FADE = settings["fade"]
    plan_only = "--plan-only" in sys.argv
    hums_only = "--hums-only" in sys.argv
    os.makedirs(WORK, exist_ok=True)
    open(os.path.join(WORK, "log.txt"), "w").close()
    t0 = time.time()
    cc.setup_cuda()
    from faster_whisper import WhisperModel
    try:
        model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    except Exception:
        model = WhisperModel("large-v3", device="cpu", compute_type="int8")

    totals = {"breaths": 0, "noises": 0, "fillers": 0, "cuts": 0, "seconds": 0.0}
    start_len = None
    for rnd in range(1, 5):
        audio, length = timeline()
        start_len = start_len or length
        an = cc.Analysis(audio)
        quiet = an.rms_db < an.floor + 6
        fillers = find_fillers(model, an) if rnd == 1 and not hums_only and settings["pass_fillers"] else []
        dis = disfluencies(model, an) if rnd == 1 and not hums_only and settings["pass_hmms_and_stutters"] else []
        if hums_only:
            fillers, breaths, noises, quiet = (disfluencies(model, an) if rnd == 1 else []), [], [], np.zeros_like(quiet)
            cuts = []
            for a, b in sorted(fillers):
                if cuts and a < cuts[-1][1] + 0.02:
                    cuts[-1] = (cuts[-1][0], max(cuts[-1][1], b))
                else:
                    cuts.append((a, b))
            log(f"round {rnd}: {len(cuts)} hmms, ums and stutters")
            if not cuts or plan_only:
                break
            before, after = apply(cuts, f"Remove hmms, ums and stutters ({len(cuts)})")
            totals["fillers"] += len(cuts); totals["cuts"] += len(cuts); totals["seconds"] += before - after
            break
        breaths = [b for b in find_breaths(model, an, quiet) if not loses_words(model, an.audio, b[0], b[1])] \
            if settings["pass_breaths"] else []
        noises = find_noises(model, an, quiet) if settings["pass_noises"] else []
        log("noises: " + ", ".join(f"{a:.2f}-{b:.2f}" for a, b in noises))
        planned = plan(an, quiet, breaths + noises, fillers, keep, settings.get("pass_pause_min", 0.0))
        cuts = sorted([c for c in (cc.protect(an, a, b) for a, b in planned) if c] + dis)
        merged = []
        for a, b in cuts:
            if merged and a < merged[-1][1] + 0.02:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        cuts = merged
        log(f"word-ending check: {len(planned)} planned, {len(cuts)} kept")
        secs = sum(e - s for s, e in cuts)
        big = [c for c in cuts if c[1] - c[0] > 3.0]
        if big or secs > 0.15 * length:
            log(f"STOPPED: round {rnd} would remove {secs:.1f} s ({len(big)} cuts over 3 s, first at {big[0][0]:.1f} s). "
                "The timeline may have gaps or overlaps; check it before running again." if big else
                f"STOPPED: round {rnd} would remove {secs:.1f} s, over 15% of the video. Check the timeline first.")
            sys.exit(1)
        log(f"round {rnd}: {len(breaths)} breaths, {len(noises)} throat clears or coughs, {len(fillers)} ums/uhs, {len(dis)} hmms and stutters, {len(cuts)} cuts, {secs:.1f} s")
        if not cuts or plan_only:
            break
        before, after = apply(cuts, f"Fast-paced clean-up, round {rnd} ({len(cuts)} cuts)")
        totals["breaths"] += len(breaths)
        totals["noises"] += len(noises)
        totals["fillers"] += len(fillers)
        totals["cuts"] += len(cuts)
        totals["seconds"] += before - after
        if len(cuts) <= 2:
            break
    sounds = "" if plan_only or hums_only else add_cut_sounds(timeline_joins(), settings) + ". "
    summary = (f"{settings['label']} mode, snappiness {settings['snap']} of 5. "
               f"Whole-video pass: {totals['breaths']} breaths, {totals['noises']} throat clears or coughs and {totals['fillers']} ums or uhs removed, pauses "
               f"{pause_note(settings, keep)}; {totals['cuts']} cuts in {rnd} rounds removing {totals['seconds']:.1f} s. "
               f"Length {start_len:.1f} -> {start_len - totals['seconds']:.1f} s. {sounds}Took {time.time() - t0:.0f} s. "
               f"Undo: Ctrl+Z once per round" + (", and once for the whooshes." if "whooshes added" in sounds and not sounds.startswith("0 ") else "."))
    log(summary)
    open(os.path.join(WORK, "summary.txt"), "w", encoding="utf-8").write(summary + "\n")


if __name__ == "__main__":
    main()
