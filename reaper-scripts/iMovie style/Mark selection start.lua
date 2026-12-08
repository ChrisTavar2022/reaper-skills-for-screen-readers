-- Mark the start of a section at the cursor (or where playback is) and speak it.
-- Marks can be set in either order. A start placed after the current end begins a new
-- section (the old end is cleared), so leftover marks never stretch a cut by accident.
if reaper.set_action_options then reaper.set_action_options(1) end
local dir = reaper.GetResourcePath() .. "/Scripts/iMovie style/"
local M = dofile(dir .. "common.lua")
local pos = M.here()
local _, e = M.get_marks()
if e and e <= pos + 0.001 then
  M.set_marks(pos, nil)
  M.say("Start " .. M.fmt(pos) .. ". Old end cleared, mark the end with Right Bracket")
elseif e then
  M.set_marks(pos, e)
  M.say(string.format("Start %s, selection %.2f seconds", M.fmt(pos), e - pos))
else
  M.set_marks(pos, nil)
  M.say("Start " .. M.fmt(pos))
end
