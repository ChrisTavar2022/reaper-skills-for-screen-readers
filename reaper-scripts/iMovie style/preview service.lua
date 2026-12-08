-- Background helper for the iMovie-style arrow keys. Runs quietly while REAPER is open:
-- ends each short arrow-key preview on time, plays the audio in reverse at normal speed
-- while Left Arrow is held (like iMovie), and stops where you let go of a held arrow.
-- Started from __startup.lua; a second launch is ignored without asking.
if reaper.set_action_options then reaper.set_action_options(2) end
local NS = "imoviestyle"
local FIRST = 0.75     -- seconds reversed at first (small, so it starts quickly)
local WINDOW = 2       -- seconds reversed at a time after that, prepared while the last plays
local SR = 32000
local GAIN = 3.0       -- reversed audio skips the track's effects; bring it up to a similar level
local CHUNK = 0.4      -- fallback without SWS: jump back in chunks played forwards
local DIR = reaper.GetResourcePath() .. "/Scripts/iMovie style/"

local function get(k) return reaper.GetExtState(NS, k) end
local function set(k, v) reaper.SetExtState(NS, k, tostring(v), false) end
local function fmt(pos)
  local m = math.floor(pos / 60)
  return string.format("%d:%06.3f", m, pos - m * 60)
end

local me = tostring(reaper.time_precise())
set("service", me)
set("version", "keys-2")
local can_reverse = (reaper.CF_CreatePreview and reaper.CreateTrackAudioAccessor) and true or false

-- Reverse playback state.
local rev, rev_src, rev_end, rev_start, rev_t0, file_n = nil, nil, 0, 0, 0, 0

local function stop_reverse()
  if rev then reaper.CF_Preview_Stop(rev) rev = nil end
  if rev_src then reaper.PCM_Source_Destroy(rev_src) rev_src = nil end
end

-- The track with a clip under pos (first match), else the first track.
local function speech_track(pos)
  for t = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, t)
    for i = 0, reaper.CountTrackMediaItems(tr) - 1 do
      local it = reaper.GetTrackMediaItem(tr, i)
      local p = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
      if pos > p and pos <= p + reaper.GetMediaItemInfo_Value(it, "D_LENGTH") + 0.001 then return tr end
    end
  end
  return reaper.GetTrack(0, 0)
end

-- Write samples to a 16-bit mono WAV, last sample first.
local BLK = 1024
local BLK_FMT = "<" .. string.rep("i2", BLK)
local function write_reversed_wav(path, s, n)
  local f = io.open(path, "wb")
  if not f then return false end
  f:write("RIFF", string.pack("<I4", 36 + n * 2), "WAVE", "fmt ",
    string.pack("<I4I2I2I4I4I2I2", 16, 1, 1, SR, SR * 2, 2, 16), "data", string.pack("<I4", n * 2))
  local blk, k, unpack, pack = {}, 0, table.unpack, string.pack
  local scale = GAIN * 32767
  for i = n, 1, -1 do
    local v = s[i] * scale
    if v > 32767 then v = 32767 elseif v < -32767 then v = -32767 end
    k = k + 1
    blk[k] = math.tointeger(v // 1)
    if k == BLK then f:write(pack(BLK_FMT, unpack(blk, 1, BLK))) k = 0 end
  end
  if k > 0 then f:write(pack("<" .. string.rep("i2", k), unpack(blk, 1, k))) end
  f:close()
  return true
end

-- Make a reversed file of the len seconds of audio before pos. Returns {path, ws, we}.
local function build(pos, len)
  local ws = math.max(0, pos - len)
  local n = math.floor((pos - ws) * SR)
  if n < SR * 0.05 then return nil, "too close to the start" end
  local tr = speech_track(pos)
  if not tr then return nil, "no track" end
  local acc = reaper.CreateTrackAudioAccessor(tr)
  local buf = reaper.new_array(n)
  reaper.GetAudioAccessorSamples(acc, SR, 1, ws, n, buf)
  reaper.DestroyAudioAccessor(acc)
  file_n = file_n % 3 + 1 -- rotate files so none is rewritten while still playing
  local path = DIR .. "reverse" .. file_n .. ".wav"
  if not write_reversed_wav(path, buf.table(), n) then return nil, "could not write " .. path end
  return { path = path, ws = ws, we = pos }
end

local nxt = nil -- the next stretch, prepared ahead while the current one plays

local function play(b)
  stop_reverse()
  rev_src = reaper.PCM_Source_CreateFromFile(b.path)
  rev = reaper.CF_CreatePreview(rev_src)
  reaper.CF_Preview_Play(rev)
  rev_end, rev_start, rev_t0 = b.we, b.ws, reaper.time_precise()
  set("chunk_start", b.we)
end

-- Start playing backwards from pos: a short first stretch so it starts quickly.
local function start_reverse_raw(pos)
  nxt = nil
  local b, why = build(pos, FIRST)
  if not b then return false, why end
  play(b)
  return true
end

-- Never let a problem here stop the helper; note it for troubleshooting instead.
local function start_reverse(pos)
  local ok, res, why = pcall(start_reverse_raw, pos)
  if not ok then why = res end
  if not (ok and res) then
    stop_reverse()
    set("reverse_error", tostring(why))
    return false
  end
  set("reverse_error", "")
  return true
end

-- Where reverse playback has got to, in project time.
local function reverse_position(at)
  return math.max(rev_start, rev_end - math.max(0, (at or reaper.time_precise()) - rev_t0))
end

-- With the js_ReaScriptAPI extension, check whether the arrow key is physically held down.
-- That is exact: no guessing from key-repeat timing, which REAPER delays when it is busy.
local HOLD_AFTER = 0.25 -- a key down this long is a hold, not a tap (the tap preview lasts 0.3 s)
local VK = { left = 0x25, right = 0x27 }
local function watch_key(now)
  if not reaper.JS_VKeys_GetState then return end
  local dir = get("key_dir")
  if dir == "" or not VK[dir] then return end
  local since = tonumber(get("key_time")) or now
  local state = reaper.JS_VKeys_GetState(since - 0.5)
  local down = state and state:byte(VK[dir]) ~= 0
  if down then
    if get("mode") ~= "hold" then
      if now - since >= HOLD_AFTER then
        local pos = tonumber(get("pos")) or reaper.GetCursorPosition()
        set("mode", "hold")
        set("hold_dir", dir)
        if dir == "left" then
          set("chunk_start", pos)
          set("next_chunk", 0)
          set("reverse_req", pos)
        elseif (reaper.GetPlayState() & 1) == 0 then
          reaper.OnPlayButton()
        end
      end
    end
    if get("mode") == "hold" then set("stop_at", now + 5) end -- keep going while the key is down
  else
    set("key_dir", "")
    if get("mode") == "hold" then
      set("last_press", now - 0.04) -- land exactly where the key was let go
      set("stop_at", now)
    end
  end
end

-- A short log of what happened, for troubleshooting (last ~200 lines).
local LOG = DIR .. "arrow keys log.txt"
local log_lines = {}
local function note(msg)
  log_lines[#log_lines + 1] = string.format("%s %.3f %s", os.date("%H:%M:%S"), reaper.time_precise() % 1000, msg)
  if #log_lines > 200 then table.remove(log_lines, 1) end
  local f = io.open(LOG, "w")
  if f then f:write(table.concat(log_lines, "\n"), "\n") f:close() end
end

-- Scrub is switched off for a moment while our scripts move the cursor (see common.lua).
local function restore_scrub(now)
  local saved = tonumber(reaper.GetExtState(NS, "scrub_saved"))
  if saved and reaper.SNM_SetIntConfigVar and now >= (tonumber(get("scrub_restore_at")) or 0) then
    reaper.SNM_SetIntConfigVar("scrubmode", saved)
    reaper.SetExtState(NS, "scrub_saved", "", true)
    set("scrub_restore_at", 0)
  end
end

local function move(pos)
  if reaper.SNM_GetIntConfigVar then
    local sm = reaper.SNM_GetIntConfigVar("scrubmode", 0)
    if sm ~= 0 then
      if reaper.GetExtState(NS, "scrub_saved") == "" then reaper.SetExtState(NS, "scrub_saved", tostring(sm), true) end
      reaper.SNM_SetIntConfigVar("scrubmode", 0)
    end
    if reaper.GetExtState(NS, "scrub_saved") ~= "" then set("scrub_restore_at", reaper.time_precise() + 0.4) end
  end
  reaper.SetEditCurPos(pos, true, false)
end

local function loop()
  if get("service") ~= me then stop_reverse() return end -- replaced by a newer copy
  local now = reaper.time_precise()
  set("alive", now)
  restore_scrub(now)

  if get("previewing") ~= "1" then
    if rev then stop_reverse() end -- stopped from elsewhere (Space, a bracket, Delete)
    if get("key_dir") ~= "" then set("key_dir", "") end
  else
    watch_key(now)
    local hold = get("mode") == "hold"
    local left = hold and get("hold_dir") == "left"

    if left and can_reverse then
      local req = get("reverse_req")
      if req ~= "" then
        set("reverse_req", "")
        if (reaper.GetPlayState() & 1) == 1 then reaper.OnStopButton() end
        start_reverse(tonumber(req) or reaper.GetCursorPosition())
        -- Starting takes a moment; don't mistake that pause for letting go of the key.
        set("stop_at", reaper.time_precise() + 0.3)
      elseif rev then
        -- Never let REAPER's own (forward) playback run on top of the reversed sound.
        if (reaper.GetPlayState() & 1) == 1 then
          reaper.OnStopButton()
          note("forward playback started during reverse; stopped it")
        end
        local cur = reverse_position(now)
        set("chunk_start", cur)
        -- Prepare the next stretch while this one is still playing (sound keeps going meanwhile).
        if nxt == nil and rev_start > 0.05 and cur - rev_start < 0.5 then
          local ok, b = pcall(build, rev_start, WINDOW)
          nxt = ok and b or false
          set("stop_at", math.max(tonumber(get("stop_at")) or 0, reaper.time_precise() + 0.2))
        end
        if cur <= rev_start + 0.005 then -- this stretch is used up
          if nxt then
            play(nxt)
            nxt = nil
          elseif rev_start > 0.05 then
            start_reverse(rev_start)
            set("stop_at", math.max(tonumber(get("stop_at")) or 0, reaper.time_precise() + 0.2))
          else
            set("stop_at", now) -- reached the start of the project
          end
        end
      end
    elseif left and now >= (tonumber(get("next_chunk")) or 0) then
      -- Fallback without SWS: jump back one chunk at a time and play it forwards.
      local cs = math.max(0, (tonumber(get("chunk_start")) or reaper.GetCursorPosition()) - CHUNK)
      set("chunk_start", cs)
      set("next_chunk", now + CHUNK)
      reaper.SetEditCurPos(cs, true, true)
      if (reaper.GetPlayState() & 1) == 0 then reaper.OnPlayButton() end
    end

    local stop_at = tonumber(get("stop_at")) or 0
    if stop_at > 0 and now >= stop_at then
      local pos
      if left and rev then
        -- Land where the key was let go (just after its last repeat), not where the tail ended.
        local last = tonumber(get("last_press")) or now
        pos = reverse_position(math.min(now, last + 0.04))
        stop_reverse()
      elseif left then
        pos = tonumber(get("chunk_start")) or reaper.GetCursorPosition()
      elseif hold then
        -- Land where the key was let go, not where the tail ended.
        local last = tonumber(get("last_press")) or now
        pos = math.max(0, reaper.GetPlayPosition() - math.max(0, now - (last + 0.04)))
      else
        pos = tonumber(get("pos")) or reaper.GetCursorPosition()
      end
      if hold then
        set("hold_ended", now)
        set("hold_ended_dir", get("hold_dir"))
      end
      set("stop_at", 0)
      set("previewing", 0)
      set("mode", "tap")
      set("chunk_start", pos)
      if (reaper.GetPlayState() & 1) == 1 then reaper.OnStopButton() end
      move(pos)
      note(string.format("%s stopped at %s", hold and ("hold " .. get("hold_dir")) or "tap", fmt(pos)))
      if hold and reaper.osara_outputMessage then reaper.osara_outputMessage(fmt(pos)) end
    end
  end
  reaper.defer(loop)
end
reaper.atexit(stop_reverse)
loop()
