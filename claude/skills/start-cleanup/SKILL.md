---
name: start-cleanup
description: Clean up the video project open in REAPER. Removes filler words (um, uh, hmm, ah), repeated words, long pauses and breaths from every clip not yet cleaned, sets the voice chain and loudness, runs a fast-paced pass over the whole timeline (leftover breaths, ums, throat clearing and coughs, pauses tightened to 0.15 s), then makes YouTube subtitles (SRT). Use when the user says "start cleanup", "start clean up", "start cleaning", "clean up the video", "clean up this clip" or similar while working on a video in REAPER.
---

# Start cleanup

The user is blind and uses a screen reader (NVDA or JAWS) with OSARA in REAPER. Reply in short plain sentences and lists; never use tables in chat. Do not save or render the project unless the user asks in this conversation.

Tools live in `%LOCALAPPDATA%\clip-cleanup` (call it TOOLS). Run Python there with `.venv\Scripts\python.exe`. REAPER is controlled through the `reaper` MCP server and by running Lua in the open REAPER with `reaper.exe -nonewinst script.lua`.

## Steps

1. **Check REAPER.** Call `mcp__reaper__get_undo_state`. If it times out, a dialog is probably open in REAPER (message box, script error, or the evaluation reminder): ask the user to close it, then retry. If REAPER is not running, ask them to open their project.

2. **Find clips to clean.** Run `python find_uncleaned.py` in TOOLS. Each line is `TRACK ITEM at m:ss length Ns file`. `none` means everything is already cleaned: say so and skip to step 4 (the fast-paced pass still runs).
   - If the user named a specific clip, clean only that one.
   - Otherwise tell the user which clips you are about to clean (position and file name), then go ahead.

3. **Clean each clip.** Run `python run_cleanup.py TRACK ITEM` for one clip at a time (timeout 15 minutes, it prints the summary when done). Item numbers shift after each clean-up, so run `find_uncleaned.py` again before every next clip and use the fresh numbers.
   - Each run is one undo step in REAPER. It removes fillers, repeated words, long pauses and breaths, closes the gaps, moves later clips on that track left, adjusts volume and adds the voice chain if the track has no effects.
   - If it prints FAILED, report the reason plainly and stop.

4. **Fast-paced pass (always).** The user makes fast, TikTok-style videos. After step 3 (and also when step 2 found nothing), run `python fast_pass.py` in TOOLS (timeout 20 minutes). It rebuilds the whole edited timeline and, in rounds until nothing is left, cuts leftover breaths, ums, uhs and hmms (only ones heard as fillers twice, also searched for with a hmm-listening pass that never touches sound effects), throat clearing and coughs, stutters (repeated words such as "I I" or "not not", and cut-off starts; the first copy goes only if the words around it stay the same apart from the repeat), hidden hmms (low hums between words that the transcript leaves out), and shortens every pause to 0.15 s. Every noise, breath or um cut is only made if the words heard around it stay the same without it, and every cut must leave word endings intact (it starts only after the previous word has died away and ends before the next begins). The user strongly dislikes hmms and stutters: always run this, and mention any stutters it had to keep. Timeout 40 minutes for long videos; `--hums-only` re-runs just the hmm and stutter step.
   - Afterwards compare the original and edited transcripts word by word (difflib on non-filler words) and listen to every dropped word in both versions; restore anything real that was lost before reporting. Each round is one undo step; it prints a summary (also in `jobs\fast_pass\summary.txt`).
   - `python fast_pass.py 0.25` keeps longer pauses if the user wants a calmer pace; `--plan-only` reports without cutting.
   - Cuts ripple every track, so run it before sound effects or music are placed. If the project already has items on other tracks, warn the user and ask before running.
   - Hissy, sharp breaths are left alone on purpose (they are hard to tell from an "s"); mention that the user can point out any by timestamp.

5. **Make subtitles.** Run `python make_subtitles.py "<MEDIA>\Subtitles\<name>.srt"`, where MEDIA is `paths.DOCS` (normally `Documents\REAPER`; print it with `python -c "import paths; print(paths.DOCS)"` in TOOLS) and name is the project name (from `mcp__reaper__get_project_name`) or else the main clip's file name. It rebuilds the edited speech track's audio, transcribes it and writes captions timed to the edit (timeout 15 minutes). It also writes `<name>.words.json` next to the SRT: word times that the title-cards and sound-effects skills use. Skip this if the user said no subtitles. Make subtitles again whenever the edit changes afterwards.

6. **Check loudness.** Call `mcp__reaper__measure_loudness` on the speech track (stop playback first if it asks). The target is about -14 LUFS with true peak below -1 dBTP. If it is more than 1 LU away, say so and offer to adjust the ReaLimit threshold.

7. **Report.** In a short list: what was removed per clip and by the fast-paced pass (from the summaries), new length, loudness, where the SRT is, and that each clean-up is one Ctrl+Z. Remind them the SRT is uploaded to YouTube with the video (YouTube Studio, Subtitles, Upload file, With timing). Offer to render when they are ready; do not render unprompted.

## Notes

- Breaths are cut, not turned down: that is the user's preference.
- Never clean sound effects or music (files under `<MEDIA>\Sound Effects` and `<MEDIA>\Music`, or tracks named Sound effects / Music); `find_uncleaned.py` already skips them.
- Sound effects, music, title cards and rendering have their own skills (sound-effects, add-music, title-cards, render-video).
- If a script reports "REAPER did not answer", a dialog is open in REAPER: ask the user to close it.
