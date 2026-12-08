---
name: title-cards
description: Add colored, high-contrast title cards (lower thirds) that slide in when each topic starts in a REAPER video, each with a sound in and out, placed away from the speaker's face. Use when the user asks for title cards, captions on screen, topic names, lower thirds, labels or text on the video.
---

# Title cards

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

Read the `edit-video` skill first. TOOLS = `%LOCALAPPDATA%\clip-cleanup`.

## Steps

1. **Word times.** Make sure `<MEDIA>\Subtitles\<name>.words.json` matches the current edit (run `make_subtitles.py` again if anything was cut or inserted since).
2. **Choose the cards with the user.** Read the transcript (words.json or the SRT), list the topics you would label with the words each card starts on, and ask for changes. Typical cards: the video title near the start, each company, game or person named as a new topic, a "Correction" card, a "Shout-out" card, and "Thanks for watching!" at the end.
3. **Write CARDS.json** in TOOLS\jobs, for example:
   `[{"text": "Naughty Dog", "at": "naughty dog"}, {"text": "Correction", "at": "hi this is", "after": "3:30"}, {"text": "Thanks for watching!", "at": "appreciate you", "hold": true}]`
   `at` is the words said when the card starts (or a time like "0:38.3"); `after` skips earlier mentions; `color` is optional ("#0E5C2F"); `hold` keeps the last card up until it fades to black with the video.
4. **Plan, then add.** `python title_cards.py jobs\CARDS.json --words "<words.json>" --plan-only` prints each card with its time, length, contrast and sounds. Read it to the user briefly, then run it again without `--plan-only`. `--replace` swaps out cards added before. `--top` puts cards at the top left if the face is low in the picture.
5. **Check the picture.** `python video_frame.py 3:06.4 jobs\frame.png` saves what the video shows at that time (works even if other windows cover the video window). Look at the widest card and a couple of others: the card must not cover the face and the text must be readable. Say what you checked.
6. **Check the sound**: master loudness (`mcp__reaper__measure_loudness`), true peak below -1 dB.

## What the tool guarantees (and why)

- Every card has its own color, and its text is white or black at a contrast of at least 7:1 (WCAG AAA), with a solid box and a border in the text color, so low-vision viewers can read it on any background.
- Cards slide in from the left over 0.35 s, stay about 3 s, slide out over 0.3 s, and never overlap.
- Sound: an existing sound effect within 0.7 s of the card counts as its entrance; otherwise a quick whoosh is added. A softer short whoosh plays as it leaves. No card sound lands within 0.12 s of another sound effect. Card sounds are tagged so `--replace` can remove them.
- Cards are video processor items on a "Title cards" track near the top (below "Fade"); REAPER item fades do not fade video, so do not try to fade cards with item fades.
