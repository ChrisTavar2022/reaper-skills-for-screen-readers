"""Add colored, high-contrast title cards that slide in at the bottom left, each with a sound
when it comes in and a softer one when it leaves.

Usage: python title_cards.py CARDS.json [--words WORDS.json] [--top] [--no-sounds] [--replace] [--plan-only]

CARDS.json is a list, one card per topic, in any order:
  [
    {"text": "Naughty Dog", "at": "naughty dog"},             <- the card starts when these words are said
    {"text": "Correction", "at": "hi this is", "after": "3:30"},  <- first time said after 3:30
    {"text": "Sony", "at": "0:33.9", "color": "#0B3D91"},     <- or an exact time; optional color
    {"text": "Thanks for watching!", "at": "appreciate you", "hold": true}  <- stays up to the end
  ]
--words  word times from make_subtitles.py (the .words.json written next to the SRT). Needed when
         any card uses words for "at". Make subtitles again first if the edit changed.
--top    put cards at the top left instead (if the speaker's face is low in the frame)
--replace  remove the cards and card sounds this tool added before

Rules it follows (from what worked for a blind creator and their viewers):
  - every card has its own color; text is white or black, whichever gives at least 7:1 contrast
    (WCAG AAA). Given colors are darkened or lightened until they reach 7:1.
  - solid box with a border in the text color, bold text at 6.5% of the picture height
  - cards last about 3.2 s (2.4 to 4 s, so the exit sound lands in a quiet spot), never overlap
  - entrance: an existing sound effect within 0.7 s counts; otherwise a quick whoosh is added.
    Exit: a softer short whoosh. No sound is placed within 0.12 s of another sound effect.
  - a "hold" card stays up and fades with the picture at the end (no exit sound)
After running, check a few cards visually with video_frame.py if someone can look, and listen.
"""
import json, os, random, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import video_fx  # noqa: E402
import add_sfx  # noqa: E402

PALETTE = ["#4B1FA8", "#0B3D91", "#0E5C2F", "#A3122A", "#FF9F1C", "#6B3E00", "#00696B", "#FFD23F",
           "#C8102E", "#FFE600", "#FF8FC7", "#4FD1FF", "#A6E22E", "#8E1B8E", "#263238", "#52B043",
           "#FF6F61", "#1B5E20", "#E65100", "#311B92", "#B2FF59", "#006064", "#F48FB1", "#3E2723"]
# Preferred numbers in the original library; on another library, sounds are picked by folder and length.
IN_SOUNDS = [175, 177, 183, 186, 185, 176, 180, 105, 189, 182, 174, 179, 64, 65, 89, 115, 110, 121]
OUT_SOUNDS = [118, 188, 71, 57, 116, 187, 123, 117, 103, 177, 182, 105]
GAP = 0.12


def lum(c):
    def ch(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def readable(col):
    """Pick white or black text and nudge the card color until the contrast is at least 7:1."""
    fg = (1, 1, 1) if contrast(col, (1, 1, 1)) >= contrast(col, (0, 0, 0)) else (0, 0, 0)
    for _ in range(80):
        if contrast(col, fg) >= 7.0:
            break
        col = tuple(v * 0.95 for v in col) if fg == (1, 1, 1) else tuple(v + (1 - v) * 0.08 for v in col)
    return col, fg, contrast(col, fg)


def norm(s):
    return re.sub(r"[^a-z0-9' ]", "", s.lower()).split()


def find_words(words, phrase, after):
    p = norm(phrase)
    toks = [w[0] for w in words]
    for i in range(len(words)):
        if words[i][1] >= after and [re.sub(r"[^a-z0-9']", "", t) for t in toks[i:i + len(p)]] == p:
            return words[i][1]
    return None


def timeline_info():
    code = '''
write_result(string.format("%.4f", reaper.GetProjectLength(0)))
'''
    return float(paths.run_lua(code, name="cards_info"))


def remove_previous():
    code = video_fx.LUA_TRACK_HELPERS + '''
reaper.Undo_BeginBlock()
local removed = 0
local ct = find_track("Title cards")
if ct then removed = reaper.CountTrackMediaItems(ct) clear_track(ct) end
local st = find_track("Sound effects")
if st then
  for i = reaper.CountTrackMediaItems(st) - 1, 0, -1 do
    local it = reaper.GetTrackMediaItem(st, i)
    local _, tag = reaper.GetSetMediaItemInfo_String(it, "P_EXT:videotools", "", false)
    if tag == "cards" then reaper.DeleteTrackMediaItem(st, it) removed = removed + 1 end
  end
end
reaper.Undo_EndBlock("Remove title cards", -1)
write_result(tostring(removed))
'''
    return int(paths.run_lua(code, name="cards_remove"))


def main():
    args = sys.argv[1:]
    words_path = None
    if "--words" in args:
        k = args.index("--words")
        words_path = args[k + 1]
        del args[k:k + 2]
    top, no_sounds = "--top" in args, "--no-sounds" in args
    replace, plan_only = "--replace" in args, "--plan-only" in args
    args = [a for a in args if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    spec = json.load(open(args[0], encoding="utf-8"))
    words = json.load(open(words_path, encoding="utf-8")) if words_path else None

    cards, used_cols = [], set()
    pal = iter([c for c in PALETTE])
    for c in spec:
        at = str(c["at"])
        if re.fullmatch(r"[\d:.]+", at):
            start = paths.parse_time(at)
        else:
            if words is None:
                sys.exit(f'Card "{c["text"]}" uses words; give --words (from make_subtitles.py).')
            start = find_words(words, at, paths.parse_time(c.get("after", 0)))
            if start is None:
                sys.exit(f'Could not find the words "{at}" for card "{c["text"]}".')
        hx = c.get("color")
        if not hx:
            hx = next(x for x in pal if x not in used_cols)
        used_cols.add(hx)
        col, fg, ratio = readable(hexc(hx))
        cards.append({"start": round(max(0.0, start - 0.05), 3), "text": c["text"].replace('"', "'"),
                      "col": col, "fg": fg, "ratio": ratio, "hold": bool(c.get("hold"))})
    cards.sort(key=lambda c: c["start"])

    if replace and not plan_only:
        print("removed", remove_previous(), "earlier cards and card sounds")
    video_end = timeline_info()
    existing = [(p, p + l) for p, l in add_sfx.existing_sounds()]
    idx = {o["number"]: o for o in json.load(open(os.path.join(paths.SFX_DIR, "sound-index.json"), encoding="utf-8"))}
    quick = ("quick transitions", "whooshes and transitions")
    ins = [n for n in IN_SOUNDS if n in idx and idx[n]["folder"].lower() in quick] or         [n for n, o in sorted(idx.items()) if o["folder"].lower() in quick and 0.15 <= (o.get("seconds") or 9) <= 1.0]
    outs = [n for n in OUT_SOUNDS if n in idx and idx[n]["folder"].lower() in quick] or         [n for n, o in sorted(idx.items()) if o["folder"].lower() in quick and (o.get("seconds") or 9) <= 0.4]
    random.Random(3).shuffle(ins)
    random.Random(7).shuffle(outs)
    occupied = list(existing)

    def length(n):
        return idx[n].get("seconds") or 0.5

    def free(at, ln):
        return not any(a - GAP < at + ln and at < b + GAP for a, b in occupied)

    pairs, ii, oi = [], 0, 0
    for k, c in enumerate(cards):
        nxt = cards[k + 1]["start"] - 0.15 if k + 1 < len(cards) else video_end
        if c["hold"]:
            c["dur"] = round(video_end - c["start"], 3)
        if no_sounds or not ins:
            c.setdefault("dur", min(3.2, nxt - c["start"]))
            c["in"] = c["out"] = "none"
            continue
        if any(c["start"] - 0.7 <= a <= c["start"] + 0.5 for a, b in existing):
            c["in"] = "existing sound"
        else:
            c["in"] = "none (no quiet spot)"
            for t in range(len(ins)):
                n = ins[(ii + t) % len(ins)]
                if free(c["start"] - 0.12, length(n)):
                    pairs.append((c["start"] - 0.12, n, "in")); occupied.append((c["start"] - 0.12, c["start"] - 0.12 + length(n)))
                    ii += t + 1; c["in"] = f"#{n}"; break
        if c["hold"]:
            c["out"] = "fades with the video"
            continue
        c["out"] = "none (no quiet spot)"
        for d in (3.2, 3.0, 3.4, 2.8, 3.6, 2.6, 3.8, 2.4, 4.0):
            if c["start"] + d > nxt:
                continue
            at = c["start"] + d - 0.33
            ok = [n for n in outs[oi:] + outs[:oi] if free(at, length(n))]
            if ok:
                n = ok[0]; oi = (outs.index(n) + 1) % len(outs)
                c["dur"] = d; pairs.append((at, n, "out")); occupied.append((at, at + length(n)))
                c["out"] = f"#{n}"; break
        c.setdefault("dur", round(max(1.5, min(3.2, nxt - c["start"])), 3))

    for c in cards:
        print(f'{paths.fmt_time(c["start"])} {c["text"]} ({c["dur"]:.1f} s), contrast {c["ratio"]:.1f}:1 '
              f'{"white" if c["fg"] == (1, 1, 1) else "black"} text, sound in {c["in"]}, out {c["out"]}')
    if plan_only:
        return

    rows = []
    for at, n, kind in sorted(pairs):
        o = idx[n]
        path = os.path.join(paths.SFX_DIR, o["folder"], o["file"])
        g = min(12.0, -10.0 - add_sfx.peak_db(path)) - 1.0 - (2.0 if kind == "out" else 0.0)
        rows.append((at, path, g, f"#{n} {os.path.splitext(o['file'])[0]}", kind))
    chunks = []
    for c in cards:
        code = video_fx.fill(video_fx.CARD_CODE, text=c["text"], r=f'{c["col"][0]:.3f}', g=f'{c["col"][1]:.3f}',
                             b=f'{c["col"][2]:.3f}', tc=int(c["fg"][0]), dur=f'{c["dur"]:.3f}', hold=int(c["hold"]),
                             size="0.065", x="0.04", y="0.20" if top else "0.80")
        chunks.append(video_fx.item_chunk(c["start"], c["dur"], "Card: " + c["text"], code))
    lua = video_fx.LUA_TRACK_HELPERS + '''
local chunks = {
%s
}
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
local idx = find_track("Fade") and 1 or 0
local ct = ensure_top_track("Title cards", idx)
for _, ch in ipairs(chunks) do add_chunk_item(ct, ch) end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock("Add title cards", -1)
write_result(tostring(#chunks))
''' % ",\n".join(paths.lua_str(ch) for ch in chunks)
    n = int(paths.run_lua(lua, name="cards"))
    s = add_sfx.insert(rows, "Title card sounds", tag="cards") if rows else 0
    print(f"{n} cards and {s} card sounds added (two undo steps)")


if __name__ == "__main__":
    main()
