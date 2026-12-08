"""Edit by what was said: find words, read the transcript with times, and cut from one phrase to another.

Usage:
    python edit_by_words.py WORDS.json show [--from 2:00 --to 4:00]
        the transcript in lines with their start times (Claude reads it to find "the part about the weather")
    python edit_by_words.py WORDS.json find "the weather"
        every place those words are said, with a few words around each
    python edit_by_words.py WORDS.json cut --from "anyway" --to "so yeah" [--after 1:30] [--dry]
        cut from the first word of the first phrase to the last word of the second phrase (both included);
        --after skips earlier places; --dry only says what it would cut
    python edit_by_words.py WORDS.json cut --from "anyway" [--words 5]
        cut just that phrase (or that many words from it)

WORDS.json comes from make_subtitles.py: run it again after every cut, so the times stay right.
A normal project: the cut removes that time from every track and closes the gap (one undo step).
A voiceover project (a Voiceover track): only the voice is silenced there; the footage never moves.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402


def norm(s):
    return [w for w in re.sub(r"[^a-z0-9' ]", " ", s.lower()).split() if w]


def clean(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


def matches(words, phrase, after=0.0):
    p = norm(phrase)
    toks = [clean(w[0]) for w in words]
    return [i for i in range(len(words) - len(p) + 1) if words[i][1] >= after and toks[i:i + len(p)] == p]


def context(words, i, n, k=6):
    a, b = max(0, i - k), min(len(words), i + n + k)
    return " ".join(("[" if j == i else "") + words[j][0] + ("]" if j == i + n - 1 else "") for j in range(a, b))


def show(words, start, end):
    line, t0 = [], None
    for k, w in enumerate(words):
        if w[1] < start or w[1] > end:
            continue
        if line and (w[1] - words[k - 1][2] > 0.6 or len(line) >= 14):
            print(f"{paths.fmt_time(t0)}  {' '.join(line)}")
            line = []
        if not line:
            t0 = w[1]
        line.append(w[0])
    if line:
        print(f"{paths.fmt_time(t0)}  {' '.join(line)}")


def edges(words, i, j):
    """Cut points: halfway into the pauses before word i and after word j (never more than 0.15 s into them)."""
    s = words[i][1]
    if i > 0:
        s = max(words[i - 1][2], s - min(0.15, (s - words[i - 1][2]) / 2))
    e = words[j][2]
    if j + 1 < len(words):
        e = min(words[j + 1][1], e + min(0.15, (words[j + 1][1] - e) / 2))
    return max(0.0, s - 0.02 if i == 0 else s), e


def silence_near(an, x, other, reach=0.3):
    """The middle of the nearest stretch of real silence (40 ms or more) within reach of x, else the quietest point."""
    m = (an.t >= x - reach) & (an.t <= x + reach)
    idx = [k for k in m.nonzero()[0] if an.rms_db[k] < an.floor + 8]
    runs, cur = [], []
    for k in idx:
        if cur and k != cur[-1] + 1:
            runs.append(cur)
            cur = []
        cur.append(k)
    if cur:
        runs.append(cur)
    runs = [r for r in runs if len(r) >= 4]
    if runs:
        return float(min(((an.t[r[0]] + an.t[r[-1]]) / 2 for r in runs), key=lambda c: abs(c - x)))
    lo, hi = sorted((x, other))
    return an.quiet_point(x, min(lo, x - 0.12), max(hi, x + 0.12), span=0.12)


def voiceover_track():
    import make_subtitles as ms
    vo = [i["track"] for i in ms.dump_items()["items"] if i["track_name"].strip().lower() in ms.VOICEOVER_NAMES]
    return vo[0] if vo else None


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    words = json.load(open(args[0], encoding="utf-8"))
    cmd = args[1]
    opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
    if cmd == "show":
        show(words, paths.parse_time(opt("--from", "0")), paths.parse_time(opt("--to", "99:59:59")))
    elif cmd == "find":
        hits = matches(words, args[2])
        n = len(norm(args[2]))
        if not hits:
            print(f'"{args[2]}" is not in the transcript. Try fewer words, or "show" to read it.')
        for i in hits:
            print(f"{paths.fmt_time(words[i][1])}  {context(words, i, n)}")
    elif cmd == "cut":
        after = paths.parse_time(opt("--after", "0"))
        frm = opt("--from")
        if not frm:
            sys.exit('Say where the cut starts: --from "first words".')
        hits = matches(words, frm, after)
        if not hits:
            sys.exit(f'"{frm}" was not found{" after " + paths.fmt_time(after) if after else ""}.')
        i = hits[0]
        if opt("--to"):
            ends = [k for k in matches(words, opt("--to"), words[i][1]) if k >= i]
            if not ends:
                sys.exit(f'"{opt("--to")}" was not found after "{frm}".')
            j = ends[0] + len(norm(opt("--to"))) - 1
        else:
            j = i + int(opt("--words", len(norm(frm)))) - 1
        j = min(j, len(words) - 1)
        s, e = edges(words, i, j)
        said = " ".join(w[0] for w in words[i:j + 1])
        if len(hits) > 1:
            print(f'Note: "{frm}" is said {len(hits)} times; this is the first one'
                  f'{" after " + paths.fmt_time(after) if after else ""}. Use --after to pick another.')
        print(f"Cut {paths.fmt_time(s)} to {paths.fmt_time(e)} ({e - s:.1f} s): \"{said}\"")
        if "--dry" in args:
            print("(nothing changed: --dry)")
            return
        vo = voiceover_track()
        if vo is not None:
            import voiceover
            voiceover.remove_spots(vo, [[s, e]])
            print("Voiceover project: the voice is silent there now; the footage did not move. One undo step.")
        else:
            import clean_clip as cc
            import fast_pass as fp
            import modes
            # keep the words around the cut whole: put each edge at the quietest point of the gap between words
            audio, _ = fp.timeline()
            an = cc.Analysis(audio)
            prev_end = words[i - 1][2] if i > 0 else 0.0
            next_start = words[j + 1][1] if j + 1 < len(words) else an.dur
            # (speech recognition often gives words no gap and puts their edges up to 0.2 s off,
            # so look 0.3 s either way for a real moment of silence)
            s = silence_near(an, words[i][1], prev_end)
            e = silence_near(an, words[j][2], next_start)
            print(f"Edges moved into the silences around the words: {paths.fmt_time(s)} to {paths.fmt_time(e)}.")
            fp.FADE = modes.current()["fade"]
            os.makedirs(fp.WORK, exist_ok=True)
            open(os.path.join(fp.WORK, "log.txt"), "a").close()
            before, after_len = fp.apply([(s, e)], f'Cut "{said[:40]}"')
            print(f"Cut from every track and the gap closed: the video is now {paths.fmt_time(after_len)}. One undo step.")
        print("Run make_subtitles.py again before the next cut, so the word times match.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
