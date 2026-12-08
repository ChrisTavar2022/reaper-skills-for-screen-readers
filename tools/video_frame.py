"""Save a picture of the video at a given time, as REAPER shows it (cards, fades and all).

Usage: python video_frame.py TIME OUT.png [--keep-open]
  TIME is m:ss.mmm or seconds. Opens REAPER's video window if needed, moves the edit cursor
  there, captures the window (works even if other windows cover it), then closes the video
  window again unless it was already open or --keep-open is given.

For checking visual work (title cards, fades) when the editor cannot see the screen:
Claude can look at the picture, or a sighted helper can. For a rendered file, use ffmpeg
instead: ffmpeg -ss TIME -i video.mp4 -frames:v 1 out.png
"""
import os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

VIDEO_WINDOW = 50125  # Video: Show/hide video window


def main():
    args = sys.argv[1:]
    keep = "--keep-open" in args
    args = [a for a in args if a != "--keep-open"]
    if len(args) != 2:
        sys.exit(__doc__)
    t, out = paths.parse_time(args[0]), os.path.abspath(args[1])
    was_open = paths.run_lua('''
local was = reaper.GetToggleCommandState(%d)
if was ~= 1 then reaper.Main_OnCommand(%d, 0) end
reaper.SetEditCurPos(%.4f, true, false)
write_result(tostring(was))
''' % (VIDEO_WINDOW, VIDEO_WINDOW, t), name="frame") == "1"
    time.sleep(1.2)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        os.path.join(paths.TOOLS, "capture_window.ps1"), out], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    if not was_open and not keep:
        paths.run_lua('if reaper.GetToggleCommandState(%d) == 1 then reaper.Main_OnCommand(%d, 0) end\nwrite_result("ok")'
                      % (VIDEO_WINDOW, VIDEO_WINDOW), name="frame_close")


if __name__ == "__main__":
    main()
