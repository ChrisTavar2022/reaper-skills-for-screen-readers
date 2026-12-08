-- Play the marked section from its start to its end, then go back to its start, so you can
-- check it before deleting. Press again to replay; Space stops early, where you are.
-- With nothing marked it does what Shift+Space normally does in OSARA (toggle selection).
if reaper.set_action_options then reaper.set_action_options(1) end
local dir = reaper.GetResourcePath() .. "/Scripts/iMovie style/"
local M = dofile(dir .. "common.lua")

local s, e = M.get_marks()
if not (s and e) or e - s < 0.001 then
  if s or e then
    M.say((s and "Only the start is marked" or "Only the end is marked") .. ". Mark both ends with the brackets")
  else
    local osara = reaper.NamedCommandLookup("_OSARA_TOGGLESEL")
    if osara ~= 0 then reaper.Main_OnCommand(osara, 0) end
  end
  return
end

M.cancel_preview()
if M.playing() then reaper.OnStopButton() end
M.move(s, true)
M.say(string.format("Playing marked section, %.2f seconds", e - s))
reaper.OnPlayButton()

local t0 = reaper.time_precise()
local function wait()
  if not M.playing() then return end -- stopped by the user (Space): leave the cursor where they stopped
  local pos = reaper.GetPlayPosition()
  -- Stop at the end mark (the time check covers a stalled play position).
  if pos >= e or reaper.time_precise() - t0 > (e - s) + 1.5 then
    reaper.OnStopButton()
    M.move(s, true)
    return
  end
  reaper.defer(wait)
end
reaper.defer(wait)
