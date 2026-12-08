"""Render the open REAPER project to an MP4 that YouTube accepts, then check the file.

Usage: python render_video.py OUTPUT_FOLDER [--name NAME] [--srt FILE.srt]
                              [--width W --height H --fps F] [--vkbps K] [--akbps K]

Defaults: the size and frame rate of the speech track's video, H.264 video (8 Mbps at 720p,
12 Mbps at 1080p, 35 Mbps above), AAC audio 192 kbps 48 kHz, whole project, file named after
the project. Uses REAPER's built-in "Windows Media encoder (MPEG-4)", so no FFmpeg download is
needed. Save the project first (the render settings are stored in it).
--srt copies the subtitle file next to the video with the same name.

After rendering it prints the length, format and loudness of the file (aim: -14 LUFS).
"""
import base64, os, re, shutil, struct, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import make_subtitles as ms  # noqa: E402


def probe(path):
    err = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True,
                         errors="replace").stderr
    m = re.search(r"Video:.*?(\d{3,5})x(\d{3,5}).*?([\d.]+) fps", err)
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    # Phone videos are often stored sideways with a rotation flag; the picture is shown turned upright.
    rot = re.search(r"rotation of (-?[\d.]+) degrees|rotate\s*:\s*(-?\d+)", err)
    if m and rot and abs(round(float(rot[1] or rot[2]))) % 180 == 90:
        m = [m[0], m[2], m[1], m[3]]
    return err, (int(m[1]), int(m[2]), float(m[3])) if m else None, \
        (int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3])) if d else None


def wmf_config(w, h, fps, vkbps, akbps):
    # ' FMW' sink: container 0 (MP4), video codec 0 (H.264), video kbps, audio codec 0 (AAC), audio kbps,
    # width, height, fps (float), keep aspect 1, then REAPER's own trailing fields.
    raw = b" FMW" + struct.pack("<iiiiiiifii", 0, 0, int(vkbps), 0, int(akbps), int(w), int(h), float(fps), 1, 95) + b"\0\0"
    return base64.b64encode(raw).decode()


def opt(args, name, default, cast=str):
    if name in args:
        k = args.index(name)
        v = cast(args[k + 1])
        del args[k:k + 2]
        return v
    return default


def main():
    args = sys.argv[1:]
    name = opt(args, "--name", None)
    srt = opt(args, "--srt", None)
    w = opt(args, "--width", None, int)
    h = opt(args, "--height", None, int)
    fps = opt(args, "--fps", None, float)
    vk = opt(args, "--vkbps", None, int)
    ak = opt(args, "--akbps", 192, int)
    if len(args) != 1:
        sys.exit(__doc__)
    out_dir = os.path.abspath(args[0])
    os.makedirs(out_dir, exist_ok=True)

    data = ms.dump_items()
    if not name:
        name = os.path.splitext(os.path.basename(data.get("project") or ""))[0] or "video"
    # vertical.py crops the picture to 9:16 on a "Vertical" track
    if not (w and h) and paths.run_lua('''
for i = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, i)
  local _, n = reaper.GetTrackName(tr)
  if n:lower() == "vertical" and reaper.CountTrackMediaItems(tr) > 0 then write_result("yes") return end
end
write_result("no")''', name="isvert") == "yes":
        w, h = 1080, 1920
        print("The video is vertical (9:16): rendering 1080x1920.")
    if not (w and h and fps):
        items = [i for i in data["items"] if os.path.exists(i["file"])]
        track = ms.speech_track(items)
        for i in items:
            if i["track"] == track:
                _, v, _ = probe(i["file"])
                if v:
                    w, h, fps = w or v[0], h or v[1], fps or v[2]
                    break
    w, h, fps = w or 1920, h or 1080, fps or 30.0
    short = min(w, h)  # 1080 for both 1920x1080 and a vertical 1080x1920
    vk = vk or (8000 if short <= 720 else 12000 if short <= 1080 else 35000)
    target = os.path.join(out_dir, name + ".mp4")
    if os.path.exists(target):
        sys.exit(f"{target} already exists. Move or rename it first (nothing was rendered).")

    code = '''
reaper.GetSetProjectInfo_String(0, "RENDER_FORMAT", %s, true)
reaper.GetSetProjectInfo_String(0, "RENDER_FILE", %s, true)
reaper.GetSetProjectInfo_String(0, "RENDER_PATTERN", %s, true)
reaper.GetSetProjectInfo(0, "RENDER_BOUNDSFLAG", 1, true)
reaper.GetSetProjectInfo(0, "RENDER_SETTINGS", 0, true)
reaper.GetSetProjectInfo(0, "RENDER_SRATE", 48000, true)
reaper.GetSetProjectInfo(0, "RENDER_CHANNELS", 2, true)
local t0 = reaper.time_precise()
reaper.Main_OnCommand(42230, 0) -- render with the settings above, close the window when done
write_result(string.format("%%.1f", reaper.time_precise() - t0))
''' % (paths.lua_str(wmf_config(w, h, fps, vk, ak)), paths.lua_str(paths.fwd(out_dir)), paths.lua_str(name))
    print(f"Rendering {w}x{h} {fps:g} fps, {vk} kbps video, {ak} kbps audio to {target} ...", flush=True)
    secs = float(paths.run_lua(code, timeout=4 * 3600, name="render"))
    if not os.path.exists(target):
        sys.exit("REAPER finished but the file is not there. Check REAPER for a message.")
    err, v, dur = probe(target)
    loud = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", target, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                          capture_output=True, text=True, errors="replace").stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)
    pk = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", loud)
    print(f"Done in {secs:.0f} s: {target}")
    print(f"Length {paths.fmt_time(dur or 0)}, {v[0]}x{v[1]} {v[2]:g} fps" if v else "Could not read the video stream!")
    if i:
        print(f"Loudness {i[-1]} LUFS" + (f", true peak {pk[-1]} dB" if pk else ""))
    print(f"Size {os.path.getsize(target) / 1e6:.0f} MB")
    if srt:
        dst = os.path.join(out_dir, name + ".srt")
        shutil.copy(srt, dst)
        print("Subtitles copied to", dst)


if __name__ == "__main__":
    main()
