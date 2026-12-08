---
name: render-video
description: Save and render a finished REAPER video to an MP4 for YouTube (an MP3 of the sound only is in video-extras), check the file, put it with its subtitles in the user's finished-videos folder, and optionally close and delete the project. Use when the user says render, export, save and render, finish the video, make the MP4, or delete the project after rendering.
---

# Render and finish

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

Read the `edit-video` skill first. TOOLS = `%LOCALAPPDATA%\clip-cleanup`. Only do this when the user asks.

## Steps

1. **Final checks** (say them in one line each; offer `picture_check.py` too): master loudness about -14 LUFS with true peak below -1 dB; subtitles made after the last edit; the speech track has no gaps (`check_tl.py`).
2. **Save**: `mcp__reaper__save_project`. It may report a timeout while saving fine: check the .rpp file's time.
3. **Find the output folder**: the user's finished-videos folder (ask the first time and remember it, for example `<videos>\Complete`).
4. **Render**: `python render_video.py "<folder>" --srt "<MEDIA>\Subtitles\<name>.srt"` (timeout 1 hour). It renders the whole project with REAPER's built-in Windows Media Foundation encoder: H.264 + AAC MP4 at the source video's size and frame rate (8 Mbps at 720p), 48 kHz, then prints the length, format and loudness, and copies the SRT next to the video. It refuses to overwrite an existing file.
5. **Check the file**: pull 3 to 5 frames with ffmpeg (`paths.ffmpeg()`, `-ss TIME -i file -frames:v 1 out.png`), including one with a title card and the very end (should be black after a fade). Look at them if you can see images. Save the project again (render settings are stored in it).
6. **Offer the extras** (`video-extras`): chapters and a description (`chapters.py --out "<folder>"`), a thumbnail (`thumbnail.py`), an MP3 of the sound (`export_audio.py`), and Shorts from the best moments.
7. **Report**: the path, length, size, resolution, loudness, and that the SRT is beside it for YouTube Studio (Subtitles, Upload file, With timing).

## Size

The video comes out the same size and shape as the recording. A vertical phone video (including one stored sideways and shown upright) renders vertical, 1080x1920, ready for Shorts, TikTok and Reels. To force a size: `--width 1080 --height 1920`. A widescreen recording rendered vertical would get black bars above and below: say so and ask before doing it.

## Deleting the project afterwards

- "Delete the project from REAPER" can mean only closing it, or also deleting files. Ask with clear choices and list what each one deletes: the .rpp, its backups (`Backups\<name>-*.rpp-bak`), copies in the project's Media folder, and optionally the raw recordings. Deleted files cannot be recovered; the rendered video and SRT stay.
- Close first: if the project has no unsaved changes, run action 40023 (New project) in REAPER (40860 does nothing on the only tab). Confirm with `reaper.EnumProjects(-1)` that it is closed.
- Delete only the confirmed files, including their `.reapeaks` files in the `peaks` folders. Never touch the original music file outside the project.
