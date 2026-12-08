-- Delete selection: removes everything inside the time selection on all tracks and
-- Pressing the key again while this is still running replaces the old run without asking.
if reaper.set_action_options then reaper.set_action_options(1) end
-- closes the gap (later clips move left), like deleting a range in iMovie.
-- With no time selection it does what Delete normally does in OSARA.
local dir = reaper.GetResourcePath() .. "/Scripts/iMovie style/"
local M = dofile(dir .. "common.lua")
M.cancel_preview()
if M.playing() then reaper.OnStopButton() end
local s, e = M.get_marks()
if not (s and e) or e - s < 0.001 then
  if s or e then
    M.say((s and "Only the start is marked" or "Only the end is marked") .. ". Mark both ends with the brackets, then press Delete")
    return
  end
  reaper.Main_OnCommand(reaper.NamedCommandLookup("_OSARA_REMOVE"), 0)
  return
end
reaper.Undo_BeginBlock()
reaper.PreventUIRefresh(1)
reaper.GetSet_LoopTimeRange(true, false, s, e, false)
reaper.Main_OnCommand(40201, 0) -- Time selection: Remove contents of time selection (moving later items)
M.set_marks(nil, nil)
M.move(s, false)
-- Short fades where the pieces now meet, so the cut does not click.
for t = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, t)
  for i = 0, reaper.CountTrackMediaItems(tr) - 1 do
    local it = reaper.GetTrackMediaItem(tr, i)
    local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
    local l = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
    if math.abs(p - s) < 0.001 and reaper.GetMediaItemInfo_Value(it, "D_FADEINLEN") < 0.01 then
      reaper.SetMediaItemInfo_Value(it, "D_FADEINLEN", 0.012)
    end
    if math.abs(p + l - s) < 0.001 and reaper.GetMediaItemInfo_Value(it, "D_FADEOUTLEN") < 0.01 then
      reaper.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", 0.012)
    end
  end
end
reaper.PreventUIRefresh(-1)
reaper.UpdateArrange()
reaper.Undo_EndBlock(string.format("Delete selection (%.2f seconds)", e - s), -1)
M.say(string.format("Removed %.2f seconds", e - s))
