---
name: sound-effects
description: Add sound effects to a video in REAPER for a screen reader user - numbered sounds at given times ("at 0:31.250 insert number 12"), quick whooshes at every topic change, hits and comedy sounds at jokes - and grow the sound library with free CC0 sounds. Use when the user asks for sound effects, whooshes, transitions, hits, dings, meme sounds or more sounds in the library.
---

# Sound effects

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

Read the `edit-video` skill first for how to talk and where things are. TOOLS = `%LOCALAPPDATA%\clip-cleanup`.

## The library

- `<MEDIA>\Sound Effects`, one folder per kind (Whooshes and transitions, Quick transitions, Impacts and booms, Comedy, Notifications and dings, Pops and clicks, Record scratches, Risers and builds, Game show, Glitches, ...).
- Every sound has a stable number in `<MEDIA>\Sound Effects\sound-index.json` (number, folder, file, seconds). `<MEDIA>\Sound effects player.html` is an accessible page that lists and plays them by number, with search. The user picks sounds by number.
- `credits.json` keeps who made each sound. Freesound CC0 sounds need no credit.

## Placing sounds

- Exact requests: `python add_sfx.py 0:31.250 12 1:05 44` (pairs of time and number). It puts them on the "Sound effects" track (made at -2 dB if missing), evens out their level (peak about -11 dBFS) and skips any that would play on top of another sound effect, saying so. `--allow-overlap` only if the user wants stacking.
- Topic changes and jokes: use the word times from `<MEDIA>\Subtitles\<name>.words.json` (written by `make_subtitles.py`; make it again if the edit changed). Find the first words of each new topic and put a quick whoosh (Quick transitions or Whooshes) 0.2 s before them. Put fitting sounds after punchlines: a ding after a success, a buzzer after "I doubt it", a record scratch after a surprise, a camera shutter after a pose, a doorbell for "hello".
- Pick whooshes at random and avoid repeating the same one close together. Keep at least 0.12 s between sounds: two sounds at once blur together for the listener.
- Ask the user what they like. One creator loved whooshes and golf hits; they wanted a ding (not a boom) for the outro.
- Before reporting, list every sound added as "m:ss name - why", and offer to play-check any of them.

## Getting more sounds (legal sources only)

- No library yet: `python get_starter_sfx.py` (about 230 CC0 sounds in the standard folders, numbered, with the player page; 10 to 20 minutes).
- `python get_more_sfx.py PACKDIR FOLDER "query:count:maxseconds" ...` downloads CC0 sounds from Freesound (no credit needed), skipping ones already in PACKDIR\credits.json. Download into a staging folder (for example `%LOCALAPPDATA%\sfx-download\pack`) with the same folder names, listen to or read the titles, drop wrong ones, copy the keepers into the matching library folder, merge their credits into the library's credits.json, then run `python build_sfx_pages.py` to give them numbers and rebuild the player page. Existing numbers never change.
- Meme sounds: CC0 remakes exist on Freesound for some ("bruh", Vine-style boom as "bass impact"). Do not download sounds marked NonCommercial if the user's channel earns money, and never rip sounds from TikTok, games or TV.
- Put new sounds in the existing folders, not new ones, unless the user asks.
