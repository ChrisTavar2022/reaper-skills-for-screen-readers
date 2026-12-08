"""Check the picture of the whole edited video and say where something looks wrong.

Usage:
    python picture_check.py            look at one picture every second (a 10-minute video takes about a minute)
    python picture_check.py --step 0.5 look more often

It reports, with times:
  - too dark, or washed out (very bright)
  - the camera blocked or covered (the whole picture one flat colour)
  - blurry (out of focus or moving fast)
  - no face visible, when the video otherwise shows a face most of the time (left the frame?)
Only problems lasting 2 seconds or more are reported. It reads the video files themselves, following
the cuts, so cards and captions are not part of it. To see one moment exactly, use video_frame.py.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import frames  # noqa: E402
import paths  # noqa: E402


def ranges(flags, times, step, shortest=2.0):
    out, start = [], None
    for f, t in zip(flags + [False], times + [times[-1] + step if times else 0]):
        if f and start is None:
            start = t
        if not f and start is not None:
            if t - start >= shortest:
                out.append((start, t))
            start = None
    return out


def main():
    args = sys.argv[1:]
    step = float(args[args.index("--step") + 1]) if "--step" in args else 1.0
    import cv2
    pics = frames.sample(step=step, width=640)
    if not pics:
        sys.exit("No video clips in the project.")
    times = [t for t, _ in pics]
    dark, bright, blocked, blurry, face = [], [], [], [], []
    for _, fr in pics:
        grey = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)
        mean, std = float(grey.mean()), float(grey.std())
        dark.append(mean < 40)
        bright.append(mean > 225)
        blocked.append(std < 7)
        blurry.append(std >= 7 and float(cv2.Laplacian(grey, cv2.CV_64F).var()) < 12)
        face.append(bool(frames.faces(fr)))
    share = sum(face) / len(face)
    problems = []
    for label, flags in (("too dark", dark), ("washed out, very bright", bright),
                         ("the camera looks blocked or covered (one flat colour)", blocked), ("blurry", blurry)):
        for a, b in ranges(flags, times, step):
            problems.append((a, b, label))
    if share >= 0.5:
        for a, b in ranges([not f for f in face], times, step, shortest=3.0):
            problems.append((a, b, "no face visible (out of the frame, turned away or covered?)"))
    problems.sort()
    length = times[-1] + step - times[0]
    print(f"Checked {len(pics)} pictures over {paths.fmt_time(length)}. A face is visible {share:.0%} of the time.")
    if not problems:
        print("Nothing looks wrong: no dark, washed out, blocked or blurry stretches"
              + (", and your face stays in the picture." if share >= 0.5 else "."))
        return
    print(f"{len(problems)} thing{'s' if len(problems) != 1 else ''} to check:")
    for a, b, label in problems:
        print(f"- {paths.fmt_time(a)} to {paths.fmt_time(b)}: {label}")


if __name__ == "__main__":
    main()
