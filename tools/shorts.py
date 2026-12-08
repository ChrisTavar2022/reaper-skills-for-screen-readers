"""Make a Short (TikTok, Reel) from part of a long video.

Usage:
    python shorts.py candidates WORDS.json [--min 30 --max 60]
        stretches of 30 to 60 seconds that start and end at pauses, with what is said in each,
        for Claude to pick the best (a complete thought, a strong first line, a punchline at the end)
    python shorts.py make 4:12 4:58
        open a NEW project tab with just that part, starting at 0:00: the video and voice tracks with their
        effects; title cards, captions, zooms and sound placements are left out, to be made fresh.
        The long video's project is not changed.

Then, in the new tab: make_subtitles.py, captions.py --style pop, vertical.py on --follow, title card or
sound effects if wanted, and render-video. Save the new tab under its own name when asked.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402


def quiet_breaks(words):
    """Word boundaries where the sound really dips (speech recognition often leaves no gap between words)."""
    try:
        import clean_clip as cc
        import fast_pass as fp
        audio, _ = fp.timeline()
        an = cc.Analysis(audio)
    except Exception:
        return set()
    out = set()
    for k in range(1, len(words)):
        b = (words[k - 1][2] + words[k][1]) / 2
        m = (an.t >= b - 0.2) & (an.t <= b + 0.2)
        if m.any() and (an.rms_db[m] < an.floor + 8).sum() >= 8:   # at least 80 ms of near-silence
            out.add(k)
    return out


BREAKS = None


def segments(words, gap=0.35):
    segs, cur = [], []
    for k, w in enumerate(words):
        if cur and (w[1] - words[k - 1][2] > gap or (BREAKS and k in BREAKS)):
            segs.append(cur)
            cur = []
        cur.append(w)
    if cur:
        segs.append(cur)
    return segs


def candidates(words, lo, hi):
    for gap in (0.6, 0.35, 0.2, 0.1):   # fast talkers barely pause: accept shorter breaks until there are choices
        found = pick(segments(words, gap), lo, hi)
        if len(found) >= 3:
            return found
    return found


def pick(segs, lo, hi):
    out = []
    for i in range(len(segs)):
        start = segs[i][0][1]
        for j in range(i, len(segs)):
            end = segs[j][-1][2]
            if end - start > hi:
                break
            if end - start >= lo:
                ws = [w for s in segs[i:j + 1] for w in s]
                talk = sum(w[2] - w[1] for w in ws)
                out.append((talk / (end - start), start, end, ws))
    out.sort(key=lambda c: -c[0])
    chosen = []
    for c in out:   # the busiest stretches that do not overlap
        if all(c[2] <= d[1] or c[1] >= d[2] for d in chosen):
            chosen.append(c)
        if len(chosen) == 8:
            break
    return sorted(chosen, key=lambda c: c[1])


MAKE = '''
local A, B = %f, %f
local keep = {}
for i = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, i)
  local _, name = reaper.GetTrackName(tr)
  local lname = name:lower()
  local skip = lname == "title cards" or lname == "captions" or lname == "zooms" or lname == "vertical"
    or lname == "fade" or lname == "sound effects" or lname == "title card sounds" or lname == "music"
  local has = false
  for k = 0, reaper.CountTrackMediaItems(tr) - 1 do
    local it = reaper.GetTrackMediaItem(tr, k)
    local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
    if p < B and p + reaper.GetMediaItemInfo_Value(it, "D_LENGTH") > A then has = true end
  end
  if has and not skip then
    local _, chunk = reaper.GetTrackStateChunk(tr, "", false)
    keep[#keep + 1] = chunk
  end
end
if #keep == 0 then write_result("ERR nothing") return end
reaper.Main_OnCommand(40859, 0) -- new project tab
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
for n, chunk in ipairs(keep) do
  reaper.InsertTrackAtIndex(n - 1, false)
  local tr = reaper.GetTrack(0, n - 1)
  reaper.SetTrackStateChunk(tr, chunk, false)
  -- collect first: moving an item re-sorts the track, so walking it by number would skip or repeat items
  local list = {}
  for k = 0, reaper.CountTrackMediaItems(tr) - 1 do list[#list + 1] = reaper.GetTrackMediaItem(tr, k) end
  for _, it in ipairs(list) do
    local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
    local l = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
    local tk = reaper.GetActiveTake(it)
    if p >= B or p + l <= A or not tk then
      reaper.DeleteTrackMediaItem(tr, it)
    else
      if p < A then
        local cut = A - p
        reaper.SetMediaItemTakeInfo_Value(tk, "D_STARTOFFS", reaper.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS")
          + cut * reaper.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE"))
        l = l - cut
        p = A
        reaper.SetMediaItemInfo_Value(it, "D_FADEINLEN", 0.01)
      end
      if p + l > B then
        l = B - p
        reaper.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", 0.01)
      end
      reaper.SetMediaItemInfo_Value(it, "D_POSITION", p - A)
      reaper.SetMediaItemInfo_Value(it, "D_LENGTH", l)
    end
  end
  -- volume points (ducking) move with the clip
  local env = reaper.GetTrackEnvelopeByName(tr, "Volume")
  if env then
    local pts = {}
    for k = 0, reaper.CountEnvelopePoints(env) - 1 do
      local _, t, v, sh, te = reaper.GetEnvelopePoint(env, k)
      if t >= A - 1 and t <= B + 1 then pts[#pts + 1] = {t - A, v, sh, te} end
    end
    reaper.DeleteEnvelopePointRange(env, -1000, 1e9)
    for _, q in ipairs(pts) do reaper.InsertEnvelopePoint(env, math.max(0, q[1]), q[2], q[3], q[4], false, true) end
    reaper.Envelope_SortPoints(env)
  end
end
reaper.SetEditCurPos(0, false, false)
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock("Make a Short", -1)
write_result(string.format("ok %%d %%.3f", #keep, reaper.GetProjectLength(0)))
'''


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    if args[0] == "candidates":
        words = json.load(open(args[1], encoding="utf-8"))
        global BREAKS
        BREAKS = quiet_breaks(words)
        lo = float(args[args.index("--min") + 1]) if "--min" in args else 30.0
        hi = float(args[args.index("--max") + 1]) if "--max" in args else 60.0
        found = candidates(words, lo, hi)
        if not found:
            print(f"No stretch of {lo:g} to {hi:g} seconds starts and ends at a pause. Try --min 20 or --max 90.")
        for k, (score, s, e, ws) in enumerate(found, 1):
            print(f"{k}. {paths.fmt_time(s)} to {paths.fmt_time(e)} ({e - s:.0f} s, talking {score:.0%}):")
            print("   " + " ".join(w[0] for w in ws))
    elif args[0] == "make" and len(args) >= 3:
        a, b = paths.parse_time(args[1]), paths.parse_time(args[2])
        if b <= a:
            sys.exit("The end must be after the start.")
        r = paths.run_lua(MAKE % (a, b), timeout=120, name="short")
        if r.startswith("ERR"):
            sys.exit("Nothing to copy in that stretch.")
        _, n, length = r.split()
        print(f"A new project tab has the Short: {paths.fmt_time(a)} to {paths.fmt_time(b)} of the video, now "
              f"0:00 to {paths.fmt_time(float(length))}, {n} track{'s' if n != '1' else ''}. The long video's tab is unchanged. "
              "Next: subtitles, captions, vertical, render.")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
