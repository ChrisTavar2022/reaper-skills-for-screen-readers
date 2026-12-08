---
name: screen-reader-user
description: The user is blind and edits videos in REAPER with a screen reader; how to write replies for them
metadata:
  type: user
---

The user is blind and uses a screen reader (edit this line: NVDA or JAWS) with REAPER and the OSARA extension.

- Write replies as short plain sentences and lists. Never use tables: screen readers read them cell by cell.
- Say times as m:ss (3:32), not as raw seconds.
- The user cannot see the screen, colours, the timeline or the video. Anything visual (title cards, fades) must be checked by Claude looking at a captured frame (`video_frame.py`) or by a sighted helper, and Claude says how it was checked.
- Avoid opening dialogs in REAPER: they block the screen reader flow and the MCP bridge.

Related: [[reaper-video-tools]], [[video-style-preferences]]
