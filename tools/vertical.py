"""Turn a widescreen video into a vertical 9:16 one (Shorts, TikTok, Reels) by cropping, without black bars.

Usage:
    python vertical.py                       say whether the video is vertical now
    python vertical.py on [--focus 0.5]      crop to 9:16; --focus is where to look, from 0 (left edge)
                                             to 1 (right edge); 0.5 is the middle
    python vertical.py on --follow           find the face every second and follow it (reframes when you move
                                             and stay; a gentle cut, not a wobble)
    python vertical.py on --focus 0.5 --at 1:30=0.8 --at 2:10=0.3
                                             change where it looks at those times (a sudden reframe)
    python vertical.py split --cam 0.75,0.72,0.25,0.28 [--focus 0.5]
                                             gameplay layout: the facecam (x,y,width,height as parts of
                                             the frame) fills the top third, the game the bottom two thirds
    python vertical.py off                   back to the original shape

To find the focus or the facecam: look at frames with video_frame.py and estimate where the face or the
action is. The frame becomes 1080x1920 unless the project's video size was set by hand (Project
settings > Video). render_video.py renders 1080x1920 automatically while this is on.
The crop is a video processor item on a "Vertical" track just above the video, under the zooms,
title cards and captions, so those are drawn on the vertical frame. One undo step.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import paths  # noqa: E402
import video_fx  # noqa: E402

CROP = [
    "// Vertical: @KIND@",
    "project_wh_valid===0 ? (project_w = 1080; project_h = 1920);",
    "focus=@FOCUS@; cx=@CX@; cy=@CY@; cw=@CW@; ch=@CH@; split=@SPLIT@;",
    "input_info(0, iw, ih);",
    "w = project_w; h = project_h;",
    "gfx_a2 = 0; gfx_set(0,0,0,1); gfx_fillrect(0, 0, w, h);",
    "split ? (",
    "  // facecam in the top third, the game below it",
    "  th = h / 3;",
    "  sw = cw * iw; sh = ch * ih;",
    "  k = max(w / sw, th / sh); vw = w / k; vh = th / k;",
    "  gfx_blit(0, 0, 0, 0, w, th, cx * iw + (sw - vw) * 0.5, cy * ih + (sh - vh) * 0.5, vw, vh);",
    "  gh = h - th;",
    "  vw = min(iw, ih * w / gh); vh = vw * gh / w;",
    "  sx = max(0, min(iw - vw, focus * iw - vw * 0.5));",
    "  gfx_blit(0, 0, 0, th, w, gh, sx, (ih - vh) * 0.5, vw, vh);",
    "  gfx_set(0,0,0,1); gfx_fillrect(0, th - 2, w, 4);",
    ") : (",
    "  vw = min(iw, ih * w / h); vh = vw * h / w;",
    "  sx = max(0, min(iw - vw, focus * iw - vw * 0.5));",
    "  gfx_blit(0, 0, 0, 0, w, h, sx, (ih - vh) * 0.5, vw, vh);",
    ");",
]

STATUS = video_fx.LUA_TRACK_HELPERS + '''
local tr = find_track("Vertical")
local n = tr and reaper.CountTrackMediaItems(tr) or 0
local kind = ""
if n > 0 then
  local tk = reaper.GetActiveTake(reaper.GetTrackMediaItem(tr, 0))
  kind = tk and reaper.GetTakeName(tk) or ""
end
write_result(n .. "|" .. kind)
'''


def follow_face(step=1.0, move=0.12, hold=2.0):
    """Where the face is across the video: (first focus, [(time, focus) reframes], share of frames with a face).
    A reframe happens only when the face moves more than `move` of the width and stays there `hold` seconds."""
    import frames
    pts = []
    pics = frames.sample(step=step, width=640)
    for t, fr in pics:
        f = frames.faces(fr)
        if f:
            x, y, w, h = f[0]
            pts.append((t, (x + w / 2) / fr.shape[1]))
    total = len(pics) or 1
    if not pts:
        return 0.5, [], 0.0
    xs = np.array([p[1] for p in pts])
    smooth = [float(np.median(xs[max(0, k - 2):k + 3])) for k in range(len(xs))]
    first, cur, changes = smooth[0], smooth[0], []
    k = 0
    while k < len(pts):
        if abs(smooth[k] - cur) > move:
            stay = [s for (t, _), s in zip(pts[k:], smooth[k:]) if t - pts[k][0] <= hold]
            if len(stay) >= 2 and all(abs(s - smooth[k]) < move for s in stay):
                cur = float(np.median(stay))
                changes.append((pts[k][0], cur))
        k += 1
    return first, changes, min(1.0, len(pts) / total)


def speech_span():
    import make_subtitles as ms
    items = [i for i in ms.dump_items()["items"] if not i["mute"] and os.path.exists(i["file"])]
    if not items:
        sys.exit("There are no clips in the project.")
    track = ms.speech_track(items)
    clips = [i for i in items if i["track"] == track]
    return 0.0, max(c["position"] + c["length"] for c in clips), track


def main():
    args = sys.argv[1:]
    if not args:
        n, kind = paths.run_lua(STATUS, name="vertstat").split("|", 1)
        print("The video keeps its original shape." if n == "0" else f"Vertical 9:16 is on ({kind.replace('Vertical: ', '')}).")
        return
    mode = args[0].lower()
    if mode not in ("on", "split", "off"):
        sys.exit("Choose on, split or off.")
    focus = float(args[args.index("--focus") + 1]) if "--focus" in args else 0.5
    cam = [0, 0, 1, 1]
    if mode == "split":
        if "--cam" not in args:
            sys.exit("split needs --cam x,y,width,height (parts of the frame, for example 0.75,0.72,0.25,0.28).")
        cam = [float(v) for v in args[args.index("--cam") + 1].split(",")]
    changes = []
    for i, a in enumerate(args):
        if a == "--at":
            t, f = args[i + 1].split("=")
            changes.append((paths.parse_time(t), float(f)))
    if mode in ("on", "split"):
        import frames
        vids = frames.video_items()
        if vids:
            w, h = frames.size_of(vids[0]["file"])
            if h >= w:
                print("This video is already vertical (taller than wide), so there is nothing to crop. "
                      "It renders 1080x1920 as it is.")
                return
    if "--follow" in args and mode == "on":
        focus, changes, found = follow_face()
        print(f"Face found in {found:.0%} of the video; "
              + (f"{len(changes)} reframe{'s' if len(changes) != 1 else ''} where you move." if found else
                 "no face found, so the crop stays in the middle."))
    chunks, track = [], 0
    if mode != "off":
        start, end, track = speech_span()
        edges = [(start, focus)] + sorted(c for c in changes if start < c[0] < end)
        for n, (t, f) in enumerate(edges):
            t2 = edges[n + 1][0] if n + 1 < len(edges) else end
            code = video_fx.fill(CROP, kind=mode, focus=f"{min(1, max(0, f)):.3f}", cx=cam[0], cy=cam[1],
                                 cw=cam[2], ch=cam[3], split=1 if mode == "split" else 0)
            chunks.append(video_fx.item_chunk(t, t2 - t, f"Vertical: {mode}", code))
    lua = video_fx.LUA_TRACK_HELPERS + '''
local chunks = {
%s
}
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
local tr = find_track("Vertical")
if tr then clear_track(tr) end
if #chunks > 0 then
  if not tr then
    reaper.InsertTrackAtIndex(%d, false)
    tr = reaper.GetTrack(0, %d)
    reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", "Vertical", true)
  end
  for _, ch in ipairs(chunks) do add_chunk_item(tr, ch) end
elseif tr then
  reaper.DeleteTrack(tr)
end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock(%s, -1)
write_result(tostring(#chunks))
''' % (",\n".join(paths.lua_str(c) for c in chunks), track, track,
       paths.lua_str("Vertical off" if mode == "off" else "Make the video vertical"))
    paths.run_lua(lua, name="vertical")
    if mode == "off":
        print("The video is back to its original shape.")
    elif mode == "split":
        print("Vertical 9:16 with the facecam on top and the game below. One undo step.")
    else:
        print(f"Vertical 9:16, cropped around {focus:.2f} of the width"
              + (f", with {len(changes)} reframes" if changes else "") + ". One undo step.")


if __name__ == "__main__":
    main()
