-- Step cursor back: moves the cursor 0.05 seconds earlier and plays a short preview.
-- Pressing the key again while this is still running replaces the old run without asking.
if reaper.set_action_options then reaper.set_action_options(1) end
local dir = reaper.GetResourcePath() .. "/Scripts/iMovie style/"
local M = dofile(dir .. "common.lua")
M.step(-0.05, 0.3)
