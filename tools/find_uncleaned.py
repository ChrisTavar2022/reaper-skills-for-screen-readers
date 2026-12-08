"""List clips in the open REAPER project that have not been cleaned up yet.

Usage: python find_uncleaned.py
Prints one line per clip: TRACK ITEM position length file  (track/item are 0-based),
or "none" when every speech clip is already cleaned. Sound effects and clips shorter
than 3 seconds are ignored.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_subtitles import dump_items

import paths  # noqa: E402
SKIP = tuple(os.path.normcase(d) for d in (paths.SFX_DIR, paths.MUSIC_DIR))

data = dump_items()
todo = [i for i in data["items"]
        if not i["cleaned"] and i["length"] >= 3 and os.path.exists(i["file"])
        and not os.path.normcase(i["file"]).startswith(SKIP)
        and i["track_name"].strip().lower() not in ("music", "sound effects")]
if not todo:
    print("none")
for i in todo:
    m, s = divmod(i["position"], 60)
    print(f"{i['track']} {i['item']} at {int(m)}:{s:06.3f} length {i['length']:.1f}s {i['file']}")
