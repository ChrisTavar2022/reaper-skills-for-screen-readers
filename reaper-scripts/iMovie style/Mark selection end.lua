-- Mark the end of a section at the cursor (or where playback is) and speak it.
-- Marks can be set in either order. An end placed before the current start begins a new
-- section (the old start is cleared), so leftover marks never stretch a cut by accident.
if reaper.set_action_options then reaper.set_action_options(1) end
local dir = reaper.GetResourcePath() .. "/Scripts/iMovie style/"
local M = dofile(dir .. "common.lua")
local pos = M.here()
local s = M.get_marks()
if s and s >= pos - 0.001 then
  M.set_marks(nil, pos)
  M.say("End " .. M.fmt(pos) .. ". Old start cleared, mark the start with Left Bracket")
elseif s then
  M.set_marks(s, pos)
  M.say(string.format("End %s, selection %.2f seconds", M.fmt(pos), pos - s))
else
  M.set_marks(nil, pos)
  M.say("End " .. M.fmt(pos))
end
