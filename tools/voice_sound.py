"""Remove background noise from the voice and give it a sound: natural, standard, studio, open theater or outdoor.

Usage:
    python voice_sound.py                 say which sound the voice track has now
    python voice_sound.py MODE            put the noise remover and voice tone on the voice track in this mode
    python voice_sound.py MODE --reduction 24     the same, with a different amount of noise removed (0 to 40 dB)
    python voice_sound.py off             take both effects off again (the voice chain stays)
    python voice_sound.py --list          the modes, one line each

Both effects are REAPER JSFX from this kit (Effects\\Screen reader kit), placed first on the voice track,
before the voice chain, so the loudness stays where the chain puts it. They run live: nothing is
rendered, nothing is deleted, and it is one undo step. The noise remover learns the noise by itself.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

NR = "Screen reader kit/Noise remover.jsfx"
TONE = "Screen reader kit/Voice tone.jsfx"

# noise remover: reduction dB, strength, learning speed, smoothness
# voice tone: low cut Hz, warmth, mud, presence, air (dB), reverb %, reverb size
MODES = {
    "natural": {"about": "Light touch: a little background noise removed, the voice left exactly as it is.",
                "nr": (10, 0.8, 1.5, 0.55), "tone": (60, 0, 0, 0, 0, 0, 0.75)},
    "standard": {"about": "Everyday clean-up: background noise removed, slightly clearer and crisper voice.",
                 "nr": (18, 1.0, 3, 0.9), "tone": (80, 0, -2, 2, 1.5, 0, 0.75)},
    "studio": {"about": "Close-mic podcast sound: as much noise removed as possible, warm, crisp and dry.",
               "nr": (30, 1.2, 3, 0.9), "tone": (90, 1.5, -3, 3.5, 3, 0, 0.75)},
    "open theater": {"about": "Big, cinematic stage sound: noise removed, warm body and a light hall reverb.",
                     "nr": (20, 1.0, 3, 0.9), "tone": (70, 2, -2, 1.5, 1.5, 10, 0.84)},
    "outdoor": {"about": "Recorded outside: strong wind rumble cut, traffic and hiss removed, clear speech.",
                "nr": (26, 1.5, 6, 0.9), "tone": (150, 0, -2, 3, 0, 0, 0.75)},
}
ALIASES = {"theater": "open theater", "theatre": "open theater", "open theatre": "open theater",
           "opentheater": "open theater", "podcast": "studio", "light": "natural", "normal": "standard"}


def speech_track():
    import make_subtitles as ms
    items = [i for i in ms.dump_items()["items"] if os.path.exists(i["file"])]
    if not items:
        sys.exit("There are no clips in the project.")
    return ms.speech_track(items)


LUA_FIND = '''
local function find(tr, part)
  for i = 0, reaper.TrackFX_GetCount(tr) - 1 do
    local _, n = reaper.TrackFX_GetFXName(tr, i, "")
    if n:find(part, 1, true) then return i end
  end
  return -1
end
'''


def status():
    t = speech_track()
    code = LUA_FIND + f'''
local tr = reaper.GetTrack(0, {t})
local _, name = reaper.GetTrackName(tr)
local nr, tone = find(tr, "Noise remover"), find(tr, "Voice tone")
local _, mode = reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:voicesound", "", false)
local red = nr >= 0 and reaper.TrackFX_GetParam(tr, nr, 0) or 0
write_result(string.format("%s|%d|%d|%s|%.0f", name, nr, tone, mode, red))'''
    name, nr, tone, mode, red = paths.run_lua(code, name="voice_status").split("|")
    if int(nr) < 0 and int(tone) < 0:
        return f'The voice track "{name}" has no noise remover yet.'
    return f'The voice track "{name}" uses the {mode or "custom"} sound, removing up to {red} dB of noise.'


def apply(mode, reduction=None):
    t = speech_track()
    if mode == "off":
        code = LUA_FIND + f'''
local tr = reaper.GetTrack(0, {t})
reaper.Undo_BeginBlock()
local n = 0
for _, part in ipairs({{"Voice tone", "Noise remover"}}) do
  local i = find(tr, part)
  if i >= 0 then reaper.TrackFX_Delete(tr, i); n = n + 1 end
end
reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:voicesound", "", true)
reaper.Undo_EndBlock("Voice sound off", -1)
write_result(tostring(n))'''
        n = paths.run_lua(code, name="voice_off")
        return "Noise remover and voice tone taken off." if n != "0" else "There was nothing to take off."
    m = MODES[mode]
    nr = list(m["nr"])
    if reduction is not None:
        nr[0] = max(0.0, min(40.0, float(reduction)))
    nums = lambda v: "{" + ", ".join(f"{x:g}" for x in v) + "}"
    code = LUA_FIND + f'''
local tr = reaper.GetTrack(0, {t})
reaper.Undo_BeginBlock()
local function ensure(part, file, at)
  local i = find(tr, part)
  if i < 0 then
    i = reaper.TrackFX_AddByName(tr, "JS:" .. file, false, -1000 - at)
    if i < 0 then error("The effect " .. file .. " is not installed. Run install.cmd from the kit.") end
  elseif i ~= at then
    reaper.TrackFX_CopyToTrack(tr, i, tr, at, true)
    i = at
  end
  return i
end
local a = ensure("Noise remover", {paths.lua_str(NR)}, 0)
local b = ensure("Voice tone", {paths.lua_str(TONE)}, 1)
local nrv, tv = {nums(nr)}, {nums(m["tone"])}
for k, v in ipairs(nrv) do reaper.TrackFX_SetParam(tr, a, k - 1, v) end
reaper.TrackFX_SetParam(tr, a, 4, 0)
for k, v in ipairs(tv) do reaper.TrackFX_SetParam(tr, b, k - 1, v) end
reaper.TrackFX_SetEnabled(tr, a, true)
reaper.TrackFX_SetEnabled(tr, b, true)
reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:voicesound", {paths.lua_str(mode)}, true)
reaper.Undo_EndBlock("Voice sound: {mode}", -1)
local _, name = reaper.GetTrackName(tr)
write_result(name)'''
    name = paths.run_lua(code, name="voice_sound")
    return (f'Voice sound set to {mode} on the track "{name}": {m["about"]} '
            f'Up to {nr[0]:g} dB of noise removed. One Ctrl+Z undoes it.')


def main():
    args = [a.lower() for a in sys.argv[1:]]
    if "--list" in args:
        for k, m in MODES.items():
            print(f"{k}: {m['about']}")
        return
    red = None
    if "--reduction" in args:
        k = args.index("--reduction")
        red = args[k + 1]
        args = args[:k] + args[k + 2:]
    if not args:
        print(status())
        return
    mode = " ".join(args)
    mode = ALIASES.get(mode, mode)
    if mode != "off" and mode not in MODES:
        sys.exit("Modes: " + ", ".join(MODES) + ", or off.")
    print(apply(mode, red))


if __name__ == "__main__":
    main()
