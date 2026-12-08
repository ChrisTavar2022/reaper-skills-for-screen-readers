-- List every media item in the open project as JSON (used by the subtitle, clean-up and placement tools).
-- Run through paths.run_lua (returns the text), or on its own (writes items.json next to the tools).
local out = os.getenv("LOCALAPPDATA") .. "/clip-cleanup/items.json"
local function esc(s) return (s:gsub("\\", "\\\\"):gsub('"', '\\"')) end
local rows = {}
for t = 0, reaper.CountTracks(0) - 1 do
  local tr = reaper.GetTrack(0, t)
  local _, tname = reaper.GetTrackName(tr)
  local tmute = reaper.GetMediaTrackInfo_Value(tr, "B_MUTE")
  for i = 0, reaper.CountTrackMediaItems(tr) - 1 do
    local it = reaper.GetTrackMediaItem(tr, i)
    local tk = reaper.GetActiveTake(it)
    if tk and not reaper.TakeIsMIDI(tk) then
      local src = reaper.GetMediaItemTake_Source(tk)
      local parent = reaper.GetMediaSourceParent(src)
      if parent then src = parent end
      local _, cleaned = reaper.GetSetMediaItemInfo_String(it, "P_EXT:clipcleanup", "", false)
      rows[#rows + 1] = string.format(
        '{"track": %d, "item": %d, "cleaned": %s, "track_name": "%s", "track_mute": %d, "mute": %d, "position": %.6f, "length": %.6f, "offset": %.6f, "rate": %.6f, "file": "%s"}',
        t, i, cleaned == "cleaned" and "true" or "false", esc(tname), tmute, reaper.GetMediaItemInfo_Value(it, "B_MUTE"),
        reaper.GetMediaItemInfo_Value(it, "D_POSITION"), reaper.GetMediaItemInfo_Value(it, "D_LENGTH"),
        reaper.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS"), reaper.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE"),
        esc(reaper.GetMediaSourceFileName(src, "")))
    end
  end
end
local _, projfile = reaper.EnumProjects(-1, "")
local NL = string.char(10)
local text = '{"project": "' .. esc(projfile or "") .. '", "length": ' .. string.format("%.6f", reaper.GetProjectLength(0))
  .. ', "items": [' .. NL .. table.concat(rows, "," .. NL) .. NL .. "]}" .. NL
if write_result then -- run through paths.run_lua
  write_result(text)
else                 -- run on its own
  local f = io.open(out .. ".tmp", "w")
  f:write(text)
  f:close()
  os.remove(out)
  os.rename(out .. ".tmp", out)
end
