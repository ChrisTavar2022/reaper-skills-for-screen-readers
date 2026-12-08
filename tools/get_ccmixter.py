"""Download top-rated CC BY instrumental tracks from ccMixter into Documents/REAPER/Music/ccMixter/<genre>."""
import json, os, re, time, urllib.parse, urllib.request
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
ROOT = os.path.join(paths.MUSIC_DIR, "ccMixter")
UA = {"User-Agent": "Mozilla/5.0 (music library script)"}
GENRES = {  # folder: (tags, count)
    "Hip hop and lo-fi beats": ("hip_hop,instrumental", 8),
    "Electronic and dance": ("electronic,instrumental", 8),
    "Chill and downtempo": ("chill,instrumental", 6),
    "Funk and groove": ("funk,instrumental", 6),
    "Upbeat and happy": ("upbeat,instrumental", 6),
    "Cinematic and ambient": ("ambient,instrumental", 6),
}
import subprocess
def get(url, ref=None):
    return subprocess.run(["curl", "-s", "-L", "--max-time", "120", "-A", UA["User-Agent"]] + (["-e", ref] if ref else []) + [url],
                          capture_output=True, check=True).stdout
def secs(ps):
    p = [int(x) for x in ps.split(":")]
    return p[0] * 60 + p[1] if len(p) == 2 else p[0] * 3600 + p[1] * 60 + p[2]
cpath = os.path.join(ROOT, "credits.json")
os.makedirs(ROOT, exist_ok=True)
credits = json.load(open(cpath, encoding="utf-8")) if os.path.exists(cpath) else []
seen = {c["id"] for c in credits}
for folder, (tags, want) in GENRES.items():
    rows = []
    for off in (0, 20, 40):
        q = urllib.parse.urlencode({"f": "json", "lic": "by", "tags": tags, "sort": "rank", "limit": 20, "offset": off})
        try:
            rows += json.loads(get("https://ccmixter.org/api/query?" + q))
        except Exception as ex:
            print("  page failed:", ex)
    got = 0
    for r in rows:
        if got >= want:
            break
        if r["upload_id"] in seen or "nc" in r["license_url"] or "sa" in r["license_url"].split("/licenses/")[1].split("/")[0]:
            continue
        mp3 = next((f for f in r["files"] if f["file_name"].lower().endswith(".mp3")), None)
        if not mp3:
            continue
        ps = mp3["file_format_info"].get("ps", "0:00")
        if not 60 <= secs(ps) <= 420:
            continue
        data = get(mp3["download_url"], r["file_page_url"])
        if not (data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
            continue
        d = os.path.join(ROOT, folder); os.makedirs(d, exist_ok=True)
        name = re.sub(r'[<>:"/\|?*]', "", f'{r["upload_name"]} - {r["user_name"]}').strip()[:80]
        open(os.path.join(d, name + ".mp3"), "wb").write(data)
        feat = r["upload_extra"].get("featuring") or ""
        credits.append({"id": r["upload_id"], "folder": folder, "file": name + ".mp3", "title": r["upload_name"],
                        "artist": r["user_real_name"] or r["user_name"], "featuring": feat, "length": ps,
                        "url": r["file_page_url"], "license": r["license_name"], "license_url": r["license_url"]})
        seen.add(r["upload_id"]); got += 1
        time.sleep(1)
    print(f"{folder}: {got}", flush=True)
json.dump(credits, open(cpath, "w", encoding="utf-8"), indent=1)
with open(os.path.join(ROOT, "Credits for descriptions.txt"), "w", encoding="utf-8") as f:
    f.write("ccMixter music - Creative Commons Attribution. Paste the lines for each song you use into the video description.\n\n")
    for c in credits:
        ft = f' (feat. {c["featuring"]})' if c["featuring"] else ""
        f.write(f'"{c["title"]}" by {c["artist"]}{ft}\n{c["url"]}\nLicensed under Creative Commons {c["license"]}: {c["license_url"]}\n\n')
print("total", len(credits))
