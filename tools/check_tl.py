"""Check that the speech track has no gaps or overlaps (run after inserting or moving clips).

Usage: python check_tl.py
Prints the gaps/overlaps on the speech track, the speech end, and the first sound effect times.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_subtitles as ms  # noqa: E402

d = ms.dump_items()
items = [i for i in d["items"] if os.path.exists(i["file"])]
track = ms.speech_track(items)
it = sorted([i for i in items if i["track"] == track], key=lambda i: i["position"])
bad, prev = 0, None
for k, i in enumerate(it):
    if prev and abs(i["position"] - (prev["position"] + prev["length"])) > 0.01:
        bad += 1
        if bad <= 8:
            print("gap/overlap before clip", k, round(prev["position"] + prev["length"], 3), "->",
                  round(i["position"], 3), os.path.basename(i["file"]))
    prev = i
print(len(it), "speech clips on track", track + 1, "-", bad, "gaps/overlaps, speech ends at",
      round(it[-1]["position"] + it[-1]["length"], 3))
s = sorted([i for i in items if i["track_name"].strip().lower() == "sound effects"], key=lambda i: i["position"])
print(len(s), "sound effects", [round(x["position"], 2) for x in s][:12])
