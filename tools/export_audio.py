"""Export the sound of the whole project as an MP3 (podcasts, voiceovers, songs) or a WAV.

Usage:
    python export_audio.py OUTPUT_FOLDER [--name NAME] [--wav] [--kbps 192]

The MP3 is 192 kbps stereo, 48 kHz (128 for speech-only podcasts is also fine: --kbps 128). --wav keeps a
lossless 24-bit WAV instead. Everything you hear in REAPER goes in, music and sound effects included.
It refuses to overwrite a file that is already there. Afterwards it prints the length and loudness
(podcasts aim for about -16 LUFS, YouTube about -14).
"""
import os, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import make_subtitles as ms  # noqa: E402

WAV24 = "ZXZhdxgAAQ=="  # REAPER's WAV render setting, 24-bit


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    out_dir = args[0]
    os.makedirs(out_dir, exist_ok=True)
    name = args[args.index("--name") + 1] if "--name" in args else None
    if not name:
        name = os.path.splitext(os.path.basename(ms.dump_items().get("project") or ""))[0] or "audio"
    wav_only = "--wav" in args
    kbps = int(args[args.index("--kbps") + 1]) if "--kbps" in args else 192
    target = os.path.join(out_dir, name + (".wav" if wav_only else ".mp3"))
    if os.path.exists(target):
        sys.exit(f"{target} already exists. Move or rename it first (nothing was exported).")
    tmp = out_dir if wav_only else tempfile.mkdtemp(prefix="export_audio_")
    code = '''
reaper.GetSetProjectInfo_String(0, "RENDER_FORMAT", %s, true)
reaper.GetSetProjectInfo_String(0, "RENDER_FILE", %s, true)
reaper.GetSetProjectInfo_String(0, "RENDER_PATTERN", %s, true)
reaper.GetSetProjectInfo(0, "RENDER_BOUNDSFLAG", 1, true)
reaper.GetSetProjectInfo(0, "RENDER_SETTINGS", 0, true)
reaper.GetSetProjectInfo(0, "RENDER_SRATE", 48000, true)
reaper.GetSetProjectInfo(0, "RENDER_CHANNELS", 2, true)
reaper.Main_OnCommand(42230, 0)
write_result("ok")''' % (paths.lua_str(WAV24), paths.lua_str(paths.fwd(tmp)), paths.lua_str(name))
    print("Exporting the sound ...", flush=True)
    paths.run_lua(code, timeout=3 * 3600, name="exportaudio")
    wav = os.path.join(tmp, name + ".wav")
    if not os.path.exists(wav):
        sys.exit("REAPER finished but no file came out. Check REAPER for a message.")
    if not wav_only:
        r = subprocess.run([paths.ffmpeg(), "-v", "error", "-i", wav, "-codec:a", "libmp3lame", "-b:a", f"{kbps}k",
                            target], capture_output=True, text=True)
        os.remove(wav)
        os.rmdir(tmp)
        if r.returncode != 0 or not os.path.exists(target):
            sys.exit("Making the MP3 failed: " + r.stderr[-300:])
    loud = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", target, "-af", "ebur128=peak=true", "-f", "null", "-"],
                          capture_output=True, text=True, errors="replace").stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)
    pk = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", loud)
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", loud)
    dur = int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else 0
    print(f"Saved {target}")
    print(f"Length {paths.fmt_time(dur)}, {os.path.getsize(target) / 1e6:.1f} MB"
          + (f", loudness {i[-1]} LUFS" if i else "") + (f", true peak {pk[-1]} dB" if pk else ""))


if __name__ == "__main__":
    main()
