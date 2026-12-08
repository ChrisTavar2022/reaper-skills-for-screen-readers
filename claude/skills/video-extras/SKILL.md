---
name: video-extras
description: Extra video tools for a screen reader user in REAPER - slow motion, freeze frames and slow-motion replays; editing by what was said (cut from one phrase to another, find where a word is said, read the transcript with times); a picture check of the whole video (too dark, blurry, camera blocked, face out of frame); a vertical crop that follows the face; Shorts, TikToks and Reels cut from a long video; YouTube chapters and a ready-to-paste description with music credits; an MP3 or WAV of the sound only; and thumbnails with big readable text. Use when the user asks for any of these, for example "slow that down", "freeze on that moment", "replay that in slow motion", "cut the part where I talk about the weather", "where did I say...", "is the picture okay", "make a Short from this", "chapters", "description", "export the audio", "podcast MP3", or "make a thumbnail".
---

# Video extras

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

Read the `edit-video` skill first. TOOLS = `%LOCALAPPDATA%\clip-cleanup`; run each tool with `.venv\Scripts\python.exe` there. Every tool prints its usage with no arguments. Each change is one undo step (Ctrl+Z in REAPER).

## Slow motion, freeze frames, replays (`speed.py`)

- `speed.py slow 1:20 1:25 --rate 0.5`: that stretch plays at half speed, sound pitch kept (`--mute` silences it, good under a voiceover).
- `speed.py freeze 2:10 --for 3`: the picture holds for 3 seconds, silent.
- `speed.py replay 1:20 1:25 --rate 0.5`: right after 1:25 the moment plays again slowed, silent unless `--sound`. Offer a whoosh before it (`sound-effects`).
- `speed.py fast 3:00 3:40 --rate 2`: speed up a slow part.
- These make the video longer or shorter and move everything after them on every track. So do them after the clean-up but **before** sound effects, title cards, music and recording a voiceover. Run `make_subtitles.py` again afterwards. The user says times as they heard them; ask them to check by listening, and look at a frame with `video_frame.py` if you can see images.

## Editing by what was said (`edit_by_words.py`)

Needs a fresh `make_subtitles.py` run (its `.words.json`).
- `edit_by_words.py WORDS.json show [--from 2:00 --to 4:00]`: the transcript in lines with start times. Read it to find a topic the user describes ("the part about my car").
- `edit_by_words.py WORDS.json find "the weather"`: every place it is said, with words around it.
- `edit_by_words.py WORDS.json cut --from "anyway" --to "so yeah" --dry`: first say what would go (it prints the exact words and length), and confirm with the user. Then run it without `--dry`. `--after 1:30` picks a later place when the phrase is said more than once (it warns). `--words 5` cuts just that many words.
- The cut edges are moved into the real silences around the words, so neighbouring words stay whole. In a normal project the time is removed from every track and the gap closed. In a voiceover project only the voice is silenced there; the footage never moves.
- After each cut, run `make_subtitles.py` again before the next one, and redo zooms and captions if the video has them.

## Picture check (`picture_check.py`)

Looks at one picture every second (`--step 0.5` for more) of the edited video and reports, with times: too dark, washed out, the camera blocked or covered, blurry, and no face when the video otherwise shows a face. Only problems of 2 seconds or more. About a minute for a 10-minute video. Offer it before rendering. It reads the video files, so cards and captions are not part of it. Say what it checked and that it is automatic: it can miss things a person would notice.

## Vertical crop that follows the face (`vertical.py on --follow`)

Finds the face every second and moves the 9:16 crop with it, reframing only when the person moves and stays there for 2 seconds. It prints how often a face was found. When no face is found it keeps the middle; then use `--focus` and look at frames as in `edit-video`. For gameplay with a facecam, `vertical.py split --cam ...` is usually better.

## Shorts from a long video (`shorts.py`)

1. `make_subtitles.py`, then `shorts.py candidates WORDS.json` (30 to 60 seconds; `--min 15 --max 90` to change). It lists stretches that start and end at pauses, with their words.
2. Read them and suggest the best 2 or 3 to the user: a complete thought, a strong first sentence (the hook), something worth hearing at the end. Say each one's times and first words.
3. `shorts.py make 4:12 4:58`: a NEW project tab with only that part, starting at 0:00 (video and voice with their effects; no cards, captions, zooms, music or sound effects). The long video's tab is not changed.
4. In the new tab: `make_subtitles.py`, `captions.py WORDS.json --style pop`, `vertical.py on --follow`, a whoosh or music if wanted, then `render-video`. Ask where to save the new tab first.

## Chapters and description (`chapters.py`)

`chapters.py --out "<finished folder>" --intro "one or two lines about the video"` makes YouTube chapters from the title cards (or REAPER markers, or `--chapter 0:00=Intro --chapter 1:12=Gear`), following YouTube's rules (first at 0:00, at least 3, each 10 seconds or more), and adds credit lines for every song from the music library. It prints the text and saves "<project> description.txt". Read the text to the user. Run it after the last edit, because the times come from the timeline.

## Sound only: MP3 or WAV (`export_audio.py`)

`export_audio.py "<folder>" [--name NAME] [--kbps 128] [--wav]`: everything heard in REAPER as a 192 kbps MP3 (or a 24-bit WAV), with its length and loudness. Podcasts aim for about -16 LUFS. It never overwrites a file. Only when the user asks.

## Thumbnails (`thumbnail.py`)

1. `thumbnail.py pick` finds the 5 best moments (clear, sharp, well-lit face, as big as possible) and saves a small picture of each in the temp folder "thumbnail picks". Look at them if you can see images and describe each in one line (expression, what is in view), or let the user pick by time.
2. Ask for the text: 2 to 5 words work best (use | for two lines).
3. `thumbnail.py make 2:31 "I TRIED|EVERY SWEEP" "<folder>\<name> thumbnail.jpg" --color yellow`: 1280x720, very bold text with a black outline and shadow, placed away from the face. Colors: yellow, white, green, cyan, pink, orange, red. `--position top|bottom`, `--align left|center|right` override.
4. Look at the result and describe it honestly (is the text readable, is the face clear). It prints the contrast; the outline keeps it readable even when the contrast number is low.
