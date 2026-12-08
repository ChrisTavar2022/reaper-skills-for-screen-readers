-- Clean up selected clip
-- Removes filler words (um, uh, hmm, ah), repeated words, long pauses and breaths
-- from the selected media item, closes the gaps, sets the volume for the voice chain
-- and adds the voice chain (EQ, compressor, limiter) if the track has no effects yet.
-- The analysis runs in the background; you are told when it is finished.
-- Everything it changes is one undo step.

local BASE = os.getenv("LOCALAPPDATA") .. "\\clip-cleanup"
local PY = BASE .. "\\.venv\\Scripts\\python.exe"
local TOOL = BASE .. "\\clean_clip.py"
local CHAIN = BASE .. "\\voice_chain.lua"
local TITLE = "Clean up selected clip"

local function say(msg)
  if reaper.osara_outputMessage then reaper.osara_outputMessage(msg) end
end
local work -- job folder, set once the analysis starts
local function fail(msg)
  if work then
    local f = io.open(work .. "/error.txt", "w")
    if f then f:write(msg) f:close() end
  end
  reaper.MB(msg, TITLE, 0)
end
local function exists(p)
  local f = io.open(p, "r")
  if f then f:close() return true end
  return false
end

-- 1. Check the selection.
if reaper.CountSelectedMediaItems(0) ~= 1 then
  return fail("Select exactly one clip first, then run this again.")
end
local item = reaper.GetSelectedMediaItem(0, 0)
local take = reaper.GetActiveTake(item)
if not take or reaper.TakeIsMIDI(take) then
  return fail("The selected item has no audio or video.")
end
if math.abs(reaper.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE") - 1) > 0.0001 then
  return fail("This clip has its playback speed changed. Set it back to normal speed first.")
end
local src = reaper.GetMediaItemTake_Source(take)
local parent = reaper.GetMediaSourceParent(src)
if parent then src = parent end
local path = reaper.GetMediaSourceFileName(src, "")
if path == "" or not exists(path) then
  return fail("Could not find the clip's file on disk.")
end
if not exists(PY) or not exists(TOOL) then
  return fail("The clean-up tools are missing from " .. BASE)
end

local track = reaper.GetMediaItem_Track(item)
local P = reaper.GetMediaItemInfo_Value(item, "D_POSITION")
local L = reaper.GetMediaItemInfo_Value(item, "D_LENGTH")
local O = reaper.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")

-- 2. Start the analysis in the background.
work = BASE .. "\\jobs\\" .. os.date("%Y%m%d-%H%M%S")
reaper.RecursiveCreateDirectory(work, 0)
local cmd = string.format('"%s" "%s" "%s" %.6f %.6f "%s"', PY, TOOL, path, O, L, work)
reaper.ExecProcess(cmd, -2)
local minutes = math.max(1, math.floor(L / 300 + 0.5))
say(string.format("Cleaning up the clip. This takes about %d minute%s. Please don't edit this track until it's done.",
  minutes, minutes == 1 and "" or "s"))

-- 3. Apply the plan once it is ready.
local function apply(plan)
  if not reaper.ValidatePtr2(0, item, "MediaItem*")
    or math.abs(reaper.GetMediaItemInfo_Value(item, "D_POSITION") - P) > 0.0005
    or math.abs(reaper.GetMediaItemInfo_Value(item, "D_LENGTH") - L) > 0.0005 then
    return fail("The clip was moved or changed while it was being analysed, so nothing was changed. Run this again.")
  end

  reaper.Undo_BeginBlock()
  reaper.PreventUIRefresh(1)

  -- Later items on this track slide left by however much is removed.
  local later = {}
  for i = 0, reaper.CountTrackMediaItems(track) - 1 do
    local it = reaper.GetTrackMediaItem(track, i)
    if it ~= item and reaper.GetMediaItemInfo_Value(it, "D_POSITION") >= P + L - 0.0005 then
      later[#later + 1] = it
    end
  end

  -- Volume: set on the take before splitting so every piece keeps it.
  local tv = reaper.GetMediaItemTakeInfo_Value(take, "D_VOL")
  reaper.SetMediaItemTakeInfo_Value(take, "D_VOL", tv * 10 ^ (plan.gain_db / 20))

  local pieces = { item }
  local function split_at(t)
    for k, it in ipairs(pieces) do
      local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
      local l = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
      if t > p + 0.0005 and t < p + l - 0.0005 then
        local right = reaper.SplitMediaItem(it, t)
        if right then table.insert(pieces, k + 1, right) end
        return
      end
    end
  end
  local cuts = {}
  for _, c in ipairs(plan.cuts) do
    local s, e = P + (c[1] - O), P + (c[2] - O)
    s, e = math.max(s, P), math.min(e, P + L)
    if e - s > 0.01 then cuts[#cuts + 1] = { s, e } end
  end
  for _, c in ipairs(cuts) do split_at(c[1]); split_at(c[2]) end

  local keep = {}
  for _, it in ipairs(pieces) do
    local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
    local m = p + reaper.GetMediaItemInfo_Value(it, "D_LENGTH") / 2
    local cut = false
    for _, c in ipairs(cuts) do
      if m > c[1] and m < c[2] then cut = true break end
    end
    if cut then reaper.DeleteTrackMediaItem(track, it) else keep[#keep + 1] = it end
  end

  local pos = P
  for k, it in ipairs(keep) do
    local len = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
    reaper.SetMediaItemInfo_Value(it, "D_POSITION", pos)
    reaper.SetMediaItemInfo_Value(it, "D_FADEINLEN", k == 1 and 0 or 0.012)
    reaper.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", k == #keep and 0 or 0.012)
    reaper.GetSetMediaItemInfo_String(it, "P_EXT:clipcleanup", "cleaned", true)
    pos = pos + len
  end
  local removed = (P + L) - pos
  for _, it in ipairs(later) do
    reaper.SetMediaItemInfo_Value(it, "D_POSITION", reaper.GetMediaItemInfo_Value(it, "D_POSITION") - removed)
  end

  -- Voice chain, only when the track has no effects yet.
  local added = false
  if reaper.TrackFX_GetCount(track) == 0 and exists(CHAIN) then
    local chain = dofile(CHAIN)
    for _, fx in ipairs(chain) do
      local name = fx.name:gsub("^VST: ", ""):gsub(" %(Cockos%)$", "")
      local idx = reaper.TrackFX_AddByName(track, name, false, -1)
      if idx >= 0 then
        for p, v in ipairs(fx.params) do reaper.TrackFX_SetParamNormalized(track, idx, p - 1, v) end
        added = true
      end
    end
  end

  reaper.PreventUIRefresh(-1)
  reaper.UpdateArrange()
  reaper.Undo_EndBlock("Clean up selected clip", -1)
  local msg = plan.summary .. (added and " Voice chain added to the track." or "")
    .. " The clip is now " .. string.format("%.1f", pos - P) .. " seconds long. Ctrl+Z undoes all of it."
  local f = io.open(work .. "/summary.txt", "w")
  if f then f:write(msg) f:close() end
  if reaper.osara_outputMessage then
    reaper.osara_outputMessage("Clean-up finished. " .. msg)
  else
    reaper.MB(msg, TITLE, 0)
  end
end

local started = reaper.time_precise()
local function poll()
  if exists(work .. "\\plan.lua") then
    local ok, plan = pcall(dofile, work .. "\\plan.lua")
    if ok and plan then apply(plan) else fail("The clean-up plan could not be read.") end
    return
  end
  if exists(work .. "\\error.txt") then
    local f = io.open(work .. "\\error.txt", "r")
    local err = f:read("a")
    f:close()
    return fail("The clean-up failed. Details:\n\n" .. err:sub(-1500))
  end
  if reaper.time_precise() - started > 3600 then
    return fail("The clean-up took over an hour and was stopped.")
  end
  reaper.defer(poll)
end
reaper.defer(poll)
