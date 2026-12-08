"""Insert numbered sound effects from the library at given times (one undo step).

Usage: python add_sfx.py TIME NUMBER [TIME NUMBER ...] [--allow-overlap] [--gain DB]
  TIME is m:ss.mmm or seconds, NUMBER is from sound-index.json / the sound effects player page.
  Example: python add_sfx.py 0:31.250 12 1:05 44

Each sound goes on a track named "Sound effects" (made at -2 dB if missing), is peak-normalised
to about -11 dBFS (boost capped at +12 dB) so every sound sits at a similar level, and gets a
20 ms fade-out. A sound that would play on top of another sound effect (closer than 0.12 s) is
skipped and reported unless --allow-overlap is given: stacked sounds are hard to hear apart.
"""
import json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

GAP = 0.12


def peak_db(p):
    err = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", p, "-af", "volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace").stderr
    m = re.search(r"max_volume: (-?[\d.]+) dB", err)
    return float(m.group(1)) if m else -10.0


def existing_sounds():
    code = '''
local rows = {}
for t = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, t)
  local _, n = reaper.GetTrackName(tr)
  if n:lower() == "sound effects" then
    for i = 0, reaper.CountTrackMediaItems(tr) - 1 do
      local it = reaper.GetTrackMediaItem(tr, i)
      rows[#rows + 1] = string.format("[%.4f, %.4f]", reaper.GetMediaItemInfo_Value(it, "D_POSITION"),
        reaper.GetMediaItemInfo_Value(it, "D_LENGTH"))
    end
  end
end
write_result("[" .. table.concat(rows, ",") .. "]")
'''
    return paths.run_lua_json(code, name="sfx_list")


def plan(pairs, allow_overlap=False, extra_gain=0.0):
    """pairs: [(seconds, number, note)] -> (rows to insert, skipped messages)"""
    idx = {o["number"]: o for o in json.load(open(os.path.join(paths.SFX_DIR, "sound-index.json"), encoding="utf-8"))}
    busy = [(p, p + l) for p, l in existing_sounds()]
    rows, skipped = [], []
    for at, num, note in sorted(pairs):
        if num not in idx:
            skipped.append(f"{paths.fmt_time(at)}: there is no sound number {num}")
            continue
        o = idx[num]
        path = os.path.join(paths.SFX_DIR, o["folder"], o["file"])
        length = o.get("seconds") or 0.5
        clash = [b for b in busy if b[0] - GAP < at + length and at < b[1] + GAP]
        if clash and not allow_overlap:
            skipped.append(f"{paths.fmt_time(at)} number {num}: would play on top of the sound at "
                           f"{paths.fmt_time(clash[0][0])}")
            continue
        gain = min(12.0, -10.0 - peak_db(path)) - 1.0 + extra_gain
        rows.append((at, path, gain, f"#{num} {os.path.splitext(o['file'])[0]}", note))
        busy.append((at, at + length))
    return rows, skipped


def insert(rows, undo_name="Insert sound effects", tag=""):
    """rows: (seconds, path, gain_db, name, note). tag marks the items (P_EXT:videotools) so a tool
    can find and replace its own sounds later."""
    lines = ",\n".join("  {%.4f, %s, %.2f, %s}" % (at, paths.lua_str(paths.fwd(p)), g, paths.lua_str(n))
                       for at, p, g, n, _ in rows)
    code = '''
local TAG = %s
local list = {
%s
}
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
local tr
for t = 0, reaper.CountTracks(0) - 1 do
  local x = reaper.GetTrack(0, t)
  local _, name = reaper.GetTrackName(x)
  if name:lower() == "sound effects" then tr = x end
end
if not tr then
  local n = reaper.CountTracks(0)
  reaper.InsertTrackAtIndex(n, true)
  tr = reaper.GetTrack(0, n)
  reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", "Sound effects", true)
  reaper.SetMediaTrackInfo_Value(tr, "D_VOL", 10 ^ (-2 / 20))
end
local added = 0
for _, s in ipairs(list) do
  local src = reaper.PCM_Source_CreateFromFile(s[2])
  if src then
    local it = reaper.AddMediaItemToTrack(tr)
    local tk = reaper.AddTakeToMediaItem(it)
    reaper.SetMediaItemTake_Source(tk, src)
    reaper.GetSetMediaItemTakeInfo_String(tk, "P_NAME", s[4], true)
    reaper.SetMediaItemInfo_Value(it, "D_POSITION", s[1])
    reaper.SetMediaItemInfo_Value(it, "D_LENGTH", reaper.GetMediaSourceLength(src))
    reaper.SetMediaItemInfo_Value(it, "B_LOOPSRC", 0)
    reaper.SetMediaItemInfo_Value(it, "D_VOL", 10 ^ (s[3] / 20))
    reaper.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", 0.02)
    if TAG ~= "" then reaper.GetSetMediaItemInfo_String(it, "P_EXT:videotools", TAG, true) end
    added = added + 1
  end
end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock(%s .. " (" .. added .. ")", -1)
write_result(tostring(added))
''' % (paths.lua_str(tag), lines, paths.lua_str(undo_name))
    return int(paths.run_lua(code, name="sfx_insert"))


def main():
    args = sys.argv[1:]
    allow = "--allow-overlap" in args
    gain = 0.0
    if "--gain" in args:
        k = args.index("--gain")
        gain = float(args[k + 1])
        del args[k:k + 2]
    args = [a for a in args if a != "--allow-overlap"]
    if not args or len(args) % 2:
        sys.exit(__doc__)
    pairs = [(paths.parse_time(args[k]), int(args[k + 1]), "") for k in range(0, len(args), 2)]
    rows, skipped = plan(pairs, allow, gain)
    n = insert(rows) if rows else 0
    for at, p, g, name, _ in rows:
        print(f"{paths.fmt_time(at)} {name}")
    for s in skipped:
        print("skipped:", s)
    print(f"{n} sound effects added (one undo step)")


if __name__ == "__main__":
    main()
