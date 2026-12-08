---
name: voiceover
description: Record a voiceover or narration over existing footage in REAPER for a screen reader user - sports or jiu-jitsu breakdowns, talking over a vlog, gameplay or tutorial footage - set up a Voiceover track, clean the voice without cutting the footage, and turn the footage's own sound down while they talk (ducking). Use when the user wants to speak over a video, add a voiceover or narration, commentate footage, or asks for the footage to get quieter when they talk.
---

# Voiceover: talking over footage

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

Read the `edit-video` skill first. TOOLS = `%LOCALAPPDATA%\clip-cleanup`. Run `python formats.py voiceover` so the rest of the kit knows the format.

## The idea

The footage stays exactly as it is in time. The user's voice goes on its own track called "Voiceover". Because of that name, the subtitles, captions and noise remover all use the voiceover as the voice. Never run `start-cleanup` or `fast_pass.py` in a voiceover project: they cut time on every track, which would cut the footage.

## Steps

1. **Footage in.** Open the footage in a new project tab (see `edit-video`, starting a new video). If the user wants the footage itself shortened first (slow parts, dead time between rounds), do it now by time, before any recording, because later cuts would also cut the voice.
2. **Set up.** `python voiceover.py setup` adds the Voiceover track under the footage, armed, recording from input 1 with no monitoring (`--input 2` for another input). Tell the user, in short lines:
   - Wear headphones, so the footage's sound does not leak into the microphone.
   - Put the cursor where you want to start talking, then Ctrl+R to record; stop with Space (or Ctrl+R again, depending on their keys).
   - Record in as many pieces as you like. To redo a line, mark it with [ and ] and record again, or ask Claude to delete that piece.
   - The footage plays while you record, so you hear what you are talking about.
3. **Check.** `python voiceover.py` says how many pieces and how many seconds of voice were recorded.
4. **Clean the voice.** `python voiceover.py clean` (takes a minute or two): ums, uhs, breaths, coughs and throat clearing become silence on the Voiceover track only. Nothing moves, the footage is never touched. `--keep-breaths` and `--keep-ums` leave those in. Pauses are never shortened, because the footage keeps going.
5. **Voice sound.** `voice_sound.py studio` (or the user's choice; see `voice-sound`). It goes on the Voiceover track by itself.
6. **Duck.** `python voiceover.py duck` turns the footage's own sound down 12 dB while the user talks, and back up in the gaps (a quarter second early, half a second after). `--amount 8` is gentle, `--amount 20` almost gone (good when the footage has its own talking). `voiceover.py duck off` removes it. Run it again after recording more or after cleaning.
7. **Then as usual:** subtitles (`make_subtitles.py`, which transcribes the voiceover), captions on the video, title cards, music (ask; keep it quiet under both), sound effects where asked, final loudness check, render.

## Good to know

- The ducking writes volume points on the footage track. It replaces any volume points there, so mention that if the user made their own.
- Music added afterwards with `add-music` is separate; if both footage sound and music play under the voice, keep the music low.
- If the footage has someone else talking (a coach, a commentator), duck more (16 to 20 dB) so the two voices do not fight.
