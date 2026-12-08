"""Captions drawn on the video itself, with each word lighting up as it is spoken (TikTok style).

Usage:
    python captions.py VIDEO.words.json [--style pop|subtitle] [--position bottom|middle|top]
                       [--color yellow|green|cyan|pink|orange|white] [--size 1.0]
    python captions.py off

VIDEO.words.json comes from make_subtitles.py (run it again after any edit, so the times match).
Styles:
  pop       BIG UPPERCASE WORDS, three at a time, black outline, the spoken word in colour.
            For social media (Shorts, TikTok, Reels). The default.
  subtitle  Up to seven words on a dark box, the spoken word in colour. For YouTube videos.
Position: bottom (default, above the title cards' height on widescreen), middle or top.

The captions are video processor items on a "Captions" track at the top, so they sit above the video,
the zooms and the title cards. Running it again replaces the old captions. One undo step. Nothing is rendered.
These are burned into the picture; the .srt file is still the right thing to upload to YouTube as well,
because viewers can turn those off and screen readers can read them.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import video_fx  # noqa: E402

COLORS = {"yellow": (1.0, 0.86, 0.1), "green": (0.3, 1.0, 0.35), "cyan": (0.2, 0.9, 1.0),
          "pink": (1.0, 0.4, 0.75), "orange": (1.0, 0.6, 0.1), "white": (1.0, 1.0, 1.0)}
POSITIONS = {"bottom": 0.70, "middle": 0.52, "top": 0.16}
STYLES = {"pop": {"words": 3, "chars": 18, "size": 0.11, "upper": True, "box": False},
          "subtitle": {"words": 7, "chars": 38, "size": 0.055, "upper": False, "box": True}}


def chunks(words, most, chars):
    """Groups of words shown together: break at pauses, at the word limit and at the length limit."""
    out, cur = [], []
    for w in words:
        text = w[0].replace('"', "").strip()
        if not text:
            continue
        w = [text, float(w[1]), float(w[2])]
        if cur and (len(cur) >= most or w[1] - cur[-1][2] > 0.45
                    or len(" ".join(c[0] for c in cur + [w])) > chars):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def code_for(group, start, style, color, ypos, scale):
    st = STYLES[style]
    def nice(word):
        return word[0].upper() + word[1:] if word == "i" or word.startswith("i'") else word
    words = [(g[0].upper() if st["upper"] else nice(g[0])) for g in group]
    r, g_, b = color
    lines = [
        "// Captions: " + " ".join(words),
        "colorspace='RGBA';",
        "project_wh_valid===0 ? input_info(0,project_w,project_h);",
        "gfx_a2=0;",
        "gfx_blit(0,1);",
        "w=project_w; h=project_h; m=min(w,h);",
        f"fs={st['size'] * scale:.4f}*m;",
        "gfx_setfont(fs,\"Segoe UI\",'B');",
        "gfx_str_measure(\" \",sp,th);",
        "tot=0;",
    ]
    for i, word in enumerate(words):
        lines.append(f"gfx_str_measure(\"{word}\",w{i},th); tot+=w{i};")
    lines += [
        f"tot += sp*{len(words) - 1};",
        # too wide (a narrow vertical frame, long words): shrink to fit 90% of the width
        "tot > 0.9*w ? (k=0.9*w/tot; fs*=k; gfx_setfont(fs,\"Segoe UI\",'B'); tot*=k; sp*=k; th*=k;",
    ]
    lines += [f"  w{i}*=k;" for i in range(len(words))]
    lines += [
        ");",
        "x = (w - tot) * 0.5;",
        f"y = {ypos:.3f}*h - th*0.5;",
        "o = max(2, fs*0.06);",
    ]
    if st["box"]:
        lines += ["pad = fs*0.25;", "gfx_set(0,0,0,0.72); gfx_fillrect(x-pad, y-pad*0.5, tot+pad*2, th+pad);"]
    for i, word in enumerate(words):
        s = group[i][1] - start
        nxt = (group[i + 1][1] - start) if i + 1 < len(group) else 1e9
        lines.append(f"on = time >= {s:.3f} && time < {nxt:.3f};")
        if not st["box"]:
            lines.append("gfx_set(0,0,0,1);")
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
                lines.append(f"gfx_str_draw(\"{word}\", x+{dx}*o, y+{dy}*o);")
        lines.append(f"on ? gfx_set({r},{g_},{b},1) : gfx_set(1,1,1,1);")
        lines.append(f"gfx_str_draw(\"{word}\", x, y);")
        lines.append(f"x += w{i} + sp;")
    return lines


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    off = args[0].lower() == "off"
    style = args[args.index("--style") + 1] if "--style" in args else "pop"
    position = args[args.index("--position") + 1] if "--position" in args else "bottom"
    color = args[args.index("--color") + 1] if "--color" in args else "yellow"
    scale = float(args[args.index("--size") + 1]) if "--size" in args else 1.0
    if style not in STYLES or position not in POSITIONS or color not in COLORS:
        sys.exit("Style is pop or subtitle; position bottom, middle or top; colour "
                 + ", ".join(COLORS) + ".")
    items = []
    if not off:
        words = json.load(open(args[0], encoding="utf-8"))
        st = STYLES[style]
        groups = chunks(words, st["words"], st["chars"])
        for n, grp in enumerate(groups):
            start = grp[0][1]
            end = grp[-1][2] + 0.25
            if n + 1 < len(groups):
                nxt = groups[n + 1][0][1]
                end = nxt if nxt - grp[-1][2] < 0.6 else min(end, nxt)  # no flicker between close groups
            ypos = 0.87 if style == "subtitle" and position == "bottom" else POSITIONS[position]
            code = code_for(grp, start, style, COLORS[color], ypos, scale)
            items.append(video_fx.item_chunk(start, max(0.1, end - start), "Caption", code))

    lua = video_fx.LUA_TRACK_HELPERS + '''
local chunks = {
%s
}
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
local tr = find_track("Captions")
if tr then clear_track(tr) end
if #chunks > 0 then
  if not tr then tr = ensure_top_track("Captions", find_track("Fade") and 1 or 0) end
  for _, ch in ipairs(chunks) do add_chunk_item(tr, ch) end
elseif tr then
  reaper.DeleteTrack(tr)
end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock(%s, -1)
write_result(tostring(#chunks))
''' % (",\n".join(paths.lua_str(c) for c in items), paths.lua_str("Captions off" if off else "Add captions on the video"))
    n = int(paths.run_lua(lua, timeout=120, name="captions"))
    if off:
        print("Captions removed from the video.")
    else:
        print(f"{n} caption groups added ({style} style, {position}, spoken word in {color}). One undo step.")


if __name__ == "__main__":
    main()
