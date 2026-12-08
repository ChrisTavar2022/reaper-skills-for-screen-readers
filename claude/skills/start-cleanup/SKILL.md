---
name: start-cleanup
description: Clean up the video project open in REAPER in one of five modes - tight (aggressive, super tight cuts), balanced (a nice easy cut of silences, ums, hmms and throat clearing), natural (few cuts), light (vlogs: words left alone, quick cuts on breaths and throat clearing) or gameplay (only coughs and throat clearing, pauses kept) - with a snappiness from 1 to 5 and optional automatic whooshes at jump cuts. Removes fillers, repeated words, pauses, breaths, coughs and throat clearing as the mode says, sets the voice chain and loudness, then makes YouTube subtitles (SRT). Use when the user says "start cleanup", "clean up the video", "clean up this clip", asks for tight, balanced, natural, light or gameplay cuts, snappier or calmer cuts, or sounds at the cuts.
---

# Start cleanup

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

The user is blind and uses a screen reader (NVDA or JAWS) with OSARA in REAPER. Reply in short plain sentences and lists; never use tables in chat. Do not save or render the project unless the user asks in this conversation.

Tools live in `%LOCALAPPDATA%\clip-cleanup` (call it TOOLS). Run Python there with `.venv\Scripts\python.exe`. REAPER is controlled through the `reaper` MCP server and by running Lua in the open REAPER with `reaper.exe -nonewinst script.lua`.

## Clean-up modes

The mode is saved in TOOLS\cleanup_mode.json and used by every step until changed. `python modes.py` says the current one.
- **Tight**: aggressive, super tight cuts. Every um, uh, hmm, stutter, repeated word, breath, cough and throat clear goes; pauses cut to 0.08 s. TikTok and Shorts style.
- **Balanced**: a nice easy cut. Ums, uhs, hmms, stutters, coughs, throat clearing and long silences go; breaths and short natural pauses stay (0.25 s). Most YouTube videos.
- **Natural**: few cuts. Only long silences (over 1.2 s, cut to 0.6 s), coughs, throat clearing and obvious ums and uhs. Hmms, repeats and breaths stay. Stories, tutorials, calm videos.
- **Light**: minimal clean-up for vlogs. The words are left alone (no ums, hmms or repeats cut), but breaths, coughs and throat clearing are cut quickly, and only pauses over 1.5 s are shortened.
- **Gameplay**: only coughs and throat clearing are cut. Pauses are never shortened, because the game keeps going while the player is quiet. Remember every cut also cuts the game picture, so this mode cuts as little as possible.
- A music recording is never cleaned up: the `music` format skips this skill.
- Never run this in a voiceover project (a track named Voiceover, talking over footage): it cuts time on every track, so it would cut the footage. Use `voiceover.py clean` from the `voiceover` skill instead.
- **Snappiness 1 to 5** sets the pause left at every cut (1 = 0.6 s, 2 = 0.4 s, 3 = 0.25 s, 4 = 0.15 s, 5 = 0.08 s) and how short the fade at each join is. Each mode brings its usual snappiness; the user can change it ("make it snappier" = one step up).
- **Sounds at cuts**: off, few (a quick whoosh at the biggest jump cuts, at most one every 20 s) or many (most jump cuts, one every 8 s at most). Never on top of another sound effect; one undo step; tagged so they can be removed together.
- Set them with `python modes.py balanced --snap 4 --sounds few` (choosing a mode resets snappiness and sounds to that mode's usual ones unless given).
- If no mode was ever chosen (no cleanup_mode.json) and memory has no preference, ask once before cleaning, as a short list of the modes with one line each (or ask for the video format instead, see `edit-video`), plus "and do you want a whoosh at the big jump cuts?" Save the answer to memory as their default. Otherwise just say the mode in one line before starting ("Cleaning in tight mode, snappiness 4, no sounds").

## Steps

1. **Check REAPER.** Call `mcp__reaper__get_undo_state`. If it times out, a dialog is probably open in REAPER (message box, script error, or the evaluation reminder): ask the user to close it, then retry. If REAPER is not running, ask them to open their project.

2. **Find clips to clean.** Run `python find_uncleaned.py` in TOOLS. Each line is `TRACK ITEM at m:ss length Ns file`. `none` means everything is already cleaned: say so and skip to step 4 (the fast-paced pass still runs).
   - If the user named a specific clip, clean only that one.
   - Otherwise tell the user which clips you are about to clean (position and file name), then go ahead.

3. **Clean each clip.** Run `python run_cleanup.py TRACK ITEM` for one clip at a time (timeout 15 minutes, it prints the summary when done). Item numbers shift after each clean-up, so run `find_uncleaned.py` again before every next clip and use the fresh numbers.
   - Each run is one undo step in REAPER. It removes fillers, repeated words, long pauses and breaths, closes the gaps, moves later clips on that track left, adjusts volume and adds the voice chain if the track has no effects.
   - If it prints FAILED, report the reason plainly and stop.

4. **Whole-video pass (always; what it cuts follows the mode).** After step 3 (and also when step 2 found nothing), run `python fast_pass.py` in TOOLS (timeout 20 minutes). It rebuilds the whole edited timeline and, in rounds until nothing is left, cuts leftover breaths, ums, uhs and hmms (only ones heard as fillers twice, also searched for with a hmm-listening pass that never touches sound effects), throat clearing and coughs, stutters (repeated words such as "I I" or "not not", and cut-off starts; the first copy goes only if the words around it stay the same apart from the repeat), hidden hmms (low hums between words that the transcript leaves out), and shortens every pause to the mode's pause length (0.15 s at snappiness 4). In balanced mode breaths stay; in natural mode only coughs, throat clearing and pauses are touched. When sounds are on, it then adds whooshes at the biggest jump cuts and says how many. Every noise, breath or um cut is only made if the words heard around it stay the same without it, and every cut must leave word endings intact (it starts only after the previous word has died away and ends before the next begins). Many creators dislike hmms and stutters: always run this, and mention any stutters it had to keep. Timeout 40 minutes for long videos; `--hums-only` re-runs just the hmm and stutter step.
   - Afterwards compare the original and edited transcripts word by word (difflib on non-filler words) and listen to every dropped word in both versions; restore anything real that was lost before reporting. Each round is one undo step; it prints a summary (also in `jobs\fast_pass\summary.txt`).
   - A calmer or snappier pace is a snappiness change (`python modes.py --snap 2`), not a new number by hand. `--plan-only` reports without cutting.
   - Cuts ripple every track, so run it before sound effects or music are placed. If the project already has items on other tracks, warn the user and ask before running.
   - Hissy, sharp breaths are left alone on purpose (they are hard to tell from an "s"); mention that the user can point out any by timestamp.

5. **Make subtitles.** Run `python make_subtitles.py "<MEDIA>\Subtitles\<name>.srt"`, where MEDIA is `paths.DOCS` (normally `Documents\REAPER`; print it with `python -c "import paths; print(paths.DOCS)"` in TOOLS) and name is the project name (from `mcp__reaper__get_project_name`) or else the main clip's file name. It rebuilds the edited speech track's audio, transcribes it and writes captions timed to the edit (timeout 15 minutes). It also writes `<name>.words.json` next to the SRT: word times that the title-cards and sound-effects skills use. Skip this if the user said no subtitles. Make subtitles again whenever the edit changes afterwards.

6. **Check loudness.** Call `mcp__reaper__measure_loudness` on the speech track (stop playback first if it asks). The target is about -14 LUFS with true peak below -1 dBTP. If it is more than 1 LU away, say so and offer to adjust the ReaLimit threshold.

7. **Report.** In a short list: what was removed per clip and by the fast-paced pass (from the summaries), new length, loudness, where the SRT is, and that each clean-up is one Ctrl+Z. Remind them the SRT is uploaded to YouTube with the video (YouTube Studio, Subtitles, Upload file, With timing). Offer to render when they are ready; do not render unprompted.

## Notes

- Breaths are cut, not turned down, in tight mode; balanced and natural keep them.
- Never clean sound effects or music (files under `<MEDIA>\Sound Effects` and `<MEDIA>\Music`, or tracks named Sound effects / Music); `find_uncleaned.py` already skips them.
- Sound effects, music, title cards and rendering have their own skills (sound-effects, add-music, title-cards, render-video).
- If a script reports "REAPER did not answer", a dialog is open in REAPER: ask the user to close it.
