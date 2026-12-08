"""Pictures from the edited video, for the tools that look at it (face finding, picture check, thumbnails).

Times are project times: each one is mapped through the clips on the timeline to the right moment of the
right video file, so cuts are followed. Effects drawn by REAPER (cards, captions, zooms) are not included;
use video_frame.py for a picture exactly as REAPER shows it.

    python frames.py TIME OUT.png      save one full-size picture at that project time
"""
import os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import paths  # noqa: E402

VIDEO_EXT = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".mts", ".ts")
SKIP_TRACKS = ("music", "sound effects", "title card sounds", "voiceover", "voice over", "narration")


def video_items(data=None):
    import make_subtitles as ms
    data = data or ms.dump_items()
    its = [i for i in data["items"] if not i["mute"] and not i["track_mute"] and os.path.exists(i["file"])
           and i["file"].lower().endswith(VIDEO_EXT) and i["track_name"].strip().lower() not in SKIP_TRACKS]
    return sorted(its, key=lambda i: (i["track"], i["position"]))


def source_at(t, items):
    """(file, seconds into the file) shown at project time t: the top track wins, as in REAPER."""
    for i in items:
        if i["position"] <= t < i["position"] + i["length"]:
            return i["file"], i["offset"] + (t - i["position"]) * (i["rate"] or 1.0)
    return None


def size_of(path):
    import re
    err = subprocess.run([paths.ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True,
                         errors="replace").stderr
    m = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", err)
    w, h = (int(m[1]), int(m[2])) if m else (1920, 1080)
    rot = re.search(r"rotation of (-?[\d.]+) degrees|rotate\s*:\s*(-?\d+)", err)
    if rot and abs(round(float(rot[1] or rot[2]))) % 180 == 90:
        w, h = h, w
    return w, h


def grab(path, sec, width=None):
    """One picture (height x width x 3, RGB, uint8). width=None keeps the full size."""
    w, h = size_of(path)
    if width:
        h = int(round(h * width / w / 2) * 2)
        w = width
    raw = subprocess.run([paths.ffmpeg(), "-v", "error", "-ss", f"{max(0, sec):.3f}", "-i", path, "-frames:v", "1",
                          "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    if len(raw) < w * h * 3:
        return None
    return np.frombuffer(raw[:w * h * 3], np.uint8).reshape(h, w, 3)


def sample(step=1.0, width=320, start=0.0, end=None):
    """(project time, picture) every `step` seconds of the edited video, one ffmpeg run per clip."""
    items = video_items()
    if not items:
        return []
    top = min(i["track"] for i in items)
    out = []
    for it in [i for i in items if i["track"] == top]:
        a = max(it["position"], start)
        b = it["position"] + it["length"] if end is None else min(it["position"] + it["length"], end)
        if b - a < step * 0.5:
            continue
        rate = it["rate"] or 1.0
        w, h = size_of(it["file"])
        h = int(round(h * width / w / 2) * 2)
        first = it["offset"] + (a - it["position"]) * rate
        raw = subprocess.run([paths.ffmpeg(), "-v", "error", "-ss", f"{first:.3f}", "-t", f"{(b - a) * rate:.3f}",
                              "-i", it["file"], "-vf", f"fps={1.0 / (step * rate):.6f},scale={width}:{h}",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        n = len(raw) // (width * h * 3)
        for k in range(n):
            frame = np.frombuffer(raw[k * width * h * 3:(k + 1) * width * h * 3], np.uint8).reshape(h, width, 3)
            out.append((a + k * step, frame))
    return out


def save_png(frame, path):
    from PIL import Image
    Image.fromarray(frame).save(path)


_FACE = None


def faces(frame):
    """Faces in a picture: list of (x, y, w, h) in pixels, biggest first."""
    global _FACE
    import cv2
    if _FACE is None:
        _FACE = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
    grey = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    found = _FACE.detectMultiScale(grey, scaleFactor=1.1, minNeighbors=6, minSize=(max(16, frame.shape[1] // 30),) * 2)
    return sorted([tuple(int(v) for v in f) for f in found], key=lambda f: -f[2] * f[3])


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    t = paths.parse_time(sys.argv[1])
    src = source_at(t, video_items())
    if not src:
        sys.exit("No video at that time.")
    frame = grab(*src)
    if frame is None:
        sys.exit("Could not read a picture there.")
    save_png(frame, sys.argv[2])
    print(f"saved {sys.argv[2]} ({frame.shape[1]}x{frame.shape[0]})")


if __name__ == "__main__":
    main()
