"""Finish a music recording: trim the silence at the start and end, add fades. Nothing inside is ever cut.

Usage:
    python music_finish.py               find the first and last note and say what it would do (changes nothing)
    python music_finish.py --apply       do it (one undo step)
    options:  --lead 0.3     seconds kept before the first note (default 0.3)
              --tail 1.5     seconds kept after the last note dies away (default 1.5)
              --fade-in 0.05 --fade-out 2.5
              --threshold -50   level in dBFS that counts as sound (default -50; raise it for a noisy room)

It listens to every track together (the same as the master), so a count-in click on its own track counts
as sound: mute that track first if it should go. Afterwards, measure the loudness (about -14 LUFS for
YouTube, true peak below -1 dB).
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

SCAN = r'''
local thr = 10 ^ (THRESHOLD / 20)
local sr = 8000
local block = 400
local first, last = nil, nil
local len = reaper.GetProjectLength(0)
for t = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, t)
  if reaper.GetMediaTrackInfo_Value(tr, "B_MUTE") == 0 and reaper.CountTrackMediaItems(tr) > 0 then
    local acc = reaper.CreateTrackAudioAccessor(tr)
    local buf = reaper.new_array(block * 2)
    local pos = 0
    while pos < len do
      buf.clear()
      reaper.GetAudioAccessorSamples(acc, sr, 2, pos, block, buf)
      local peak = 0
      local v = buf.table()
      for i = 1, #v do local a = math.abs(v[i]) if a > peak then peak = a end end
      if peak >= thr then
        if not first or pos < first then first = pos end
        if not last or pos + block / sr > last then last = pos + block / sr end
      end
      pos = pos + block / sr
    end
    reaper.DestroyAudioAccessor(acc)
  end
end
'''


def opt(args, name, default):
    return float(args[args.index(name) + 1]) if name in args else default


def main():
    args = sys.argv[1:]
    lead, tail = opt(args, "--lead", 0.3), opt(args, "--tail", 1.5)
    fin, fout = opt(args, "--fade-in", 0.05), opt(args, "--fade-out", 2.5)
    thr = opt(args, "--threshold", -50.0)
    apply = "--apply" in args
    lua = SCAN.replace("THRESHOLD", f"({thr:.1f})") + '''
if not first then write_result("silent") return end
local s = math.max(0, first - %f)
local e = math.min(len, last + %f)
if not %s then
  write_result(string.format("plan|%%.3f|%%.3f|%%.3f|%%.3f", first, last, s, len - e))
  return
end
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
local cut_end = len - e
-- the end first, so the start trim does not move it
if cut_end > 0.01 then
  reaper.GetSet_LoopTimeRange(true, false, e, len + 1, false)
  reaper.Main_OnCommand(40201, 0)
end
if s > 0.01 then
  reaper.GetSet_LoopTimeRange(true, false, 0, s, false)
  reaper.Main_OnCommand(40201, 0)
end
reaper.GetSet_LoopTimeRange(true, false, 0, 0, false)
local newlen = reaper.GetProjectLength(0)
for i = 0, reaper.CountMediaItems(0) - 1 do
  local it = reaper.GetMediaItem(0, i)
  local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
  local l = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
  -- items that start before the first note (it now sits at `lead` seconds)
  if p < %f + 0.05 then reaper.SetMediaItemInfo_Value(it, "D_FADEINLEN", %f) end
  if p + l > newlen - 0.01 then reaper.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", math.min(%f, l * 0.5)) end
end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock("Trim and fade the music recording", -1)
write_result(string.format("done|%%.3f|%%.3f|%%.3f", s, cut_end, newlen))
''' % (lead, tail, "true" if apply else "false", lead, fin, fout)
    r = paths.run_lua(lua, timeout=300, name="musicfin")
    if r == "silent":
        sys.exit("No sound found above the threshold. Is a track muted, or is the threshold too high?")
    kind, *v = r.split("|")
    v = [float(x) for x in v]
    if kind == "plan":
        first, last, s, cut_end = v
        print(f"First note at {paths.fmt_time(first)}, last sound dies away at {paths.fmt_time(last)}.")
        print(f"Would trim {s:.1f} s from the start and {cut_end:.1f} s from the end, with a {fin:.2f} s fade in "
              f"and a {fout:.1f} s fade out. Run with --apply to do it.")
    else:
        s, cut_end, newlen = v
        print(f"Trimmed {s:.1f} s from the start and {cut_end:.1f} s from the end, faded in and out. "
              f"The recording is now {paths.fmt_time(newlen)} long. One undo step. Next: measure the loudness.")


if __name__ == "__main__":
    main()
