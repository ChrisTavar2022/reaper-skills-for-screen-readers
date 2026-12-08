"""Zooms on the picture at the jump cuts: the social media "punch-in" look, or a slow push-in.

Usage:
    python zooms.py                    say what the video has now
    python zooms.py punch              punch in at every other jump cut (the classic social media look)
    python zooms.py pop                like punch, but each zoom glides in quickly (a short animation)
    python zooms.py push               a slow, gentle push-in during each part (calm, podcast or story)
    python zooms.py off                take all the zooms away
    options:  --amount 1.15            how far to zoom in (1.05 subtle ... 1.3 strong; default 1.15, push 1.06)
              --min 1.5                skip parts shorter than this many seconds

Why: a jump cut where nothing changes looks like a glitch. Changing the framing at each cut hides it and
keeps the eye busy, which is what quick social media edits do.

The zooms are "video processor" items on a track called "Zooms", just above the video, so title cards and
the fade to black above them are never zoomed. Run it again after more cuts: it replaces the old zooms.
One undo step. Nothing is rendered.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import video_fx  # noqa: E402

# z0 = zoom at the start of the item, z1 = zoom at the end; glide = seconds to ease from 1 to z0 (0 = instant).
# The frame is centred a little above the middle, where a face usually is.
ZOOM_CODE = [
    "// Zoom: @KIND@",
    "z0=@Z0@; z1=@Z1@; glide=@GLIDE@; dur=@DUR@; yc=0.42;",
    "project_wh_valid===0 ? input_info(0,project_w,project_h);",
    "w=project_w; h=project_h;",
    "p = dur > 0 ? min(1, max(0, time / dur)) : 0;",
    "z = z0 + (z1 - z0) * p;",
    "glide > 0 && time < glide ? (g = time / glide; g = 1 - (1-g)*(1-g)*(1-g); z = 1 + (z - 1) * g;);",
    "// draw the whole picture bigger (works for any shape, including phone video turned upright)",
    "dw = w * z; dh = h * z;",
    "dx = (w - dw) * 0.5; dy = (h - dh) * yc * 2;",
    "gfx_a2 = 0; gfx_set(0, 0, 0, 1); gfx_fillrect(0, 0, w, h);",
    "gfx_blit(0, 1, dx, dy, dw, dh);",
]


def parts():
    """The video's parts between jump cuts: list of (start, end), and the speech track index."""
    import make_subtitles as ms
    import fast_pass
    items = [i for i in ms.dump_items()["items"] if not i["mute"] and os.path.exists(i["file"])]
    if not items:
        sys.exit("There are no clips in the project.")
    track = ms.speech_track(items)
    clips = sorted([i for i in items if i["track"] == track], key=lambda i: i["position"])
    start, end = clips[0]["position"], max(c["position"] + c["length"] for c in clips)
    cuts = [t for t, _ in fast_pass.timeline_joins() if start + 0.5 < t < end - 0.5]
    edges = [start] + sorted(cuts) + [end]
    return list(zip(edges, edges[1:])), track


LUA_STATUS = video_fx.LUA_TRACK_HELPERS + '''
local tr = find_track("Zooms")
local n = tr and reaper.CountTrackMediaItems(tr) or 0
local kind = ""
if n > 0 then
  local tk = reaper.GetActiveTake(reaper.GetTrackMediaItem(tr, 0))
  kind = tk and reaper.GetTakeName(tk) or ""
end
write_result(n .. "|" .. kind)
'''


def main():
    args = sys.argv[1:]
    if not args:
        n, kind = paths.run_lua(LUA_STATUS, name="zoomstat").split("|", 1)
        print("No zooms yet." if n == "0" else f"{n} zoom{'' if n == '1' else 's'} ({kind.replace('Zoom: ', '')}).")
        print("Choices: punch, pop, push, off.")
        return
    style = args[0].lower()
    if style not in ("punch", "pop", "push", "off"):
        sys.exit("Choose punch, pop, push or off.")
    amount = float(args[args.index("--amount") + 1]) if "--amount" in args else (1.06 if style == "push" else 1.15)
    amount = min(1.4, max(1.02, amount))
    shortest = float(args[args.index("--min") + 1]) if "--min" in args else 1.5

    chunks, track = [], 0
    if style != "off":
        segs, track = parts()
        for n, (a, b) in enumerate(segs):
            dur = b - a
            if dur < shortest:
                continue
            if style == "push":
                z0, z1, glide = 1.0, amount, 0
            else:
                if n % 2 == 0:
                    continue  # every other part stays wide, so each cut changes the framing
                z0 = z1 = amount
                glide = 0.18 if style == "pop" else 0
            code = video_fx.fill(ZOOM_CODE, kind=style, z0=f"{z0:.3f}", z1=f"{z1:.3f}", glide=glide, dur=f"{dur:.3f}")
            chunks.append(video_fx.item_chunk(a, dur, f"Zoom: {style}", code))

    lua = video_fx.LUA_TRACK_HELPERS + '''
local chunks = {
%s
}
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
local tr = find_track("Zooms")
if tr then clear_track(tr) end
if #chunks > 0 then
  if not tr then
    -- just above the video track, so the title cards and fade above it are never zoomed
    local vi = %d
    reaper.InsertTrackAtIndex(vi, false)
    tr = reaper.GetTrack(0, vi)
    reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", "Zooms", true)
  end
  for _, ch in ipairs(chunks) do add_chunk_item(tr, ch) end
elseif tr then
  reaper.DeleteTrack(tr)
end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock(%s, -1)
write_result(tostring(#chunks))
''' % (",\n".join(paths.lua_str(c) for c in chunks), track,
       paths.lua_str("Zooms off" if style == "off" else "Add zooms (" + style + ")"))
    n = int(paths.run_lua(lua, name="zooms"))
    if style == "off":
        print("All zooms removed.")
    else:
        what = {"punch": "punch-ins at every other jump cut", "pop": "quick gliding zooms at every other jump cut",
                "push": "slow push-ins in each part"}[style]
        print(f"{n} zoom{'' if n == 1 else 's'} added: {what}, zoom {amount:.2f}. One undo step.")


if __name__ == "__main__":
    main()
