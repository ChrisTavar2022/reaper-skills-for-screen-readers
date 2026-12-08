---
name: add-music
description: Add background music under a REAPER video for a screen reader user - timed to the video, stopping when it ends, quiet under the voice, with a silent slowed ending and fade to black - and download free music for future videos. Use when the user wants background music, a song under the video, the music louder or quieter, or more music in their library.
---

# Background music

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

Read the `edit-video` skill first. TOOLS = `%LOCALAPPDATA%\clip-cleanup`.

## Adding music to the video

1. Do this after the clean-up and fast-paced pass (later cuts would put the music out of step).
2. `python add_music.py "<song file>"`. It adds a "Music" track with the song from 0:00, cut at the end of the video, fades in over 2 s and out over 5 s, and sets the level from the song's measured loudness so the music sits about 19 dB under a -14 LUFS voice. It also adds a 3.4 s silent ending: the last moment of the video slowed down with its sound muted. That way the goodbye is never cut off while the picture fades to black on a "Fade" track. One undo step.
   - `--under 16` is louder, `--under 22` quieter. To change the level later, just set the Music track volume (`mcp__reaper__set_track_volume`), 3 dB at a time.
   - `--no-tail` fades the last 1.5 s instead; `--replace` swaps the song.
3. Measure the master loudness. If the true peak is above -1 dB, find where (measure halves of the timeline), then lower the master by the difference rather than adding a limiter.
4. Ask the user to listen to the first 20 seconds and the ending. Offer a level change in steps of 3 dB.

## Music the user may use

- Only music that is licensed for their videos. Commercial hits ("trending TikTok songs") are not, even with credit: YouTube's Content ID will claim or mute the video. Say so kindly and offer free alternatives in the same style.
- The library is `<MEDIA>\Music`. Each source folder has "Credits for descriptions.txt" with the exact lines to paste into the video description for each song used. Remind the user to paste the credit for the song they used.
- Kevin MacLeod (CC BY 4.0): `python get_kevin_macleod.py` (starter set of about 90) or with titles.
- ccMixter (CC BY, instrumentals by genre): `python get_ccmixter.py`. It skips NonCommercial and ShareAlike licenses.
- NoCopyrightSounds and Openverse block automated downloads (Cloudflare). Do not try to get around that; tell the user they can download from those sites in a browser.
- A song the user owns (for example a game soundtrack they bought) is their call; mention the Content ID risk once.
