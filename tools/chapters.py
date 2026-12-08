"""YouTube chapters and a ready-to-paste video description.

Usage:
    python chapters.py                       chapters from the title cards (or markers), plus music credits
    python chapters.py --out FOLDER          also save "<project name> description.txt" there
    python chapters.py --intro "Welcome text for the top of the description"
    python chapters.py --chapter 0:00=Intro --chapter 1:12=Gear ...   give the chapters yourself

YouTube's rules, which this follows: the first chapter starts at 0:00, there are at least three chapters,
and each is at least 10 seconds long. Chapter names come from the title cards ("Card: ..." items), else
from REAPER markers, else from --chapter. A first chapter called "Intro" is added at 0:00 if needed.
Credit lines are copied for every song on the timeline from the music library's credits files.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import make_subtitles as ms  # noqa: E402

LUA = '''
local out = {}
for i = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, i)
  local _, n = reaper.GetTrackName(tr)
  if n:lower() == "title cards" then
    for k = 0, reaper.CountTrackMediaItems(tr) - 1 do
      local it = reaper.GetTrackMediaItem(tr, k)
      local tk = reaper.GetActiveTake(it)
      local name = tk and reaper.GetTakeName(tk) or ""
      out[#out + 1] = string.format("C\\t%.3f\\t%s", reaper.GetMediaItemInfo_Value(it, "D_POSITION"), name)
    end
  end
end
local k = 0
while true do
  local ok, isrgn, pos, _, name = reaper.EnumProjectMarkers(k)
  if ok == 0 then break end
  if not isrgn then out[#out + 1] = string.format("M\\t%.3f\\t%s", pos, name) end
  k = k + 1
end
local _, proj = reaper.EnumProjects(-1, "")
out[#out + 1] = string.format("L\\t%.3f\\t%s", reaper.GetProjectLength(0), proj or "")
write_result(table.concat(out, "\\n"))
'''


def yt_time(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def credits_for(files):
    lines = []
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        rel = os.path.relpath(f, paths.MUSIC_DIR)
        lib = os.path.join(paths.MUSIC_DIR, rel.split(os.sep)[0])
        found = None
        cj = os.path.join(lib, "credits.json")
        if os.path.exists(cj):
            for c in json.load(open(cj, encoding="utf-8")):
                if os.path.normcase(c.get("file", "")) == os.path.normcase(os.path.basename(f)):
                    found = c.get("title")
        txt = os.path.join(lib, "Credits for descriptions.txt")
        if os.path.exists(txt):
            blocks = open(txt, encoding="utf-8").read().split("\n\n")
            for b in blocks:
                m = re.match(r'"(.+?)"', b.strip())
                if m and m[1].lower() in ((found or name).lower(), name.lower()):
                    lines.append(b.strip())
                    break
            else:
                lines.append(f"Music: {name} (credit line not found in {os.path.basename(lib)}; check its credits file)")
        else:
            lines.append(f"Music: {name}")
    return lines


def main():
    args = sys.argv[1:]
    out_dir = args[args.index("--out") + 1] if "--out" in args else None
    intro = args[args.index("--intro") + 1] if "--intro" in args else ""
    given = [args[i + 1] for i, a in enumerate(args) if a == "--chapter"]
    rows = [r.split("\t", 2) for r in paths.run_lua(LUA, name="chapters").splitlines() if r.count("\t") >= 2]
    length = next(float(r[1]) for r in rows if r[0] == "L")
    project = next(r[2] for r in rows if r[0] == "L")
    if given:
        chaps = [(paths.parse_time(g.split("=", 1)[0]), g.split("=", 1)[1]) for g in given]
        source = "your list"
    else:
        cards = [(float(r[1]), re.sub(r"^Card:\s*", "", r[2]).strip()) for r in rows if r[0] == "C"]
        marks = [(float(r[1]), r[2].strip()) for r in rows if r[0] == "M" and r[2].strip()]
        chaps, source = (cards, "the title cards") if cards else (marks, "the markers")
    chaps = sorted(chaps)
    if not chaps or chaps[0][0] > 0.5:
        chaps.insert(0, (0.0, "Intro"))
    chaps[0] = (0.0, chaps[0][1])
    kept = []
    for t, name in chaps:   # YouTube: each chapter at least 10 seconds
        if kept and t - kept[-1][0] < 10:
            continue
        kept.append((t, name))
    if kept and length - kept[-1][0] < 10 and len(kept) > 1:
        kept.pop()
    data = ms.dump_items()
    music = sorted({i["file"] for i in data["items"]
                    if os.path.normcase(i["file"]).startswith(os.path.normcase(paths.MUSIC_DIR)) and not i["mute"]})
    desc = []
    if intro:
        desc += [intro, ""]
    if len(kept) >= 3:
        desc += ["Chapters:"] + [f"{yt_time(t)} {name}" for t, name in kept] + [""]
    if music:
        desc += ["Music:"] + credits_for(music) + [""]
    text = "\n".join(desc).strip() + "\n"
    if len(kept) < 3:
        print(f"Only {len(kept)} chapter{'s' if len(kept) != 1 else ''} from {source}: YouTube needs at least 3, "
              "each 10 seconds or longer, so no chapters were written. Add title cards or give --chapter times.")
    else:
        print(f"{len(kept)} chapters from {source}.")
    print("---")
    print(text, end="")
    print("---")
    if out_dir:
        name = os.path.splitext(os.path.basename(project))[0] or "video"
        path = os.path.join(out_dir, name + " description.txt")
        open(path, "w", encoding="utf-8").write(text)
        print("Saved " + path)


if __name__ == "__main__":
    main()
