---
name: video-style-preferences
description: Default video style choices (pace, sounds, music, cards, outro) to use unless the user says otherwise
metadata:
  type: feedback
---

Defaults that a blind creator chose and liked on a finished video. Use them unless this user says otherwise, and update this file when they do.

- Clean-up: tight mode at snappiness 4 (fillers, stutters, hmms, breaths and coughs cut, pauses shortened to 0.15 s), no automatic whooshes at cuts. Breaths are cut, not turned down. Modes: tight, balanced, natural (`modes.py`).
- Sound effects: a quick random whoosh at every topic change, fun hits at jokes, never two sounds at once.
- Title cards: one per topic, each its own color, 7:1 contrast text, lower left, clear of the face, with a whoosh in and a softer whoosh out.
- Music: an instrumental about 19 dB under the voice, cut exactly at the end of the video, fading out with the picture.
- Ending: a silent slowed ending after the last words, fading to black, with a bell ding (not a boom) as the outro.
- Loudness: -14 LUFS, true peak below -1 dB. Subtitles as SRT for YouTube.
- Never save, render or delete without being asked.

**Why:** these are the choices the creator asked for or approved while editing, so a new video starts from the same style.
**How to apply:** follow them as defaults in the video skills, and ask before departing from them.

Related: [[screen-reader-user]], [[reaper-video-tools]]
