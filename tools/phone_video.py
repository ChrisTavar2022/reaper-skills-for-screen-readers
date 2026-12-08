"""Phone videos REAPER cannot show: iPhone HDR / HEVC (and other 10-bit or HDR clips) play black in REAPER's
video window and would render black. This makes a standard copy (H.264, upright, normal colour) and swaps the
clips in the project over to it, keeping every cut, fade and effect.

Usage:
    python phone_video.py            list the clips in the open project that need converting
    python phone_video.py fix [--out FOLDER]
        convert each one (with the NVIDIA card if there is one: about a minute for 5 minutes of video) and
        swap the clips to the copies. One undo step for the swap. The original files are never changed.
        The copies go into a "Converted" folder in the project's folder (or Documents\\REAPER\\Converted
        if the project is not saved yet), named like the original with " (converted).mp4".
    python phone_video.py file IN.mov [OUT.mp4]     convert one file without touching the project

Only the first sound track is kept (iPhones add a second, spatial one that REAPER does not use).
"""
import json, os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

VIDEO_EXT = (".mov", ".mp4", ".m4v", ".mkv", ".avi", ".webm", ".mts")

LIST_LUA = '''
local out = {}
for t = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, t)
  for k = 0, reaper.CountTrackMediaItems(tr) - 1 do
    local tk = reaper.GetActiveTake(reaper.GetTrackMediaItem(tr, k))
    if tk and not reaper.TakeIsMIDI(tk) then
      local src = reaper.GetMediaItemTake_Source(tk)
      local p = reaper.GetMediaSourceParent(src)
      while p do src = p; p = reaper.GetMediaSourceParent(src) end
      local fn = reaper.GetMediaSourceFileName(src, "")
      if fn ~= "" then out[#out + 1] = fn end
    end
  end
end
write_result(reaper.GetProjectPath("") .. "\\n" .. table.concat(out, "\\n"))
'''


def probe(path):
    err = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True,
                         errors="replace").stderr
    v = re.search(r"Stream #\S+.*?Video: (\w+)[^\n]*", err)
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    return (v[0] if v else ""), (int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else 0)


def needs(path):
    """Why REAPER would show this video black, or None if it is fine."""
    if not path.lower().endswith(VIDEO_EXT) or not os.path.exists(path):
        return None
    line, _ = probe(path)
    if not line:
        return None
    why = []
    if re.search(r"Video: (hevc|h265)", line):
        why.append("HEVC")
    if re.search(r"p10|p12|10le|12le", line):
        why.append("10-bit")
    if re.search(r"arib-std-b67|smpte2084|bt2020", line):
        why.append("HDR")
    return ", ".join(why) or None


def has_nvenc():
    enc = subprocess.run([paths.ffmpeg(), "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return "h264_nvenc" in enc and bool(subprocess.run(["where", "nvidia-smi"], capture_output=True, shell=True).stdout)


def convert(src, dst):
    line, dur = probe(src)
    hdr = bool(re.search(r"arib-std-b67|smpte2084|bt2020", line))
    # HLG (iPhone HDR) is made to look right when read as normal video: convert the colours only, no tone mapping
    vf = ("zscale=tin=bt709:min=bt2020nc:pin=bt2020:t=bt709:m=bt709:p=bt709:r=tv,format=yuv420p" if hdr
          else "format=yuv420p")
    tmp = dst + ".part.mp4"
    base = [paths.ffmpeg(), "-v", "error", "-stats", "-y", "-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf]
    tail = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-color_primaries", "bt709",
            "-color_trc", "bt709", "-colorspace", "bt709", tmp]
    runs = []
    if has_nvenc():
        runs.append(["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0"])
    runs.append(["-c:v", "libx264", "-preset", "fast", "-crf", "18"])
    for enc in runs:
        t0 = time.time()
        r = subprocess.run(base + enc + tail, capture_output=True, text=True, errors="replace")
        if r.returncode == 0 and os.path.exists(tmp):
            os.replace(tmp, dst)
            return time.time() - t0, dur
    if os.path.exists(tmp):
        os.remove(tmp)
    sys.exit("Converting failed: " + r.stderr[-300:])


SWAP_LUA = '''
local map = %s
local n = 0
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
for t = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, t)
  for k = 0, reaper.CountTrackMediaItems(tr) - 1 do
    local it = reaper.GetTrackMediaItem(tr, k)
    for j = 0, reaper.CountTakes(it) - 1 do
      local tk = reaper.GetTake(it, j)
      if tk and not reaper.TakeIsMIDI(tk) then
        local src = reaper.GetMediaItemTake_Source(tk)
        local fn = reaper.GetMediaSourceFileName(src, "")
        local new = map[fn:gsub("\\\\", "/"):lower()]
        if new then
          local ns = reaper.PCM_Source_CreateFromFile(new)
          if ns then reaper.SetMediaItemTake_Source(tk, ns); n = n + 1 end
        end
      end
    end
  end
end
reaper.Main_OnCommand(40441, 0) -- rebuild peaks for selected items (harmless if none)
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock("Use converted phone video", -1)
write_result(tostring(n))
'''


def lua_table(d):
    return "{" + ", ".join(f"[{paths.lua_str(k)}] = {paths.lua_str(v)}" for k, v in d.items()) + "}"


def main():
    args = sys.argv[1:]
    if args and args[0] == "file":
        if len(args) < 2:
            sys.exit(__doc__)
        src = args[1]
        dst = args[2] if len(args) > 2 else os.path.splitext(src)[0] + " (converted).mp4"
        if os.path.exists(dst):
            sys.exit(f"{dst} already exists.")
        secs, dur = convert(src, dst)
        print(f"Converted {paths.fmt_time(dur)} of video in {secs:.0f} s: {dst}")
        return
    rows = paths.run_lua(LIST_LUA, name="phonelist").split("\n")
    proj_dir, files = rows[0], sorted(set(r for r in rows[1:] if r))
    todo = [(f, w) for f in files for w in [needs(f)] if w]
    if not todo:
        print("Every video clip in the project is in a format REAPER shows. Nothing to convert.")
        return
    if not args or args[0] != "fix":
        print(f"{len(todo)} video file{'s' if len(todo) != 1 else ''} REAPER would show black:")
        for f, why in todo:
            print(f"- {os.path.basename(f)} ({why}, {paths.fmt_time(probe(f)[1])})")
        print("Run phone_video.py fix to make standard copies and use them (the originals are not changed).")
        return
    out = args[args.index("--out") + 1] if "--out" in args else (
        os.path.join(proj_dir, "Converted") if proj_dir and os.path.isdir(proj_dir) and
        not proj_dir.lower().startswith(os.environ.get("TEMP", "~").lower()) else os.path.join(paths.DOCS, "Converted"))
    os.makedirs(out, exist_ok=True)
    mapping = {}
    for f, why in todo:
        dst = os.path.join(out, os.path.splitext(os.path.basename(f))[0] + " (converted).mp4")
        if not os.path.exists(dst):
            print(f"Converting {os.path.basename(f)} ({why}) ...", flush=True)
            secs, dur = convert(f, dst)
            print(f"  done: {paths.fmt_time(dur)} of video in {secs:.0f} s", flush=True)
        else:
            print(f"Using the copy made before: {os.path.basename(dst)}")
        mapping[f.replace("\\", "/").lower()] = dst.replace("\\", "/")
    n = paths.run_lua(SWAP_LUA % lua_table(mapping), timeout=120, name="phoneswap")
    print(f"{n} clip{'s now use' if n != '1' else ' now uses'} the converted video, with every cut kept. One undo step. "
          f"Copies are in {out}.")


if __name__ == "__main__":
    main()
