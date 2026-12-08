-- Play or stop here: while playing, stops and leaves the cursor exactly where you are.
-- Pressing the key again while this is still running replaces the old run without asking.
if reaper.set_action_options then reaper.set_action_options(1) end
-- While stopped (or during a short arrow-key preview), plays from the cursor.
local dir = reaper.GetResourcePath() .. "/Scripts/iMovie style/"
local M = dofile(dir .. "common.lua")
if M.playing() and not M.previewing() then
  local pos = M.here()
  M.say("Stopped at " .. M.fmt(pos))
else
  M.cancel_preview()
  reaper.OnPlayButton()
end
reaper.defer(function() end)
