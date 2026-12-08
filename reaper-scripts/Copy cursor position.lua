-- Copy cursor position
if reaper.set_action_options then reaper.set_action_options(1) end
-- Copies the current position (the play position while playing, otherwise the edit
-- cursor) to the clipboard as minutes:seconds.milliseconds, for example 0:31.250,
-- and speaks it through OSARA.

local playing = (reaper.GetPlayState() & 1) == 1
local pos = playing and reaper.GetPlayPosition() or reaper.GetCursorPosition()
local h = math.floor(pos / 3600)
local m = math.floor((pos - h * 3600) / 60)
local s = pos - h * 3600 - m * 60
local text
if h > 0 then
  text = string.format("%d:%02d:%06.3f", h, m, s)
else
  text = string.format("%d:%06.3f", m, s)
end

if reaper.CF_SetClipboard then
  reaper.CF_SetClipboard(text)
  -- Speak a moment later: said straight away, NVDA's handling of the three modifier keys
  -- cuts the message off.
  if reaper.osara_outputMessage then
    local t0 = reaper.time_precise()
    local function speak()
      if reaper.time_precise() - t0 < 0.25 then return reaper.defer(speak) end
      reaper.osara_outputMessage("Copied " .. text)
    end
    reaper.defer(speak)
  end
else
  reaper.MB("Position " .. text .. "\n\nThe SWS extension is needed to copy to the clipboard.", "Copy cursor position", 0)
end
-- Note each use, to help track down key problems.
local log = io.open(reaper.GetResourcePath() .. "/Scripts/copy position log.txt", "a")
if log then log:write(os.date("%H:%M:%S") .. " copied " .. text .. (playing and " (playing)" or "") .. "\n") log:close() end
reaper.defer(function() end) -- no undo point (the speaking step above also runs deferred)
