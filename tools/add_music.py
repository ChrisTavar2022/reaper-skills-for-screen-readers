"""Add background music under the whole video, timed to it, with fades and a fade to black.

Usage: python add_music.py SONG.mp3 [--under DB] [--fade-in S] [--fade-out S] [--tail S | --no-tail] [--replace]

  --under DB    how far below the voice the music sits, in loudness (default 19; 16 is louder, 22 quieter)
  --fade-in S   music fade-in seconds (default 2)
  --fade-out S  music fade-out seconds at the very end (default 5)
  --tail S      seconds of silent ending added after the speech (default 3.4): the last moment of the
                video is slowed right down with its sound muted, so the goodbye is never cut off while
                the picture fades to black and the music fades out. --no-tail fades the last 1.5 s instead.
  --replace     remove an earlier Music track, ending and fade first

What it does (one undo step):
  - a "Music" track at the bottom with the song from 0:00, cut at the end of the video (never longer)
  - track volume set from the song's measured loudness, so the music is about DB under a -14 LUFS voice
  - a "Fade" video track at the top that fades the picture to black (item fades only fade sound)
Run it after the clean-up and the fast-paced pass: cuts made later would put the music out of step.
"""
import os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import video_fx  # noqa: E402
import make_subtitles as ms  # noqa: E402

VOICE_LUFS = -14.0


def song_lufs(path):
    err = subprocess.run([paths.ffmpeg(), "-hide_banner", "-t", "180", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace").stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return float(m[-1]) if m else -14.0


def opt(args, name, default):
    if name in args:
        k = args.index(name)
        v = float(args[k + 1])
        del args[k:k + 2]
        return v
    return default


def main():
    args = sys.argv[1:]
    under = opt(args, "--under", 19.0)
    fade_in = opt(args, "--fade-in", 2.0)
    fade_out = opt(args, "--fade-out", 5.0)
    tail = opt(args, "--tail", 3.4)
    if "--no-tail" in args:
        tail = 0.0
        args.remove("--no-tail")
    replace = "--replace" in args
    args = [a for a in args if a != "--replace"]
    if len(args) != 1 or not os.path.exists(args[0]):
        sys.exit(__doc__)
    song = os.path.abspath(args[0])

    data = ms.dump_items()
    items = [i for i in data["items"] if os.path.exists(i["file"])]
    track = ms.speech_track(items)
    speech = sorted([i for i in items if i["track"] == track], key=lambda i: i["position"])
    last = speech[-1]
    video_end = last["position"] + last["length"]
    lufs = song_lufs(song)
    vol = max(-40.0, min(6.0, VOICE_LUFS - under - lufs))
    piece = 0.0
    if tail > 0:
        piece = min(0.34, last["length"])
    final_end = video_end + tail
    fade_pic = (tail - 0.4) if tail > 0 else 1.5
    # position and length are filled in inside REAPER, once the real end is known
    fade_chunk = video_fx.item_chunk(0, 0, "Fade to black", video_fx.fill(video_fx.FADE_CODE, fade=f"{fade_pic:.3f}"))
    fade_chunk = fade_chunk.replace("POSITION 0.000000", "POSITION @POS@").replace("LENGTH 0.000000", "LENGTH @LEN@")
    code = video_fx.LUA_TRACK_HELPERS + '''
local REPLACE = %s
local SPEECH = %d
local SONG = %s
local VIDEO_END, TAIL, PIECE, FINAL_END = %.6f, %.6f, %.6f, %.6f
local FADE_IN, FADE_OUT, VOL = %.3f, %.3f, %.3f
local FADE_CHUNK = %s
if find_track("Music") and not REPLACE then
  error("There is already a Music track. Use --replace to swap the song.")
end
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
local sp = reaper.GetTrack(0, SPEECH)
if find_track("Music") then reaper.DeleteTrack(find_track("Music")) end
if REPLACE then
  for i = reaper.CountTrackMediaItems(sp) - 1, 0, -1 do
    local it = reaper.GetTrackMediaItem(sp, i)
    local _, nm = reaper.GetSetMediaItemTakeInfo_String(reaper.GetActiveTake(it), "P_NAME", "", false)
    if nm == "Ending (silent, slowed)" then
      VIDEO_END = math.min(VIDEO_END, reaper.GetMediaItemInfo_Value(it, "D_POSITION"))
      reaper.DeleteTrackMediaItem(sp, it)
    end
  end
  local f = find_track("Fade")
  if f then clear_track(f) end
end
FINAL_END = VIDEO_END + TAIL
-- silent slowed ending on the speech track
if TAIL > 0 then
  local n = reaper.CountTrackMediaItems(sp)
  local last = reaper.GetTrackMediaItem(sp, n - 1)
  local lpos = reaper.GetMediaItemInfo_Value(last, "D_POSITION")
  local llen = reaper.GetMediaItemInfo_Value(last, "D_LENGTH")
  local ltake = reaper.GetActiveTake(last)
  local loffs = reaper.GetMediaItemTakeInfo_Value(ltake, "D_STARTOFFS")
  local fn = reaper.GetMediaSourceFileName(reaper.GetMediaItemTake_Source(ltake), "")
  local tailit = reaper.AddMediaItemToTrack(sp)
  local take = reaper.AddTakeToMediaItem(tailit)
  reaper.SetMediaItemTake_Source(take, reaper.PCM_Source_CreateFromFile(fn))
  reaper.SetMediaItemTakeInfo_Value(take, "D_STARTOFFS", loffs + llen - PIECE - 0.005)
  reaper.SetMediaItemTakeInfo_Value(take, "D_PLAYRATE", PIECE / TAIL)
  reaper.SetMediaItemTakeInfo_Value(take, "D_VOL", 0)
  reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", "Ending (silent, slowed)", true)
  reaper.SetMediaItemInfo_Value(tailit, "D_POSITION", lpos + llen)
  reaper.SetMediaItemInfo_Value(tailit, "D_LENGTH", TAIL)
  reaper.SetMediaItemInfo_Value(tailit, "B_LOOPSRC", 0)
  reaper.GetSetMediaItemInfo_String(tailit, "P_EXT:clipcleanup", "cleaned", true)
  FINAL_END = lpos + llen + TAIL
end
-- a title card that was held to the old end ("hold") now stays up to the new end
local ct = find_track("Title cards")
if ct then
  for i = 0, reaper.CountTrackMediaItems(ct) - 1 do
    local it = reaper.GetTrackMediaItem(ct, i)
    local e = reaper.GetMediaItemInfo_Value(it, "D_POSITION") + reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
    local _, ch = reaper.GetItemStateChunk(it, "", false)
    if ch:find("hold=1;", 1, true) and e > VIDEO_END - 0.5 then
      reaper.SetMediaItemInfo_Value(it, "D_LENGTH", FINAL_END - reaper.GetMediaItemInfo_Value(it, "D_POSITION"))
    end
  end
end
-- music
local n = reaper.CountTracks(0)
reaper.InsertTrackAtIndex(n, true)
local mt = reaper.GetTrack(0, n)
reaper.GetSetMediaTrackInfo_String(mt, "P_NAME", "Music", true)
reaper.SetMediaTrackInfo_Value(mt, "D_VOL", 10 ^ (VOL / 20))
local src = reaper.PCM_Source_CreateFromFile(SONG)
local m = reaper.AddMediaItemToTrack(mt)
local mtk = reaper.AddTakeToMediaItem(m)
reaper.SetMediaItemTake_Source(mtk, src)
local slen = reaper.GetMediaSourceLength(src)
reaper.SetMediaItemInfo_Value(m, "D_POSITION", 0)
reaper.SetMediaItemInfo_Value(m, "D_LENGTH", math.min(slen, FINAL_END))
reaper.SetMediaItemInfo_Value(m, "B_LOOPSRC", 0)
reaper.SetMediaItemInfo_Value(m, "D_FADEINLEN", FADE_IN)
reaper.SetMediaItemInfo_Value(m, "D_FADEOUTLEN", math.min(FADE_OUT, math.min(slen, FINAL_END) / 3))
-- fade the picture to black (on the top track)
local ft = ensure_top_track("Fade", 0)
local fade_start = TAIL > 0 and (VIDEO_END - 0.04) or (VIDEO_END - 1.5)
local chunk = FADE_CHUNK:gsub("@POS@", string.format("%%.6f", fade_start))
chunk = chunk:gsub("@LEN@", string.format("%%.6f", FINAL_END - fade_start))
add_chunk_item(ft, chunk)
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock("Add background music and ending", -1)
write_result(string.format("%%.3f %%.3f %%.3f", FINAL_END, slen, VOL))
''' % ("true" if replace else "false", track, paths.lua_str(paths.fwd(song)), video_end, tail, piece, final_end,
       fade_in, fade_out, vol, paths.lua_str(fade_chunk))
    final_end, slen, vol = (float(x) for x in paths.run_lua(code, name="music").split())
    print(f"Music added: {os.path.basename(song)}")
    print(f"Song loudness {lufs:.1f} LUFS, Music track at {vol:.1f} dB (about {under:.0f} dB under the voice)")
    if slen < final_end:
        print(f"Note: the song is shorter ({paths.fmt_time(slen)}) than the video; it ends early, fading out.")
    print(f"Video now ends at {paths.fmt_time(final_end)}" + (f" ({tail:.1f} s silent ending, fading to black)" if tail else ""))
    print("Check the loudness next (measure_loudness on the master): aim for -14 LUFS, true peak below -1 dB.")


if __name__ == "__main__":
    main()
