"""Rebuild the sound effects pages from the Sound Effects folder.

Usage: python build_sfx_pages.py
Keeps every existing sound's number (from sound-index.json); new files get the next
numbers. Writes:
  Documents/REAPER/Sound effects player.html  - play buttons, numbered
  Documents/REAPER/Sound Effects/Sound effects list.html - who made each sound
  Documents/REAPER/Sound Effects/sound-index.json
"""
import html, json, os, re, subprocess, urllib.parse

import imageio_ffmpeg

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
DOCS = paths.DOCS
SFX = os.path.join(DOCS, "Sound Effects")
INDEX = os.path.join(SFX, "sound-index.json")
CREDITS = os.path.join(SFX, "credits.json")
FF = imageio_ffmpeg.get_ffmpeg_exe()
e = html.escape


def duration(p):
    err = subprocess.run([FF, "-hide_banner", "-i", p], capture_output=True, text=True, errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


old = json.load(open(INDEX, encoding="utf-8")) if os.path.exists(INDEX) else []
credits = json.load(open(CREDITS, encoding="utf-8")) if os.path.exists(CREDITS) else []
cred = {(c["folder"], c["file"]): c for c in credits}

present = []
for f in sorted(d for d in os.listdir(SFX) if os.path.isdir(os.path.join(SFX, d))):
    for x in sorted(os.listdir(os.path.join(SFX, f))):
        if x.lower().endswith((".mp3", ".wav", ".ogg", ".flac")):
            present.append((f, x))

known = {(o["folder"], o["file"]): o for o in old}
index, used = [], set()
for key in present:
    if key in known:
        o = dict(known[key])
        index.append(o)
        used.add(o["number"])
nxt = max(used, default=0) + 1
new = 0
for key in present:
    if key not in known:
        index.append({"number": nxt, "folder": key[0], "file": key[1], "seconds": None})
        nxt += 1
        new += 1
for o in index:
    if o.get("seconds") is None:
        o["seconds"] = duration(os.path.join(SFX, o["folder"], o["file"]))
index.sort(key=lambda o: o["number"])
json.dump(index, open(INDEX, "w", encoding="utf-8"), indent=1)

folders = sorted({o["folder"] for o in index})
STYLE = ('body{font-family:Segoe UI,Arial,sans-serif;max-width:60rem;margin:1rem auto;padding:0 1rem;line-height:1.5}'
         'table{border-collapse:collapse;width:100%;margin:0 0 1.5rem}th,td{border:1px solid #999;padding:.3rem .5rem;text-align:left}'
         'th{background:#eee}caption{text-align:left;font-weight:bold}button{font-size:1rem;padding:.2rem .6rem}'
         'button[aria-pressed=true]{background:#2a6;color:#fff}')

# Player page.
out = ['<!DOCTYPE html>', '<html lang="en"><head><meta charset="utf-8">',
       '<meta name="viewport" content="width=device-width, initial-scale=1">',
       '<title>Sound effects player</title>', f'<style>{STYLE}</style></head><body>',
       '<h1>Sound effects player</h1>',
       f'<p>{len(index)} sounds. Every sound has a number that never changes. Press a Play button to hear it, '
       'press it again or press Escape to stop. To use one in a video, tell Claude the number or name and the time, '
       'for example: "at 0:31.250 insert number 12".</p>',
       '<ul><li>H moves between folders (level 2 headings), T between tables, B between buttons. The Search heading is first; '
       'after typing in the search box, press Enter to jump to the first matching Play button.</li>'
       '<li>In a table, the columns are: Number, Play button, Length in seconds, File name. Sounds are listed by number, so the newest are at the end of each table.</li>'
       '<li>All sounds are public domain (CC0): free for YouTube, no credit needed. Who made each one is in "Sound Effects\\Sound effects list.html".</li></ul>',
       '<h2>Search</h2>',
       '<form id="search" role="search" onsubmit="return false">',
       '<p><label for="q">Search by name, folder or number</label> <input id="q" type="search" autocomplete="off"></p>',
       '<p><label for="minlen">At least this many seconds long</label> <input id="minlen" type="number" min="0" step="0.1" inputmode="decimal"></p>',
       '<p><label for="maxlen">At most this many seconds long</label> <input id="maxlen" type="number" min="0" step="0.1" inputmode="decimal"></p>',
       '<p><button type="button" id="clear">Clear search</button></p>',
       '<p>Results update as you type. Leave a box empty to ignore it. For example, type whoosh and 1 in the "at most" box '
       'for whooshes up to 1 second long. Folders with no matches are hidden.</p>',
       '</form>',
       '<p id="results" role="status" aria-live="polite" aria-atomic="true"></p>',
       '<p id="status" role="status" aria-live="polite"></p>']
for f in folders:
    rows = [o for o in index if o["folder"] == f]
    out.append(f'<section data-folder="{e(f)}">')
    out.append(f'<h2>{e(f)} (<span class="count">{len(rows)}</span>)</h2>')
    out.append(f'<table><caption>{e(f)}</caption><thead><tr><th scope="col">Number</th><th scope="col">Play</th>'
               '<th scope="col">Length</th><th scope="col">File name</th></tr></thead><tbody>')
    for o in rows:
        name = os.path.splitext(o["file"])[0]
        href = "Sound%20Effects/" + urllib.parse.quote(f) + "/" + urllib.parse.quote(o["file"])
        secs = "" if o["seconds"] is None else f'{o["seconds"]:.1f} s'
        text = f'{o["number"]} {f} {name}'.lower()
        out.append(f'<tr data-num="{o["number"]}" data-sec="{"" if o["seconds"] is None else round(o["seconds"], 2)}" data-text="{e(text)}">'
                   f'<td>{o["number"]}</td><td><button type="button" aria-pressed="false" data-src="{e(href)}" '
                   f'data-name="{o["number"]}, {e(name)}">Play {o["number"]}: {e(name)}</button></td>'
                   f'<td>{secs}</td><td>{e(o["file"])}</td></tr>')
    out.append('</tbody></table></section>')
out.append('''<script>
const status = document.getElementById("status");
let audio = null, current = null;
function stop(msg) {
  if (audio) { audio.pause(); audio = null; }
  if (current) { current.setAttribute("aria-pressed", "false"); current = null; }
  if (msg) status.textContent = msg;
}
document.querySelectorAll("button[data-src]").forEach(b => b.addEventListener("click", () => {
  const same = current === b;
  stop(same ? "Stopped" : "");
  if (same) return;
  audio = new Audio(b.dataset.src);
  current = b;
  b.setAttribute("aria-pressed", "true");
  audio.addEventListener("ended", () => { if (current === b) stop("Finished " + b.dataset.name); });
  audio.addEventListener("error", () => stop("Could not play " + b.dataset.name));
  audio.play().then(() => { status.textContent = "Playing " + b.dataset.name; })
       .catch(() => stop("Could not play " + b.dataset.name));
}));
document.addEventListener("keydown", ev => { if (ev.key === "Escape") stop("Stopped"); });

// Search by words (all must match, in any order), by number, and by length in seconds.
const q = document.getElementById("q"), minlen = document.getElementById("minlen"),
      maxlen = document.getElementById("maxlen"), results = document.getElementById("results");
let timer = null;
function filter() {
  const words = q.value.toLowerCase().split(/\\s+/).filter(Boolean);
  const lo = minlen.value === "" ? null : parseFloat(minlen.value);
  const hi = maxlen.value === "" ? null : parseFloat(maxlen.value);
  let total = 0, shown = 0, folders = 0;
  document.querySelectorAll("section[data-folder]").forEach(sec => {
    let n = 0;
    sec.querySelectorAll("tbody tr").forEach(tr => {
      total++;
      const sec_ = tr.dataset.sec === "" ? null : parseFloat(tr.dataset.sec);
      let ok = words.every(w => /^\\d+$/.test(w) ? tr.dataset.num === w || tr.dataset.text.includes(w) : tr.dataset.text.includes(w));
      if (ok && lo !== null) ok = sec_ !== null && sec_ >= lo;
      if (ok && hi !== null) ok = sec_ !== null && sec_ <= hi;
      tr.hidden = !ok;
      if (ok) n++;
    });
    sec.hidden = n === 0;
    sec.querySelector(".count").textContent = n;
    if (n) folders++;
    shown += n;
  });
  const searching = words.length || lo !== null || hi !== null;
  clearTimeout(timer);
  timer = setTimeout(() => {
    results.textContent = !searching ? "" :
      shown === 0 ? "No sounds match" :
      shown + (shown === 1 ? " sound matches" : " sounds match") + " in " + folders + (folders === 1 ? " folder" : " folders");
  }, 400);
}
[q, minlen, maxlen].forEach(el => el.addEventListener("input", filter));
q.addEventListener("keydown", ev => {
  if (ev.key === "Enter") { const b = document.querySelector("tbody tr:not([hidden]) button"); if (b) b.focus(); }
});
document.getElementById("clear").addEventListener("click", () => {
  q.value = ""; minlen.value = ""; maxlen.value = ""; filter(); results.textContent = "Search cleared, showing all sounds"; q.focus();
});
</script>
</body></html>''')
open(os.path.join(DOCS, "Sound effects player.html"), "w", encoding="utf-8").write("\n".join(out))

# Credits list page.
out = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Sound effects list and sources</title>',
       f'<style>{STYLE}</style></head><body>', '<h1>Sound effects list and sources</h1>',
       f'<p>{len(index)} free sound effects from Freesound.org. Every one is Creative Commons 0 (public domain): free to use in '
       'YouTube videos, including monetized ones, and no credit is needed. Each folder is a level 2 heading; each table lists '
       'the number (the same as in the player page), the file name, who made it and its Freesound page.</p>']
for f in folders:
    rows = [o for o in index if o["folder"] == f]
    out.append(f'<h2>{e(f)} ({len(rows)})</h2><table><caption>{e(f)}</caption><thead><tr><th scope="col">Number</th>'
               '<th scope="col">File</th><th scope="col">Creator</th><th scope="col">Source page</th></tr></thead><tbody>')
    for o in rows:
        c = cred.get((f, o["file"]), {})
        link = f'<a href="{e(c["url"])}">Freesound page</a>' if c.get("url") else ""
        out.append(f'<tr><td>{o["number"]}</td><td>{e(o["file"])}</td><td>{e(c.get("author", ""))}</td><td>{link}</td></tr>')
    out.append('</tbody></table>')
out.append('</body></html>')
open(os.path.join(SFX, "Sound effects list.html"), "w", encoding="utf-8").write("\n".join(out))
print(f"{len(index)} sounds, {new} new (numbers {nxt - new}-{nxt - 1})" if new else f"{len(index)} sounds, none new")
