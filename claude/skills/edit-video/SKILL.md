---
name: edit-video
description: The whole workflow for editing a video (YouTube, commentary, podcast, vlog, gameplay, music, voiceover, social media or story format) in REAPER with a blind creator who uses a screen reader, and the order the other video skills run in. Use when the user wants to edit, finish, polish or work on a video in REAPER, asks "what's next" on a video, asks what Claude can do with their video, or picks a video format or style (podcast, YouTube, commentary, vlog, gameplay, music recording, social media, TikTok, Shorts, story), or asks for zooms or punch-ins. The extras (slow motion, edit by words, picture check, Shorts, chapters, MP3, thumbnails) are in `video-extras`.
---

# Editing a video in REAPER with a screen reader user

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

The user is blind and uses a screen reader (NVDA or JAWS) with OSARA in REAPER. They hear everything; they cannot see the timeline, the video or colours.

## How to talk

- Short plain sentences and lists. Never use tables. Say times as m:ss (for example 3:32).
- Say what you are about to do in one line before long steps, and give a one-line progress note during waits.
- Never save, render, delete or overwrite without the user asking in this conversation. Before deleting files, list exactly what goes and ask, because it cannot be undone.
- Report what you checked and how (listened in a window, measured, looked at a frame). If something was not checked, say so.

## Tools

- TOOLS = `%LOCALAPPDATA%\clip-cleanup`. Run Python there: `.venv\Scripts\python.exe tool.py`. Every tool prints its usage with no arguments.
- MEDIA = `Documents\REAPER` (print it: `python -c "import paths; print(paths.DOCS)"` in TOOLS). It holds `Sound Effects`, `Music` and `Subtitles`.
- REAPER is driven through the `reaper` MCP server (start with `mcp__reaper__get_project_summary`) and by running Lua in the open REAPER: `paths.run_lua(code)` in Python, or `reaper.exe -nonewinst file.lua`.
- If REAPER does not answer, a dialog is open (message box, script error, the evaluation reminder, the render window): ask the user to close it. If tools or keys seem missing, use the `setup-video-tools` skill (`check_setup.py`).

## The first time with a new user

Check memory for their preferences. If none, ask these once, in one short list, and save the answers as memory files:
- Where finished videos go (a folder), and where raw recordings are kept.
- Their style: fast-paced or relaxed pauses; sound effects yes or no; title cards yes or no; background music yes or no.
- Anything about their channel to keep in mind (for example kids' content, so no crude meme sounds).
Then use the defaults in the starter memory file `video-style-preferences` for anything they did not answer.

## Starting a new video

If REAPER has no project open with the recording:
1. Ask for the recording file (or find the newest video in their recordings folder and confirm it by name).
2. Open a new project tab (action 40859), insert the file at 0:00 on a track named "Voice" (`mcp__reaper__insert_audio_file`, then name the track), and set the project frame rate and video size from the file if asked.
   Then run `python phone_video.py`: iPhone videos (HEVC, 10-bit HDR) play black in REAPER and would render black. If it lists any, run `python phone_video.py fix` (about a minute per 5 minutes of video): it makes standard copies in the project's "Converted" folder and swaps the clips over, keeping every cut. Do this again for any phone clip added later. The originals are never changed.
3. Ask where to save the project, then save it (`mcp__reaper__save_project`) so later steps have a project folder.
4. Ask which **format** this video is, as a short list (skip if the user already said, or memory says they always use one):
   - Podcast: natural, minimal cuts, no sounds added, studio voice.
   - YouTube: balanced cuts, title cards and background music.
   - Social media: quick tight cuts, whooshes at the cuts, zooms at the cuts, captions on the video with the spoken word lit up, cards and music, vertical 9:16 (TikTok, Shorts, Reels).
   - YouTube commentary: snappy balanced cuts, a few whooshes, punch-ins, sound effects at jokes, cards and quiet music.
   - Vlog: minimal clean-up, words left alone, quick cuts on breaths and throat clearing.
   - Gameplay: only coughs and throat clearing cut, pauses kept, game sound untouched (no noise remover).
   - Music recording: no cuts at all, just trimmed ends, fades and loudness.
   - Voiceover: you talk over footage (sports, jiu-jitsu, vlogs, tutorials). The footage is never cut; your voice goes on its own track and the footage gets quieter while you talk. Use the `voiceover` skill.
   - Story: calm natural cuts, warm theater voice, slow push-in on the picture, soft music.
   Then run `python formats.py <format>`: it sets the clean-up mode and prints the steps for that format. Follow those steps in the order below. The user can still change any single part ("no music", "snappier").

## The order (each step has its own skill)

1. **Clean up** (`start-cleanup`): fillers, repeats, pauses, breaths, stutters, hmms, then the fast-paced pass, then subtitles. Every cut moves later clips, so this comes first.
   Then, as the format says: **voice sound** (`voice-sound`: noise remover and studio, standard or theater voice) and **zooms** (`python zooms.py pop`, `punch` or `push`; after every later cut, run it again so the zooms follow the new cuts).
   **Slow motion, freeze frames, replays, cuts by what was said** (`video-extras`) also come here, before sounds, cards and music, because they change the length.
2. **Inserting a correction clip**, if any: split at true silence, shift every later item on every track by its length, clean it, then shift later sound effects left by what the clean-up removed. Run `check_tl.py` afterwards: the speech track must have no gaps or overlaps.
3. **Subtitles again** if the edit changed (`make_subtitles.py`), because cards and sounds use its word times.
4. **Sound effects** (`sound-effects`): quick whooshes at topic changes, fitting hits and jokes.
5. **Title cards** (`title-cards`): a colored card per topic, with a sound in and a sound out.
6. **Music** (`add-music`): background song under the whole video, silent slowed ending, fade to black. Music before cards is fine too, but always after the clean-up.
7. **Final check**: master loudness about -14 LUFS, true peak below -1 dB (`mcp__reaper__measure_loudness`). If the peak is too high, find the loud spot by measuring halves of the timeline; turn down a single sound or the master slightly rather than adding a limiter.
   Offer the **picture check** (`picture_check.py`, see `video-extras`): dark, blurry, blocked camera, face out of frame.
8. **Render** (`render-video`) only when asked. Afterwards offer: chapters and a description, a thumbnail, an MP3, Shorts from the best moments (`video-extras`).

After each step, say in one line what changed and what comes next, for example: "Cleaned: 2 minutes 10 seconds removed. Next: subtitles, then sound effects. Shall I go on?" The user can also ask for several steps at once ("clean it up and add music"); then run them in this order without stopping.

## Things that went wrong before (avoid them)

- Never move items while walking a track by index: REAPER re-sorts and items move twice. Collect them first, then move.
- `AddRemoveReaScript(..., commit=true)` rewrites reaper-kb.ini and drops hand-added keys; edit reaper-kb.ini only while REAPER is closed.
- **Captions on the video** (`captions.py VIDEO.words.json --style pop` or `--style subtitle`, `--position`, `--color`, `--size`): always after the last cut and a fresh `make_subtitles.py`, because they use its word times. Run it again after any later cut. `captions.py off` removes them. Still upload the .srt to YouTube too.
- A video that is already vertical (phone recordings) needs no crop: `vertical.py` says so and does nothing.
- **Vertical 9:16** (`vertical.py on --follow` follows the face by itself, `vertical.py on --focus 0.5`, `--at 1:30=0.8` to reframe, `vertical.py split --cam x,y,w,h` for gameplay with a facecam, `vertical.py off`): look at frames with `video_frame.py` first to find where the face or facecam is (parts of the width and height, 0 to 1), and check a frame afterwards. Render then makes 1080x1920 by itself.
- Track order from the top: Fade, Captions, Title cards, Zooms, Vertical, the video. The tools put each track in its place.
- Zooms are video processor items on a "Zooms" track just above the video, so cards and the fade are not zoomed. They zoom the whole frame: a tall picture with black bars at the sides grows into the bars as it zooms, which is correct.
- Item fades fade only the sound. Picture fades and cards are video processor items (`video_fx.py`).
- A modal dialog blocks the MCP bridge; `save_project` may report a timeout while the save works (check the .rpp time).
- In Bash heredocs on Windows, backslashes inside Python strings can be mangled: write scripts with the file Write tool instead.
- Ctrl+= in some OSARA key maps stacks the play rate; fix with `set_play_rate 1.0`.
- Closing the only project tab with action 40860 does nothing; use 40023 (New project) when the project has no unsaved changes.
- `Main_SaveProjectEx` saves a copy but leaves the tab unsaved, so closing it asks "Save unsaved project?" and blocks everything. To close a test tab silently: save a copy, `Main_openProject("noprompt:" .. copy)` in that tab, then 40860.
