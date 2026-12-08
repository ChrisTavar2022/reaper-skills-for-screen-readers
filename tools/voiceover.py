"""Speak over a video: a voiceover track to record on, the footage turned down while you talk,
and a clean-up of your voice that never cuts or moves the footage.

Usage:
    python voiceover.py                 say what the project has now
    python voiceover.py setup           add a "Voiceover" track under the footage, armed to record from input 1
                                        (--input 2 for another microphone input)
    python voiceover.py clean           remove ums, uhs, breaths, coughs and throat clearing from the voiceover
                                        only; each spot becomes silence, nothing moves (--keep-breaths, --keep-ums)
    python voiceover.py duck            turn the footage's own sound down while you talk, and back up in between
                                        (--amount 12 = how many dB down; 8 gentle ... 20 almost gone)
    python voiceover.py duck off        take the ducking away again

Recording: put the cursor where to start talking and record (Ctrl+R in REAPER; Ctrl+R or Space stops,
depending on your keys). Wear headphones, so the footage's sound does not go into the microphone.
Record in as many pieces as you like; every piece lands on the Voiceover track.
Once a track called "Voiceover" has clips, the subtitles, captions and noise remover use it as the voice.
Each step is one undo step.
"""
import os, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import numpy as np  # noqa: E402
import paths  # noqa: E402
import make_subtitles as ms  # noqa: E402

NOT_FOOTAGE = ("music", "sound effects", "title card sounds", "title cards", "fade", "zooms", "captions", "vertical")

LUA_FIND = '''
local function find_track(name)
  for i = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, i)
    local _, n = reaper.GetTrackName(tr)
    if n:lower() == name:lower() then return tr, i end
  end
end
'''


def items():
    return [i for i in ms.dump_items()["items"] if not i["mute"] and os.path.exists(i["file"])]


def voiceover_track(its):
    vo = [i for i in its if i["track_name"].strip().lower() in ms.VOICEOVER_NAMES]
    return (vo[0]["track"], vo) if vo else (None, [])


def footage_tracks(its, vo_track):
    return sorted({i["track"] for i in its if i["track"] != vo_track
                   and i["track_name"].strip().lower() not in NOT_FOOTAGE
                   and not os.path.normcase(i["file"]).startswith(
                       tuple(os.path.normcase(d) for d in (paths.SFX_DIR, paths.MUSIC_DIR)))})


def status():
    its = items()
    t, vo = voiceover_track(its)
    if t is None:
        print("No voiceover track yet. Say: set up a voiceover (voiceover.py setup).")
        return
    secs = sum(i["length"] for i in vo)
    print(f"Voiceover track: {len(vo)} recorded piece{'s' if len(vo) != 1 else ''}, {secs:.1f} seconds of voice.")
    print(paths.run_lua(LUA_FIND + '''
local out = {}
for i = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, i)
  local env = reaper.GetTrackEnvelopeByName(tr, "Volume")
  if env and reaper.CountEnvelopePoints(env) > 2 then
    local _, n = reaper.GetTrackName(tr)
    out[#out + 1] = n
  end
end
write_result(#out > 0 and ("Ducked (volume points) on: " .. table.concat(out, ", ")) or "No ducking yet.")''',
                         name="vostat"))


def setup(inp):
    its = items()
    if voiceover_track(its)[0] is not None:
        print("There is already a Voiceover track; it is armed again.")
    foot = footage_tracks(its, None)
    below = (max(foot) + 1) if foot else 0
    r = paths.run_lua(LUA_FIND + '''
reaper.Undo_BeginBlock()
local tr = find_track("Voiceover")
if not tr then
  reaper.InsertTrackAtIndex(%d, true)
  tr = reaper.GetTrack(0, %d)
  reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", "Voiceover", true)
end
reaper.SetMediaTrackInfo_Value(tr, "I_RECINPUT", %d)   -- mono, the microphone input
reaper.SetMediaTrackInfo_Value(tr, "I_RECMODE", 0)     -- record the input
reaper.SetMediaTrackInfo_Value(tr, "I_RECMON", 0)      -- no monitoring: no echo of your own voice
reaper.SetMediaTrackInfo_Value(tr, "I_RECARM", 1)
reaper.SetOnlyTrackSelected(tr)
reaper.Undo_EndBlock("Set up the voiceover track", -1)
write_result("ok")''' % (below, below, inp - 1), name="vosetup")
    if r == "ok":
        print(f"The Voiceover track is ready and armed, recording from input {inp}. Put the cursor where you want to "
              "start talking and record. Wear headphones. Record in as many pieces as you like.")


def voice_audio():
    its = items()
    t, vo = voiceover_track(its)
    if t is None or not vo:
        sys.exit("Nothing is recorded on the Voiceover track yet.")
    total = max(i["position"] + i["length"] for i in vo)
    return ms.build_audio(vo, total)[:int(total * ms.SR)], total, its, t


def talking_spans(audio):
    import clean_clip as cc
    an = cc.Analysis(audio)
    # the room noise level, measured only where something was recorded (not the digital silence between pieces)
    real = an.rms_db > -90
    floor = np.percentile(an.rms_db[real], 15) if real.any() else -90
    on = an.rms_db > max(floor + 9, an.speech - 22)
    spans, start = [], None
    for k, v in enumerate(on):
        tt = float(an.t[k])
        if v and start is None:
            start = tt
        if not v and start is not None:
            spans.append([start, tt])
            start = None
    if start is not None:
        spans.append([start, float(an.t[-1])])
    merged = []
    for s, e in spans:
        if merged and s - merged[-1][1] < 0.7:   # short breaks between words stay ducked
            merged[-1][1] = e
        else:
            merged.append([s, e])
    return [(s, e) for s, e in merged if e - s >= 0.2]


def duck(amount, off=False):
    its = items()
    t, vo = voiceover_track(its)
    foot = footage_tracks(its, t)
    if not foot:
        sys.exit("No footage track found to turn down.")
    spans = [] if off else talking_spans(voice_audio()[0])
    rows = ",\n".join(f"  {{{s:.3f}, {e:.3f}}}" for s, e in spans)
    lua = '''
local spans = {
%s
}
local tracks = {%s}
local gain = 10 ^ (-%f / 20)
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
for _, ti in ipairs(tracks) do
  local tr = reaper.GetTrack(0, ti)
  local env = reaper.GetTrackEnvelopeByName(tr, "Volume")
  if not env and #spans > 0 then
    reaper.SetOnlyTrackSelected(tr)
    reaper.Main_OnCommand(40406, 0) -- show the track volume envelope
    env = reaper.GetTrackEnvelopeByName(tr, "Volume")
  end
  if env then
    local mode = reaper.GetEnvelopeScalingMode(env)
    local up, down = reaper.ScaleToEnvelopeMode(mode, 1), reaper.ScaleToEnvelopeMode(mode, gain)
    reaper.DeleteEnvelopePointRange(env, -1, reaper.GetProjectLength(0) + 60)
    if #spans > 0 then
      reaper.InsertEnvelopePoint(env, 0, up, 0, 0, false, true)
      for _, sp in ipairs(spans) do
        reaper.InsertEnvelopePoint(env, math.max(0, sp[1] - 0.25), up, 0, 0, false, true)
        reaper.InsertEnvelopePoint(env, sp[1], down, 0, 0, false, true)
        reaper.InsertEnvelopePoint(env, sp[2], down, 0, 0, false, true)
        reaper.InsertEnvelopePoint(env, sp[2] + 0.5, up, 0, 0, false, true)
      end
    end
    reaper.Envelope_SortPoints(env)
  end
end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock(%s, -1)
write_result("ok")''' % (rows, ", ".join(str(x) for x in foot), amount,
                         paths.lua_str("Voiceover ducking off" if off else "Duck the footage under the voiceover"))
    paths.run_lua(lua, name="voduck")
    names = sorted({i["track_name"] for i in its if i["track"] in foot})
    if off:
        print("Ducking removed: the footage plays at its normal level again.")
    else:
        talk = sum(e - s for s, e in spans)
        print(f"The footage ({', '.join(names)}) goes {amount:.0f} dB down in {len(spans)} place{'s' if len(spans) != 1 else ''} while you talk "
              f"({talk:.0f} seconds), and comes back up in between. One undo step. Run it again after recording more.")


def clean(keep_breaths, keep_ums):
    import clean_clip as cc
    import fast_pass as fp
    audio, total, its, t = voice_audio()
    fp.AVOID[:] = []
    os.makedirs(fp.WORK, exist_ok=True)
    open(os.path.join(fp.WORK, "log.txt"), "w").close()
    cc.setup_cuda()
    from faster_whisper import WhisperModel
    try:
        model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    except Exception:
        model = WhisperModel("large-v3", device="cpu", compute_type="int8")
    an = cc.Analysis(audio)
    quiet = an.rms_db < an.floor + 6
    fillers = [] if keep_ums else fp.find_fillers(model, an)
    breaths = [] if keep_breaths else [b for b in fp.find_breaths(model, an, quiet)
                                       if not fp.loses_words(model, an.audio, b[0], b[1])]
    noises = fp.find_noises(model, an, quiet)
    spots = sorted([list(x) for x in fillers + breaths + noises])
    merged = []
    for s, e in spots:
        if merged and s <= merged[-1][1] + 0.03:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    n = remove_spots(t, merged)
    print(f"Voiceover cleaned: {len(fillers)} ums or uhs, {len(breaths)} breaths and {len(noises)} coughs or throat "
          f"clears turned to silence ({sum(e - s for s, e in merged):.1f} seconds in {n} spot{'s' if n != 1 else ''}). "
          "The footage and the timing did not move. One undo step.")


def remove_spots(t, merged):
    """Turn each (start, end) on track t into silence by cutting it out of the clips there; nothing moves."""
    if not merged:
        return 0
    rows = ",\n".join(f"  {{{s:.4f}, {e:.4f}}}" for s, e in merged)
    lua = '''
local cuts = {
%s
}
local tr = reaper.GetTrack(0, %d)
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
for k = #cuts, 1, -1 do
  local s, e = cuts[k][1], cuts[k][2]
  local list = {}
  for i = 0, reaper.CountTrackMediaItems(tr) - 1 do list[#list + 1] = reaper.GetTrackMediaItem(tr, i) end
  for _, it in ipairs(list) do
    local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
    local l = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
    if p < e and p + l > s then
      local mid = it
      if s > p + 0.001 then mid = reaper.SplitMediaItem(it, s) end
      if mid and e < p + l - 0.001 then reaper.SplitMediaItem(mid, e) end
      if mid then reaper.DeleteTrackMediaItem(tr, mid) end
    end
  end
end
-- short fades at every new edge, so nothing clicks
for i = 0, reaper.CountTrackMediaItems(tr) - 1 do
  local it = reaper.GetTrackMediaItem(tr, i)
  local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
  local l = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
  for _, c in ipairs(cuts) do
    if math.abs(p + l - c[1]) < 0.002 then reaper.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", 0.012) end
    if math.abs(p - c[2]) < 0.002 then reaper.SetMediaItemInfo_Value(it, "D_FADEINLEN", 0.012) end
  end
end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock("Clean the voiceover", -1)
write_result(tostring(#cuts))''' % (rows, t)
    return int(paths.run_lua(lua, name="voclean"))


def main():
    args = sys.argv[1:]
    if not args:
        status()
    elif args[0] == "setup":
        setup(int(args[args.index("--input") + 1]) if "--input" in args else 1)
    elif args[0] == "duck":
        duck(float(args[args.index("--amount") + 1]) if "--amount" in args else 12.0, off="off" in args)
    elif args[0] == "clean":
        clean("--keep-breaths" in args, "--keep-ums" in args)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
