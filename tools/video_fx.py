"""Helpers for REAPER video processor items (title cards, fade to black).

REAPER item fades only fade the SOUND, never the picture, so picture effects are made as
"dedicated video processor" items (source type VIDEOEFFECT) on tracks above the video.
The top track is drawn last, so: "Fade" (top), "Title cards", then the speech/video track.
Inside the code, `time` is seconds since the item start, and gfx_blit(0,1) passes the video
from the tracks below through.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

CODEPARM = "CODEPARM " + " ".join(["0"] * 40)

FADE_CODE = [
    "// Fade to black",
    "project_wh_valid===0 ? input_info(0,project_w,project_h);",
    "gfx_a2=0;",
    "gfx_blit(0,1);",
    "a = min(1, max(0, time / @FADE@));",
    "gfx_set(0,0,0,a*a*(3-2*a));",
    "gfx_fillrect(0,0,project_w,project_h);",
]

# Lower-left title card: slides in from the left, holds, slides back out (unless hold=1).
CARD_CODE = [
    "// Title card: slides in from the left, holds, slides back out",
    "colorspace='RGBA';",
    '#text="@TEXT@";',
    "cr=@R@; cg=@G@; cb=@B@; tc=@TC@; dur=@DUR@; hold=@HOLD@;",
    "project_wh_valid===0 ? input_info(0,project_w,project_h);",
    "gfx_a2=0;",
    "gfx_blit(0,1);",
    "t=time;",
    "p = t<0.35 ? t/0.35 : ((!hold && t>dur-0.3) ? (dur-t)/0.3 : 1);",
    "p = max(0,min(1,p));",
    "e = 1-(1-p)*(1-p)*(1-p);",
    "h = project_h;",
    'gfx_setfont(@SIZE@*h,"Segoe UI",\'B\');',
    "gfx_str_measure(#text,tw,th);",
    "bar = 0.014*h; pad = 0.03*h; bd = max(2,0.004*h);",
    "bw = bar + pad*2 + tw; bh = th + pad*1.3;",
    "x = @X@*project_w*e - (bw+0.06*project_w)*(1-e);",
    "y = @Y@*h - bh*0.5;",
    "gfx_set(tc,tc,tc,1); gfx_fillrect(x-bd, y-bd, bw+bd*2, bh+bd*2);",
    "gfx_set(cr,cg,cb,1); gfx_fillrect(x,y,bw,bh);",
    "gfx_set(tc,tc,tc,1); gfx_fillrect(x,y,bar,bh);",
    "gfx_str_draw(#text, x+bar+pad, y+pad*0.65);",
]


def fill(lines, **vals):
    out = []
    for l in lines:
        for k, v in vals.items():
            l = l.replace("@" + k.upper() + "@", str(v))
        out.append(l)
    return out


def item_chunk(pos, length, name, code_lines):
    """RPP chunk text for one video processor item."""
    return "\n".join(["<ITEM", f"POSITION {pos:.6f}", f"LENGTH {length:.6f}", "LOOP 0", "MUTE 0 0", "SEL 0",
                      'NAME "%s"' % name.replace('"', "'"), "<SOURCE VIDEOEFFECT", "<CODE"]
                     + ["| " + l for l in code_lines] + [">", CODEPARM, ">", ">"])


LUA_TRACK_HELPERS = '''
local function find_track(name)
  for i = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, i)
    local _, n = reaper.GetTrackName(tr)
    if n:lower() == name:lower() then return tr end
  end
end
local function ensure_top_track(name, index)
  local tr = find_track(name)
  if tr then return tr end
  reaper.InsertTrackAtIndex(index, false)
  tr = reaper.GetTrack(0, index)
  reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", name, true)
  return tr
end
local function clear_track(tr)
  for i = reaper.CountTrackMediaItems(tr) - 1, 0, -1 do
    reaper.DeleteTrackMediaItem(tr, reaper.GetTrackMediaItem(tr, i))
  end
end
local function add_chunk_item(tr, chunk)
  local it = reaper.AddMediaItemToTrack(tr)
  reaper.SetItemStateChunk(it, chunk, false)
  return it
end
'''
