"""Add more CC0 sounds from Freesound to one folder of the sound effects library.

Usage: python get_more_sfx.py PACKDIR FOLDER "query:count:maxseconds" ...
Skips sounds already downloaded (by Freesound id in PACKDIR/credits.json) and appends
the new ones to credits.json. Files are written to PACKDIR/FOLDER.
"""
import html, json, os, re, sys, time, urllib.parse, urllib.request

pack, folder, specs = sys.argv[1], sys.argv[2], sys.argv[3:]
UA = {"User-Agent": "Mozilla/5.0 (sound-effects starter pack script)"}
cpath = os.path.join(pack, "credits.json")
credits = json.load(open(cpath, encoding="utf-8"))
seen = {re.search(r"/sounds/(\d+)/", c["url"]).group(1) for c in credits}
seen_titles = {c["title"].strip().lower() for c in credits}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def clean(name):
    name = re.sub(r"\.(wav|mp3|aif+|flac|ogg)$", "", name, flags=re.I)
    name = re.sub(r"[_]+", " ", name)
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    return re.sub(r"\s+", " ", name).strip()[:60] or "sound"


added = 0
for spec in specs:
    query, count, maxdur = spec.rsplit(":", 2)
    count, maxdur = int(count), float(maxdur)
    got = 0
    for page in (1, 2):
        if got >= count:
            break
        url = "https://freesound.org/search/?" + urllib.parse.urlencode({
            "q": query, "f": f'license:"Creative Commons 0" duration:[0 TO {maxdur}]',
            "s": "num_downloads desc", "page": page})
        text = get(url).decode("utf-8", "replace")
        time.sleep(1)
        for block in text.split('data-sound-id="')[1:]:
            if got >= count:
                break
            sid = block.split('"', 1)[0]
            mp3 = re.search(r'data-mp3="([^"]+)"', block)
            title = re.search(r'href="(/people/([^/]+)/sounds/\d+/)" title="([^"]*)"', block)
            if not (mp3 and title) or sid in seen:
                continue
            t = html.unescape(title.group(3))
            if t.strip().lower() in seen_titles:
                continue
            seen.add(sid)
            seen_titles.add(t.strip().lower())
            data = get(mp3.group(1).replace("-lq.mp3", "-hq.mp3"))
            time.sleep(0.5)
            if not (data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
                continue
            d = os.path.join(pack, folder)
            os.makedirs(d, exist_ok=True)
            name = clean(t)
            dest, k = os.path.join(d, name + ".mp3"), 2
            while os.path.exists(dest):
                dest, k = os.path.join(d, f"{name} {k}.mp3"), k + 1
            open(dest, "wb").write(data)
            credits.append({"folder": folder, "file": os.path.basename(dest), "title": t,
                            "author": title.group(2), "url": "https://freesound.org" + title.group(1)})
            got += 1
            added += 1
    print(f"{query}: {got}", flush=True)

json.dump(credits, open(cpath, "w", encoding="utf-8"), indent=1)
print("added", added)
