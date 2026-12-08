-- Shared helpers for the iMovie-style editing actions.
--
-- Arrow keys: a tap moves 0.05 s and plays a short preview. Holding Right plays forward
-- at normal speed; holding Left plays the audio in reverse at normal speed, like iMovie. Letting go stops and leaves the cursor there. The background helper
-- ("preview service.lua") ends previews and drives the backward chunks, so these actions
-- finish instantly and never trigger REAPER's "terminate instance" prompt.
local M = {}
local NS = "imoviestyle"
local DIR = reaper.GetResourcePath() .. "/Scripts/iMovie style/"
local HOLD_GAP = 0.3     -- presses closer together than this are key repeats (a held key)
local HOLD_TAIL = 0.35   -- keep going this long after the last key repeat (REAPER can be busy
                         -- decoding video, which delays repeats; where you let go is still exact)

local function get(k) return reaper.GetExtState(NS, k) end
local function set(k, v) reaper.SetExtState(NS, k, tostring(v), false) end

-- Move the edit cursor without REAPER's scrub sound (a short slowed-down snippet it plays when
-- an action moves the cursor while stopped). Scrub is switched off for a moment and the
-- helper switches it back on 0.4 s later, so Alt+Shift arrow scrubbing still works.
local function move(pos, view)
  if reaper.SNM_GetIntConfigVar then
    local sm = reaper.SNM_GetIntConfigVar("scrubmode", 0)
    if sm ~= 0 then
      if reaper.GetExtState(NS, "scrub_saved") == "" then reaper.SetExtState(NS, "scrub_saved", tostring(sm), true) end
      reaper.SNM_SetIntConfigVar("scrubmode", 0)
    end
    if reaper.GetExtState(NS, "scrub_saved") ~= "" then set("scrub_restore_at", reaper.time_precise() + 0.4) end
  end
  reaper.SetEditCurPos(pos, view, false)
end
M.move = move

-- Start and end marks, remembered separately for each project (a zero-length REAPER time
-- selection cannot hold one mark on its own). When both are set they become the time selection.
function M.get_marks()
  local _, a = reaper.GetProjExtState(0, NS, "mark_start")
  local _, b = reaper.GetProjExtState(0, NS, "mark_end")
  local s, e = tonumber(a), tonumber(b)
  -- If someone changed the time selection another way (mouse, OSARA), follow it instead.
  local ts, te = reaper.GetSet_LoopTimeRange(false, false, 0, 0, false)
  if te - ts > 0.001 and not (s and e and math.abs(ts - s) < 0.0005 and math.abs(te - e) < 0.0005) then
    return ts, te
  end
  return s, e
end

function M.set_marks(s, e)
  reaper.SetProjExtState(0, NS, "mark_start", s and string.format("%.6f", s) or "")
  reaper.SetProjExtState(0, NS, "mark_end", e and string.format("%.6f", e) or "")
  if s and e and e - s > 0.001 then
    reaper.GetSet_LoopTimeRange(true, false, s, e, false)
  else
    reaper.GetSet_LoopTimeRange(true, false, 0, 0, false)
  end
end

function M.fmt(pos)
  local m = math.floor(pos / 60)
  return string.format("%d:%06.3f", m, pos - m * 60)
end

function M.say(msg)
  if reaper.osara_outputMessage then reaper.osara_outputMessage(msg) end
end

function M.playing()
  return (reaper.GetPlayState() & 1) == 1
end

function M.previewing()
  return get("previewing") == "1" and M.playing()
end

-- Where a preview or held arrow has got to.
function M.preview_position()
  if get("mode") == "hold" then
    if get("hold_dir") == "left" then return tonumber(get("chunk_start")) or reaper.GetCursorPosition() end
    return reaper.GetPlayPosition()
  end
  return tonumber(get("pos")) or reaper.GetCursorPosition()
end

-- Stop a preview or held arrow and leave the cursor where it got to.
function M.cancel_preview()
  if get("previewing") == "1" then
    local pos = M.preview_position()
    set("stop_at", 0)
    set("previewing", 0)
    set("mode", "tap")
    set("key_dir", "")
    if M.playing() then reaper.OnStopButton() end
    move(pos, false)
  end
end

-- The position to act on: where playback is, or else the edit cursor.
-- Real playback is stopped and the cursor left at that point.
function M.here()
  if get("previewing") == "1" then
    M.cancel_preview()
    return reaper.GetCursorPosition()
  end
  if M.playing() then
    local pos = reaper.GetPlayPosition()
    reaper.OnStopButton()
    move(pos, false)
    return pos
  end
  return reaper.GetCursorPosition()
end

-- Make sure the background helper is running.
local function ensure_service()
  local alive = tonumber(get("alive"))
  if alive and reaper.time_precise() - alive < 1.5 then return true end
  local cmd = reaper.NamedCommandLookup(reaper.GetExtState(NS, "service_cmd"))
  if cmd == 0 then
    cmd = reaper.AddRemoveReaScript(true, 0, DIR .. "preview service.lua", true)
    if cmd ~= 0 then reaper.SetExtState(NS, "service_cmd", "_" .. reaper.ReverseNamedCommandLookup(cmd), true) end
  end
  if cmd ~= 0 then reaper.Main_OnCommand(cmd, 0) end
  return cmd ~= 0
end

-- Arrow key: step is -0.05 (Left) or 0.05 (Right).
function M.step(step, preview)
  local now = reaper.time_precise()
  local dir = step > 0 and "right" or "left"
  local last = tonumber(get("last_press")) or 0
  -- With js_ReaScriptAPI the helper watches the physical key: while it is down, the presses
  -- that arrive are just Windows' key repeats, so ignore them.
  local js = reaper.JS_VKeys_GetState ~= nil
  if js and get("key_dir") == dir and get("previewing") == "1" then return end
  local recent = now - last < HOLD_GAP and get("last_dir") == dir
  local held = recent and get("previewing") == "1"
  -- REAPER was busy, the key repeats came late and the hold stopped by mistake: carry on.
  local resume = not js and recent and not held and get("hold_ended_dir") == dir
    and now - (tonumber(get("hold_ended")) or 0) < 0.6
  set("last_press", now)
  set("last_dir", dir)

  if resume then
    local pos = reaper.GetCursorPosition()
    set("previewing", 1)
    set("mode", "hold")
    set("hold_dir", dir)
    set("pos", pos)
    set("stop_at", now + HOLD_TAIL)
    if dir == "left" then
      set("chunk_start", pos)
      set("next_chunk", 0)
      set("reverse_req", pos)
    else
      reaper.OnPlayButton()
    end
    return
  end

  if held then
    if get("mode") ~= "hold" then
      set("mode", "hold")
      set("hold_dir", dir)
      if dir == "left" then
        set("chunk_start", tonumber(get("pos")) or reaper.GetCursorPosition())
        set("next_chunk", 0) -- the helper starts the first backward chunk right away
        set("reverse_req", tonumber(get("pos")) or reaper.GetCursorPosition()) -- play backwards from here
      end
    end
    set("stop_at", math.max(tonumber(get("stop_at")) or 0, now + HOLD_TAIL))
    return
  end

  -- A tap: move a small step and play a short preview from there.
  local pos = math.max(0, M.here() + step)
  move(pos, true)
  if not ensure_service() then return end
  set("mode", "tap")
  set("pos", pos)
  set("previewing", 1)
  set("stop_at", now + preview)
  if js then
    set("key_dir", dir)
    set("key_time", now)
  end
  reaper.OnPlayButton()
end

return M
