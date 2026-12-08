"""Slow motion, freeze frames and slow-motion replays on the video.

Usage:
    python speed.py slow 1:20 1:25 [--rate 0.5] [--mute]
        play 1:20 to 1:25 at half speed (the video gets longer by that much); the sound keeps its pitch,
        --mute silences the footage there (good under a voiceover)
    python speed.py freeze 2:10 [--for 3]
        hold the picture at 2:10 for 3 seconds (silent), then carry on
    python speed.py replay 1:20 1:25 [--rate 0.5] [--sound]
        right after 1:25, show 1:20 to 1:25 again in slow motion (silent unless --sound)
    python speed.py fast 3:00 3:40 [--rate 2]
        speed a slow part up (the video gets shorter)

Everything after the change moves along with it, on every track, so do speed changes before adding music
and sound effects, and before recording a voiceover. One undo step each.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

HELPERS = '''
local function video_track()
  -- the top track with a video file on it
  for i = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, i)
    for k = 0, reaper.CountTrackMediaItems(tr) - 1 do
      local tk = reaper.GetActiveTake(reaper.GetTrackMediaItem(tr, k))
      if tk and not reaper.TakeIsMIDI(tk) then
        local src = reaper.GetMediaItemTake_Source(tk)
        local t = reaper.GetMediaSourceType(src, "")
        if t == "VIDEO" then return tr end
      end
    end
  end
end
local function item_at(tr, t)
  for k = 0, reaper.CountTrackMediaItems(tr) - 1 do
    local it = reaper.GetTrackMediaItem(tr, k)
    local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
    if p <= t + 0.0005 and t < p + reaper.GetMediaItemInfo_Value(it, "D_LENGTH") - 0.0005 then return it end
  end
end
local function split_at(tr, t)
  local it = item_at(tr, t)
  if it and math.abs(reaper.GetMediaItemInfo_Value(it, "D_POSITION") - t) > 0.0005 then reaper.SplitMediaItem(it, t) end
end
local function insert_space(a, len)
  reaper.GetSet_LoopTimeRange(true, false, a, a + len, false)
  reaper.Main_OnCommand(40200, 0) -- insert empty space at time selection, moving later items on every track
  reaper.GetSet_LoopTimeRange(true, false, 0, 0, false)
end
local function copy_item(tr, it, pos, len, srcpos, rate, vol)
  local _, chunk = reaper.GetItemStateChunk(it, "", false)
  chunk = chunk:gsub("\\n%s*I?GUID [^\\n]*", "")
  local new = reaper.AddMediaItemToTrack(tr)
  reaper.SetItemStateChunk(new, chunk, false)
  reaper.SetMediaItemInfo_Value(new, "D_POSITION", pos)
  reaper.SetMediaItemInfo_Value(new, "D_LENGTH", len)
  reaper.SetMediaItemInfo_Value(new, "D_FADEINLEN", 0)
  reaper.SetMediaItemInfo_Value(new, "D_FADEOUTLEN", 0)
  local tk = reaper.GetActiveTake(new)
  reaper.SetMediaItemTakeInfo_Value(tk, "D_STARTOFFS", srcpos)
  reaper.SetMediaItemTakeInfo_Value(tk, "D_PLAYRATE", rate)
  reaper.SetMediaItemTakeInfo_Value(tk, "B_PPITCH", 1)
  reaper.SetMediaItemTakeInfo_Value(tk, "D_VOL", vol)
  return new
end
local function source_time(it, t)
  local tk = reaper.GetActiveTake(it)
  return reaper.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS")
    + (t - reaper.GetMediaItemInfo_Value(it, "D_POSITION")) * reaper.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE")
end
local tr = video_track()
if not tr then write_result("ERR no video") return end
'''


def run(body, label):
    lua = HELPERS + '''
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
''' + body + '''
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock(%s, -1)
write_result(string.format("ok %%.3f", reaper.GetProjectLength(0)))''' % paths.lua_str(label)
    r = paths.run_lua(lua, name="speed")
    if r.startswith("ERR"):
        sys.exit("There is no video clip in the project.")
    return float(r.split()[1])


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    cmd = args[0]
    opt = lambda k, d: float(args[args.index(k) + 1]) if k in args else d
    if cmd in ("slow", "fast", "replay"):
        if len(args) < 3:
            sys.exit(__doc__)
        a, b = paths.parse_time(args[1]), paths.parse_time(args[2])
        if b <= a:
            sys.exit("The end must be after the start.")
    if cmd in ("slow", "fast"):
        rate = opt("--rate", 0.5 if cmd == "slow" else 2.0)
        if not 0.1 <= rate <= 4:
            sys.exit("The speed must be between 0.1 (ten times slower) and 4 (four times faster).")
        new_len = (b - a) / rate
        body = '''
local a, b, rate, newlen = %f, %f, %f, %f
split_at(tr, a)
split_at(tr, b)
if newlen > b - a then insert_space(b, newlen - (b - a)) end
local it = item_at(tr, a)
if not it then write_result("ERR no video") return end
local tk = reaper.GetActiveTake(it)
reaper.SetMediaItemTakeInfo_Value(tk, "D_PLAYRATE", reaper.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE") * rate)
reaper.SetMediaItemTakeInfo_Value(tk, "B_PPITCH", 1)
reaper.SetMediaItemInfo_Value(it, "D_LENGTH", newlen)
if %s then reaper.SetMediaItemTakeInfo_Value(tk, "D_VOL", 0) end
if newlen < b - a then
  reaper.GetSet_LoopTimeRange(true, false, a + newlen, b, false)
  reaper.Main_OnCommand(40201, 0) -- remove the leftover time on every track, closing the gap
  reaper.GetSet_LoopTimeRange(true, false, 0, 0, false)
end''' % (a, b, rate, new_len, "true" if "--mute" in args else "false")
        total = run(body, f"{'Slow motion' if rate < 1 else 'Speed up'} {paths.fmt_time(a)} to {paths.fmt_time(b)}")
        word = "slowed to" if rate < 1 else "sped up to"
        print(f"{paths.fmt_time(a)} to {paths.fmt_time(b)} {word} {rate:g}x speed: that part now lasts {new_len:.1f} s. "
              f"The video is {paths.fmt_time(total)}. One undo step.")
    elif cmd == "freeze":
        t = paths.parse_time(args[1])
        dur = opt("--for", 3.0)
        body = '''
local t, dur = %f, %f
local src_it = item_at(tr, t) or item_at(tr, t - 0.05)
if not src_it then write_result("ERR no video") return end
local srcpos = source_time(src_it, math.min(t, reaper.GetMediaItemInfo_Value(src_it, "D_POSITION") + reaper.GetMediaItemInfo_Value(src_it, "D_LENGTH") - 0.05))
split_at(tr, t)
insert_space(t, dur)
copy_item(tr, src_it, t, dur, srcpos, 0.01, 0)''' % (t, dur)
        total = run(body, f"Freeze frame at {paths.fmt_time(t)}")
        print(f"The picture holds still at {paths.fmt_time(t)} for {dur:g} seconds, silent. "
              f"The video is {paths.fmt_time(total)}. One undo step.")
    elif cmd == "replay":
        rate = opt("--rate", 0.5)
        dur = (b - a) / rate
        body = '''
local a, b, rate, dur = %f, %f, %f, %f
local src_it = item_at(tr, a)
if not src_it then write_result("ERR no video") return end
local srcpos = source_time(src_it, a)
local tk = reaper.GetActiveTake(src_it)
local baserate = reaper.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE")
split_at(tr, b)
insert_space(b, dur)
copy_item(tr, src_it, b, dur, srcpos, baserate * rate, %s)''' % (a, b, rate, dur, "1" if "--sound" in args else "0")
        total = run(body, f"Slow-motion replay of {paths.fmt_time(a)} to {paths.fmt_time(b)}")
        print(f"After {paths.fmt_time(b)}, {paths.fmt_time(a)} to {paths.fmt_time(b)} plays again at {rate:g}x speed "
              f"({dur:.1f} s, {'with' if '--sound' in args else 'without'} its sound). The video is {paths.fmt_time(total)}. "
              "One undo step. A whoosh before it helps (sound-effects).")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
