# REAPER skills for screen readers

Tools, REAPER scripts, Claude Code skills and Claude memory files that let a blind creator edit YouTube videos in REAPER by talking to Claude, with a screen reader (NVDA or JAWS) and OSARA.

Everything here was built and tested while editing a real 8-minute video, from the raw recording to the finished MP4.

## Quick start

1. Install REAPER, OSARA, SWS and Claude Code. If you are new to REAPER, the step by step guide is in the docs folder: "Setting up REAPER, OSARA and SWS".
2. Download this kit, then press Enter on install.cmd. It finds your REAPER, including a portable copy, and sets up everything else, including the keys.
3. Open REAPER, start Claude Code and say "let's edit a new video".

The full steps are in INSTALL.md. Every command, key and mode is in docs\Command reference.html, a page that opens in any browser. It starts with a quick "I want to..." guide that gives the phrase to say to Claude for each job, then has a table of contents and a captioned table for every topic.

The kit keeps itself up to date: before video work, Claude checks GitHub for a new version (at most every 6 hours) and installs it, without closing REAPER.

## What you can ask Claude to do

- "Start cleanup": removes um, uh, hmm, ah, repeated words, stutters, long pauses, breaths, coughs and throat clearing. It closes the gaps, sets the voice volume to YouTube's level and makes subtitles (SRT). There are five modes:
  - Tight: aggressive, super tight cuts, for TikTok and Shorts.
  - Balanced: a nice easy cut of silences, ums, hmms and throat clearing. Breaths stay.
  - Natural: few cuts, only long silences, coughs, throat clearing and obvious ums.
  - Light: for vlogs. Your words are left alone, but breaths, coughs and throat clearing are cut quickly.
  - Gameplay: only coughs and throat clearing. Pauses stay, because the game keeps going.
  - Say how snappy you want the cuts, from 1 (relaxed) to 5 (super snappy), and whether you want a whoosh added at the big jump cuts automatically. For example: "clean it up balanced, snappiness 4, with a few whooshes".
- "This one's a podcast" or "social media style": the video format sets everything at once. Podcast is natural minimal cuts with no sounds. YouTube is balanced cuts with cards and music. Social media is quick cuts with whooshes and zooms at the cuts. Commentary is snappy with sound effects at the jokes. Vlog is a minimal clean-up with quick cuts on breaths and throat clearing. Gameplay only cuts coughs and keeps the game going. A music recording is never cut. Story is calm with a warm voice and a slow push-in.
- "I want to do a voiceover on this footage": for sports or jiu-jitsu breakdowns, or talking over a vlog. Your voice goes on its own track, it's cleaned without ever cutting the footage, and the footage gets quieter while you talk.
- "Put captions on the video": big captions with each word lighting up as you say it, TikTok style, or subtitle style on a dark box.
- "Make it vertical for Shorts": crops a widescreen video to 9:16 around your face, or puts your gameplay facecam on top and the game below.
- "Add punch-ins at the cuts": zooms that change the framing at each jump cut, or a slow push-in.
- "Remove the background noise": a noise remover that learns the noise by itself, with five sounds: natural, standard, studio (podcast), open theater (stage reverb) and outdoor (wind and traffic). It runs live in REAPER, so nothing is rendered and Ctrl+Z undoes it.
- "Add a whoosh at every topic change" or "at 0:31.250 insert number 12": sound effects from a numbered library that you can browse on an accessible web page.
- "Add title cards for each topic": colored cards that slide in at the bottom left with a whoosh in and out. The text has very high contrast for low-vision viewers, and the cards stay clear of your face.
- "Add this song as background music": the song is timed to the video, sits quietly under your voice, stops when the video ends, and fades out as the picture fades to black.
- "Get more sound effects" or "download more music for future videos": free, legal sources only, with credit lines ready to paste into the description.
- iPhone videos: they play black in REAPER, so Claude makes a standard copy and uses it, keeping your cuts. The original is not changed.
- "Slow that down" or "freeze on that moment": slow motion, freeze frames and slow-motion replays.
- "Cut the part where I talk about the weather": edit by what you said. Claude reads the transcript with times, finds the words, tells you exactly what would go, and cuts cleanly between words.
- "Check the picture": looks through the whole video for dark, washed-out or blurry stretches, a covered camera, or your face leaving the frame.
- "Make a Short from this": finds the best 30 to 60 seconds, opens it in a new tab, and makes it vertical with captions, the crop following your face.
- "Make chapters and a description": YouTube chapters from your title cards, plus music credits, ready to paste.
- "Export the audio as an MP3": the sound of the whole project, for a podcast feed.
- "Make a thumbnail": finds frames where your face is clear and sharp, and puts big, high-contrast text on one.
- "Save and render": an MP4 ready for YouTube, checked, put in your finished-videos folder with its subtitles.
- "Check my setup" or "update the video tools": finds and fixes anything missing.

## Keys added to REAPER (iMovie style)

- Space: play from the cursor, or stop and leave the cursor where it stopped.
- Left and Right arrows: move the cursor 0.05 seconds and hear a short preview. Hold to scrub forward, or backward with real reverse sound (needs SWS; js_ReaScriptAPI makes holding smoother).
- Left bracket and right bracket: mark the start and the end of a section. Both are spoken.
- Shift+Space: play the marked section.
- Alt+Delete: hear what the cut would sound like, 1.5 seconds before and after, without the section.
- Delete: remove the marked section on all tracks and close the gap.
- Alt+Shift+Space: stop and move the cursor to where playback stopped.
- Ctrl+Alt+Shift+J: copy the cursor time (like 3:32.250) to the clipboard, to paste into a message to Claude.

To go back to REAPER's and OSARA's standard keys, press Enter on "Turn custom keys off.cmd" in the kit folder. "Turn custom keys on.cmd" brings the kit's keys back. Both ask you to close REAPER and then reopen it. You can also ask Claude: "turn my custom keys off". The shortcuts these keys replaced are restored exactly.

## What is in this folder

- README.md: this file.
- INSTALL.md: step by step setup.
- install.cmd: press Enter on it to install or update.
- Turn custom keys off.cmd and Turn custom keys on.cmd: switch between the kit's keys and REAPER's standard keys.
- docs: Command reference.html (everything in one page) and Setting up REAPER, OSARA and SWS (for anyone new to REAPER).
- effects: the Noise remover and Voice tone effects for REAPER.
- CLAUDE.md: tells Claude Code how to help when it's opened in this folder.
- setup: install.ps1 (the installer), register_scripts.lua and bind_keys.py (the keys), requirements.txt.
- tools: the Python and Lua tools Claude runs. Each one explains itself when run with no arguments. check_setup.py lists anything missing.
- reaper-scripts: the REAPER actions (Clean up selected clip, Copy cursor position, Stop and move cursor here, and the iMovie style folder).
- claude\skills: Claude Code skills:
  - edit-video: the workflow and rules.
  - start-cleanup, sound-effects, title-cards, add-music and render-video: one for each step.
  - voice-sound: the noise remover and voice sound modes.
  - voiceover: talking over footage.
  - video-extras: slow motion, edit by words, picture check, Shorts, chapters, MP3 and thumbnails.
  - setup-video-tools: install, update and repair.
- claude\memory: starter memory files, so Claude knows from the first conversation that you use a screen reader, where the tools are, and the default video style.

## How a video goes, start to finish

1. Record. Open REAPER and tell Claude "let's edit a new video". Claude opens the recording and cleans it up.
2. Listen with Space and the arrows. Tell Claude about anything to fix by time (Ctrl+Alt+Shift+J copies the time).
3. Ask for sound effects, title cards and music.
4. Ask Claude to check the loudness, then say "save and render".

## Good to know

- Claude never saves, renders or deletes unless you ask.
- Every change is one undo step, so Ctrl+Z works.
- Visual work (cards, fades) is checked by Claude looking at captured frames of the video. Claude tells you what it checked.
- Commercial songs (trending TikTok or Instagram hits) are not included. Giving credit does not make them legal to use, and YouTube's Content ID would claim or mute your video.

## Troubleshooting

- Not sure what's wrong: ask Claude to "check my setup". It lists anything missing and how to fix it.
- Claude says REAPER did not answer: a window is open in REAPER, such as a message, a script error, the evaluation reminder or the render window. Close it with Escape, then ask Claude to try again.
- The arrow keys or Space do the old thing: run install.cmd again. It only rebinds the keys that are missing.
- The clean-up is slow: without an NVIDIA graphics card, speech recognition runs on the processor and takes several times longer. It still works.
- Playback suddenly runs fast: some OSARA key maps use Ctrl+= for fast forward, which keeps stacking. Ask Claude to set the play rate back to 1.

## License

MIT, see LICENSE. The sound effects and music the tools download keep their own licenses, which are listed in each library's credits files.
