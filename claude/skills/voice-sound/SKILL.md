---
name: voice-sound
description: Remove background noise (hum, hiss, fans, traffic, wind, room tone) from the voice in a REAPER video and give the voice a sound - natural, standard, studio, open theater or outdoor - or take it off again. Use when the user asks for noise removal, a noise remover, denoise, cleaner or crisper audio, less hiss or hum, a studio or podcast sound, a theater or stage sound, outdoor or wind clean-up, or to compare sounds.
---

# Voice sound and noise remover

**First, check for updates:** run `%LOCALAPPDATA%\clip-cleanup\.venv\Scripts\python.exe %LOCALAPPDATA%\clip-cleanup\update_kit.py` (a few seconds; it asks GitHub at most every 6 hours). If it says the tools were updated, tell the user in one line what is new and read this skill file again from `%USERPROFILE%\.claude\skills` before going on. If it cannot reach GitHub, just carry on.

Read the `edit-video` skill first. TOOLS = `%LOCALAPPDATA%\clip-cleanup`.

## The modes

- **Natural**: light touch. A little background noise removed (up to 10 dB), the voice left as it is.
- **Standard**: everyday clean-up. Noise removed (up to 18 dB), slightly clearer and crisper.
- **Studio**: close-mic podcast sound. As much noise removed as possible (up to 30 dB), warm, crisp, dry.
- **Open theater**: big, cinematic stage sound. Noise removed, warm body and a light hall reverb.
- **Outdoor**: recorded outside. Wind rumble cut hard, traffic and hiss removed (up to 26 dB), clear speech.

On a real recording, measured: natural removed about 5 dB of background noise, standard 9, studio 10, outdoor 15; steady hiss drops about 15 dB at standard. The voice gets 1 to 5 dB quieter, which the voice chain after it makes up.

## Steps

1. `python voice_sound.py` says what the voice track has now.
2. If the user did not say which mode, ask with the five modes as a short list (one line each). Suggest standard for indoor talking, outdoor for anything recorded outside.
3. `python voice_sound.py standard` (or another mode; "theater", "podcast" also work). `--reduction 24` changes how much noise is removed (0 to 40 dB). It puts two effects first on the voice track, before the voice chain: "Noise remover" (learns the noise by itself) and "Voice tone" (low cut, warmth, less mud, presence, air, reverb). Live, nothing rendered, one undo step.
4. Ask the user to listen to a quiet part and a talking part (Space plays from the cursor). Offer: more or less noise removal (6 dB steps), or another mode. `python voice_sound.py off` takes both effects off.
5. Measure the master loudness afterwards (`mcp__reaper__measure_loudness`): about -14 LUFS, true peak below -1 dB.

## Good to know

- The noise remover needs a moment of pause to learn the noise (about a quarter of a second). It keeps what it learned between plays. It ignores digital silence.
- It runs on the voice track only, so music and sound effects are never touched.
- Too much removal makes the voice sound underwater or warbly: if the user says so, lower the reduction by 6 dB or use natural.
- It is a classic spectral noise remover, not an AI model: very good on steady noise (hiss, hum, fans, air conditioning, traffic), weaker on sudden noises (a dog bark, a door). Those can be cut out with the clean-up or by time.
- The effects live in REAPER's `Effects\Screen reader kit` folder (installed by install.cmd) and also work by hand from the FX browser.
