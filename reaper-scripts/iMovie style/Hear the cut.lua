-- Hear the cut: plays the 1.5 seconds before the marked section and then, with no gap, the
-- 1.5 seconds after it, so you hear how the video will sound once the section is deleted.
-- Nothing in the project changes. Press again to replay; Space or an arrow stops it.
if reaper.set_action_options then reaper.set_action_options(1) end
local dir = reaper.GetResourcePath() .. "/Scripts/iMovie style/"
local M = dofile(dir .. "common.lua")
local AROUND, SR, GAIN, XF = 1.5, 32000, 3.0, 0.012

local s, e = M.get_marks()
if not (s and e) or e - s < 0.001 then
  M.say("Mark both ends with the brackets first")
  return
end
if not (reaper.CF_CreatePreview and reaper.CreateTrackAudioAccessor) then
  M.say("Hear the cut needs the SWS extension")
  return
end
M.cancel_preview()
if M.playing() then reaper.OnStopButton() end

-- The track with the most clip time is the speech track.
local best, tr = -1, nil
for t = 0, reaper.CountTracks(0) - 1 do
  local track, total = reaper.GetTrack(0, t), 0
  for i = 0, reaper.CountTrackMediaItems(track) - 1 do
    total = total + reaper.GetMediaItemInfo_Value(reaper.GetTrackMediaItem(track, i), "D_LENGTH")
  end
  if total > best then best, tr = total, track end
end
if not tr then return end

local function read(from, to)
  from = math.max(0, from)
  local n = math.floor((to - from) * SR)
  if n <= 0 then return {}, 0 end
  local acc = reaper.CreateTrackAudioAccessor(tr)
  local buf = reaper.new_array(n)
  reaper.GetAudioAccessorSamples(acc, SR, 1, from, n, buf)
  reaper.DestroyAudioAccessor(acc)
  return buf.table(), n
end
local a, na = read(s - AROUND, s)
local b, nb = read(e, e + AROUND)
local xf = math.min(math.floor(XF * SR), na, nb)
local out, k = {}, 0
for i = 1, na - xf do k = k + 1; out[k] = a[i] end
for i = 1, xf do -- short crossfade, as the real cut gets
  local w = i / (xf + 1)
  k = k + 1; out[k] = a[na - xf + i] * (1 - w) + b[i] * w
end
for i = xf + 1, nb do k = k + 1; out[k] = b[i] end

local path = dir .. "hear the cut.wav"
local f = io.open(path, "wb")
f:write("RIFF", string.pack("<I4", 36 + k * 2), "WAVE", "fmt ",
  string.pack("<I4I2I2I4I4I2I2", 16, 1, 1, SR, SR * 2, 2, 16), "data", string.pack("<I4", k * 2))
local blk, m = {}, 0
for i = 1, k do
  local v = out[i] * GAIN * 32767
  if v > 32767 then v = 32767 elseif v < -32767 then v = -32767 end
  m = m + 1; blk[m] = math.tointeger(v // 1)
  if m == 1024 or i == k then f:write(string.pack("<" .. string.rep("i2", m), table.unpack(blk, 1, m))); m = 0 end
end
f:close()

local src = reaper.PCM_Source_CreateFromFile(path)
local pv = reaper.CF_CreatePreview(src)
reaper.CF_Preview_Play(pv)
M.say(string.format("Hearing the cut, %.2f seconds removed", e - s))
local t0, len = reaper.time_precise(), k / SR

local function done()
  reaper.CF_Preview_Stop(pv)
  reaper.PCM_Source_Destroy(src)
end
reaper.atexit(done)
local function wait()
  -- Stop early if the user starts playing or moves on with the arrows.
  if reaper.time_precise() - t0 > len + 0.1 or M.playing() then return end
  reaper.defer(wait)
end
wait()
