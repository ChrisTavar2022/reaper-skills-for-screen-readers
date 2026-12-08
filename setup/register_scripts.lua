-- Key setup, step 1, run INSIDE REAPER (install.ps1 does this for you).
-- Adds the screen reader editing scripts to the action list and writes their action IDs, plus
-- where this REAPER keeps its files, to %LOCALAPPDATA%\clip-cleanup\registered_scripts.json.
-- bind_keys.py (step 2) then binds the keys while REAPER is closed.
-- If REAPER was started by the installer (environment variable SR_KIT_QUIT=1), it closes itself afterwards.
local S = reaper.GetResourcePath() .. "/Scripts/"
local NL = string.char(10)
local list = {
  "Clean up selected clip.lua", "Copy cursor position.lua", "Stop and move cursor here.lua",
  "iMovie style/Step cursor back.lua", "iMovie style/Step cursor forward.lua",
  "iMovie style/Play or stop here.lua", "iMovie style/Mark selection start.lua",
  "iMovie style/Mark selection end.lua", "iMovie style/Delete selection.lua",
  "iMovie style/Play marked section.lua", "iMovie style/Hear the cut.lua",
}
local function esc(s) return (s:gsub("\\", "/"):gsub('"', '\\"')) end
local rows = {}
for k, rel in ipairs(list) do
  local id = reaper.AddRemoveReaScript(true, 0, S .. rel, k == #list)
  local named = id ~= 0 and reaper.ReverseNamedCommandLookup(id) or nil
  rows[#rows + 1] = string.format('  "%s": "%s"', rel, named and ("_" .. named) or "")
end
rows[#rows + 1] = string.format('  "resource_path": "%s"', esc(reaper.GetResourcePath()))
rows[#rows + 1] = string.format('  "exe_path": "%s"', esc(reaper.GetExePath()))
local out = os.getenv("LOCALAPPDATA") .. "/clip-cleanup/registered_scripts.json"
local f = io.open(out .. ".tmp", "w")
f:write("{" .. NL .. table.concat(rows, "," .. NL) .. NL .. "}" .. NL)
f:close()
os.remove(out)
os.rename(out .. ".tmp", out)
if os.getenv("SR_KIT_QUIT") == "1" then
  reaper.Main_OnCommand(40004, 0) -- File: Quit REAPER
elseif reaper.osara_outputMessage then
  reaper.osara_outputMessage("Scripts registered. Close REAPER to finish the key setup.")
end
