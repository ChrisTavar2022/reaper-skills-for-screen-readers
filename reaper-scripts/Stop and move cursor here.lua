-- Stop and move cursor here
if reaper.set_action_options then reaper.set_action_options(1) end
-- While playing: stops playback and leaves the edit cursor (and the scrub loop) exactly
-- where playback was, then speaks the position. While stopped: starts playback.

local function fmt(pos)
  local m = math.floor(pos / 60)
  return string.format("%d:%06.3f", m, pos - m * 60)
end

if (reaper.GetPlayState() & 1) == 1 then
  local pos = reaper.GetPlayPosition()
  reaper.OnStopButton()
  reaper.SetEditCurPos(pos, false, false)
  if reaper.osara_outputMessage then reaper.osara_outputMessage("Stopped at " .. fmt(pos)) end
else
  reaper.OnPlayButton()
end
reaper.defer(function() end) -- no undo point
