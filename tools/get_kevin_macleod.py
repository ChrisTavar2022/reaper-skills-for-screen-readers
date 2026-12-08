"""Download Kevin MacLeod songs (incompetech.com, Creative Commons Attribution 4.0).

Usage: python get_kevin_macleod.py                 (a starter set of about 90 popular songs)
       python get_kevin_macleod.py "Sneaky Snitch" "Hyperfun"   (just these titles)

Files go to <Documents>\\REAPER\\Music\\Kevin MacLeod. Songs already there are skipped.
"Credits for descriptions.txt" in that folder is rewritten with the exact credit lines to paste
into a video description for every song in the folder. Free for monetized videos with that credit.
"""
import os, subprocess, sys, time, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

STARTER = """Sneaky Snitch|Monkeys Spinning Monkeys|Fluffing a Duck|Investigations|Wallpaper|Local Forecast - Elevator|
Carefree|Scheming Weasel faster|Pixel Peeker Polka - faster|Merry Go|Run Amok|Life of Riley|Hitman|Cut and Run|Funkorama|
Hyperfun|Bossa Antigua|Airport Lounge|Daily Beetle|Happy Alley|Itty Bitty 8 Bit|Pamgaea|Volatile Reaction|
Movement Proposition|Lobby Time|Easy Lemon|Inspired|Werq|Fretless|Chill Wave|Thinking Music|Kool Kats|Off to Osaka|
Sweeter Vermouth|Spazzmatica Polka|Cheery Monday|Funky Chunk|Bit Quest|Fearless First|Gonna Start|Blippy Trance|
Fuzzball Parade|Jaunty Gumption|Hidden Agenda|Ouroboros|The Lift|Rollin at 5|Vivacity|Late Night Radio|Chipper Doodle v2|
Voxel Revolution|Pixelland|Mining by Moonlight|Ether Vox|Cyborg Ninja|Bit Shift|Stay the Course|Tech Talk|Funk Game Loop|
Groove Grove|Beauty Flow|Disco Medusae|Electrodoodle|Funky Boxstep|Getting it Done|Le Grand Chase|Raving Energy|Rhinoceros|
Show Your Moves|Bass Walker|Wholesome|Hep Cats|Upbeat Forever|Galactic Rap|Super Power Cool Dude|Neon Laser Horizon|
Space Fighter Loop|Ghost Dance|Rocket|Fun in a Bottle|Chill|Lasting Hope|Laid Back Guitars|Smooth Lovin|Pinball Spring|
Overworld|Arcadia|Crusade|Heroic Age"""

BASE_URL = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/"


def main():
    titles = sys.argv[1:] or [t.strip() for t in STARTER.replace("\n", "").split("|") if t.strip()]
    folder = os.path.join(paths.MUSIC_DIR, "Kevin MacLeod")
    os.makedirs(folder, exist_ok=True)
    got, missing = 0, []
    for t in titles:
        dest = os.path.join(folder, t + ".mp3")
        if os.path.exists(dest):
            continue
        r = subprocess.run(["curl", "-s", "-L", "-A", "Mozilla/5.0", "-o", dest, "-w", "%{http_code}",
                            BASE_URL + urllib.parse.quote(t) + ".mp3"], capture_output=True, text=True)
        if r.stdout.strip() == "200" and os.path.exists(dest) and os.path.getsize(dest) > 200000:
            got += 1
            print("got", t, flush=True)
        else:
            if os.path.exists(dest):
                os.remove(dest)
            missing.append(t)
        time.sleep(1)
    with open(os.path.join(folder, "Credits for descriptions.txt"), "w", encoding="utf-8") as f:
        f.write("Kevin MacLeod music - Creative Commons Attribution 4.0. "
                "Paste the lines for each song you use into the video description.\n\n")
        for fn in sorted(os.listdir(folder)):
            if fn.lower().endswith(".mp3"):
                f.write(f'"{fn[:-4]}" Kevin MacLeod (incompetech.com)\n'
                        "Licensed under Creative Commons: By Attribution 4.0 License\n"
                        "http://creativecommons.org/licenses/by/4.0/\n\n")
    print(f"{got} new songs in {folder}")
    if missing:
        print("Not found (check the exact title on incompetech.com):", ", ".join(missing))


if __name__ == "__main__":
    main()
