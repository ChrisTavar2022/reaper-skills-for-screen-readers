# Setting up REAPER, OSARA and SWS with a screen reader

Skip any part you already have. These installers are ordinary Windows setup windows: Tab moves between buttons, Space or Enter presses them, and NVDA or JAWS reads each page.

Close REAPER before installing OSARA or SWS. They are added into REAPER's folders, and REAPER only loads them when it starts.

## 1. REAPER

1. Go to reaper.fm and open the Download page. Download the Windows 64-bit installer (the file name ends in _x64-install.exe).
2. Open the downloaded file. If Windows asks whether to allow changes, choose Yes.
3. Accept the license agreement.
4. Choose the type of install:
   - Standard install: the usual choice for your own computer.
   - Portable install: everything goes in one folder you choose, for example on a laptop or a USB drive. That folder also holds REAPER's settings and scripts. This kit works with both.
5. Choose Install, then Close. Leave "Run REAPER" unchecked for now, so you can add OSARA and SWS first.

About the license: REAPER is fully working during its evaluation. When it starts, it shows a "still evaluating" window with a short countdown, and you must close it before REAPER, or Claude, can do anything. Buying a license (a discounted license is available for personal use) removes that window.

## 2. OSARA (makes REAPER talk)

OSARA makes REAPER speak through NVDA, JAWS or Narrator, and gives you hundreds of accessible keyboard commands.

1. Go to osara.reaperaccessibility.com and open the latest snapshot for Windows. It's an .exe installer.
2. Open it. Choose your REAPER:
   - For a standard install, keep the suggested folder.
   - For a portable REAPER, choose that REAPER's folder.
3. The installer asks whether to replace your key map with the OSARA key map. Say yes if this is a new REAPER, because the key map gives you the accessible shortcuts. Your old key map is backed up.
4. Finish, then open REAPER. You should hear it speak, for example the track names as you move through tracks with the Up and Down arrows.
5. To learn the keys: in REAPER, OSARA's help is in the Extensions menu, and the key map is listed on the OSARA website.

## 3. SWS extension (extra actions)

SWS adds many actions that this kit and OSARA use, such as the reverse preview when you hold the Left arrow.

1. Go to sws-extension.org and download the Windows x64 installer.
2. Open it and accept the license.
3. Choose the 64-bit REAPER. For a portable REAPER, choose its folder.
4. Finish, then open REAPER. SWS adds an Extensions menu entry, and its actions appear in the action list (they start with "SWS").

## 4. Optional: ReaPack and js_ReaScriptAPI

This makes holding the arrow keys smoother. It's not needed.

1. Go to reapack.com and download the Windows x64 file (reaper_reapack-x64.dll).
2. In REAPER, open the Options menu, then "Show REAPER resource path in explorer/finder". Put the downloaded file in the UserPlugins folder there, then restart REAPER.
3. In REAPER's Extensions menu, choose ReaPack, then Browse packages. Search for js_ReaScriptAPI, install it, then restart REAPER.

## 5. Then install this kit

Open the kit folder and press Enter on install.cmd. See INSTALL.md.

## Going back to standard REAPER keys

This kit changes a few keys to work like iMovie: Space, the arrow keys, the brackets, Delete, Shift+Space, Alt+Delete, Alt+Shift+Space and Ctrl+Alt+Shift+J. To get REAPER's and OSARA's own keys back, press Enter on "Turn custom keys off.cmd" in the kit folder. To use the kit's keys again, press Enter on "Turn custom keys on.cmd". Both of them ask you to close REAPER, then reopen it for you. Everything else in the kit keeps working either way.
