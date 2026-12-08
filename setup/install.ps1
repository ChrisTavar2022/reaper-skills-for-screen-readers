<#
Install or update the REAPER screen reader video tools on this computer.

Easiest: double-click install.cmd in the main folder. Or from PowerShell in this folder:
    powershell -ExecutionPolicy Bypass -File install.ps1
Options:
    -DryRun                 only say what it would do
    -ReaperExe "D:\REAPER\reaper.exe"   use this REAPER (for a portable copy that is not open)
    -SkipPython             do not make the Python environment (no clean-up or subtitles)
    -NoWinget               do not install uv automatically
    -NoMemory               do not add the starter Claude memory files (if Claude already knows you)
    -Update                 used by tools\update_kit.py: refresh everything, never close REAPER

What it does (it never deletes anything; files it replaces get a .bak copy):
 1. Finds REAPER: the one that is open, else -ReaperExe, else the usual install folders.
    A portable copy (reaper.ini next to reaper.exe) keeps its files in its own folder.
 2. Installs uv with winget if it is missing (uv then downloads Python 3.12 by itself).
 3. Copies the tools to %LOCALAPPDATA%\clip-cleanup and makes the Python environment.
 4. Copies the REAPER scripts and starts the arrow-key preview helper with REAPER.
 5. Connects Claude Code to REAPER (TwelveTake REAPER MCP server and its bridge, started with REAPER).
 6. Copies the Claude skills and starter memory files (your own memory files are kept).
 7. Makes the Sound Effects, Music and Subtitles folders.
 8. Adds the keys. REAPER must close for this: if it is open you are asked to close it
    (save your project first); if it is closed, REAPER opens by itself for a few seconds.
 9. Checks everything and lists anything still missing.
Every step prints one short line.
#>
param([switch]$DryRun, [string]$ReaperExe = "", [switch]$SkipPython, [switch]$NoWinget, [switch]$NoMemory,
      [switch]$Update, [string]$KitCommit = "")
# "Continue" so that programs writing progress to stderr (pip, uv, claude) do not stop the installer;
# failures that matter are checked by hand and stop with a message.
$ErrorActionPreference = "Continue"
$Pkg = Split-Path -Parent $PSScriptRoot
$Tools = Join-Path $env:LOCALAPPDATA "clip-cleanup"
$Skills = Join-Path $env:USERPROFILE ".claude\skills"
$Slug = ($env:USERPROFILE -replace '[:\\/ ._]', '-')
$Memory = Join-Path $env:USERPROFILE ".claude\projects\$Slug\memory"
$Docs = if (Test-Path (Join-Path $env:USERPROFILE "OneDrive\Documents")) { Join-Path $env:USERPROFILE "OneDrive\Documents\REAPER" } else { Join-Path $env:USERPROFILE "Documents\REAPER" }
if ($env:REAPER_MEDIA_DIR) { $Docs = $env:REAPER_MEDIA_DIR }

function Say($t) { Write-Output $t }
function Copy-Safe($src, $dst, [switch]$KeepExisting) {
  if ((Test-Path $dst) -and $KeepExisting) { return }
  if ((Test-Path $dst) -and ((Get-FileHash $src).Hash -eq (Get-FileHash $dst).Hash)) { return }
  if ($DryRun) { Say "  would copy $(Split-Path -Leaf $src) to $dst"; return }
  $dir = Split-Path -Parent $dst
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force $dir -ErrorAction Stop | Out-Null }
  if (Test-Path $dst) { Copy-Item $dst "$dst.bak" -Force -ErrorAction Stop }
  Copy-Item $src $dst -Force -ErrorAction Stop
}
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User") + ";" + (Join-Path $env:USERPROFILE ".local\bin")
}
function Find-Command($names) {
  foreach ($n in $names) { $c = Get-Command $n -ErrorAction SilentlyContinue; if ($c) { return $c.Source } }
  return $null
}
function Reaper-Running { return [bool](Get-Process reaper -ErrorAction SilentlyContinue) }

# 1. REAPER
Say "Step 1 of 9: finding REAPER"
$proc = Get-Process reaper -ErrorAction SilentlyContinue | Select-Object -First 1
if ($ReaperExe) { $exe = $ReaperExe }
elseif ($proc -and $proc.Path) { $exe = $proc.Path }
else {
  $exe = @("$env:ProgramFiles\REAPER (x64)\reaper.exe", "$env:ProgramFiles\REAPER\reaper.exe",
           "${env:ProgramFiles(x86)}\REAPER\reaper.exe", "$env:LOCALAPPDATA\Programs\REAPER (x64)\reaper.exe") |
         Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}
if (-not $exe -or -not (Test-Path $exe)) {
  throw "REAPER was not found. Install it from reaper.fm, or open the REAPER you use and run this again, or add -ReaperExe with the full path to reaper.exe."
}
$exeDir = Split-Path -Parent $exe
$Resource = if (Test-Path (Join-Path $exeDir "reaper.ini")) { $exeDir } else { Join-Path $env:APPDATA "REAPER" }
$Portable = ($Resource -eq $exeDir)
$Scripts = Join-Path $Resource "Scripts"
Say ("  using $exe" + $(if ($Portable) { " (portable copy, settings in its own folder)" } else { "" }))
if (-not (Test-Path $Resource)) {
  throw "REAPER has not been opened yet on this computer. Open it once, close it, then run this again."
}

# 2. Python and uv
Say "Step 2 of 9: Python and uv"
Refresh-Path
# uv runs the REAPER connection for Claude and makes the Python environment; it downloads Python 3.12 itself.
$winget = Find-Command @("winget")
$uv = Find-Command @("uv")
if (-not $uv) {
  if ($DryRun) { Say "  would install uv with winget" }
  elseif (-not $winget -or $NoWinget) { throw "uv is missing. Install it from docs.astral.sh/uv, then run this again." }
  else {
    Say "  installing uv, this takes a minute"
    & $winget install --id astral-sh.uv -e --silent --accept-package-agreements --accept-source-agreements | Out-Null
    Refresh-Path
    $uv = Find-Command @("uv")
    if (-not $uv) { throw "uv could not be installed. Install it from docs.astral.sh/uv, then run this again." }
  }
}
$uvx = Find-Command @("uvx")
Say "  ready"

# 3. Tools and Python environment
Say "Step 3 of 9: tools to $Tools"
Get-ChildItem (Join-Path $Pkg "tools") -File | ForEach-Object { Copy-Safe $_.FullName (Join-Path $Tools $_.Name) }
if (-not $KitCommit -and (Test-Path (Join-Path $Pkg ".git")) -and (Find-Command @("git"))) {
  $KitCommit = (& git -C $Pkg rev-parse HEAD 2>$null | Select-Object -First 1)
}
$settings = [ordered]@{ reaper_exe = $exe; resource_path = $Resource; media_dir = $Docs; kit_path = $Pkg; kit_commit = "$KitCommit"; repo = "ChrisTavar2022/reaper-skills-for-screen-readers" }
if (-not $DryRun) {
  if (-not (Test-Path $Tools)) { New-Item -ItemType Directory -Force $Tools | Out-Null }
  $settings | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $Tools "settings.json")
}
$venvPy = Join-Path $Tools ".venv\Scripts\python.exe"
if ($SkipPython) { Say "  skipping the Python environment" }
elseif ($DryRun) { Say "  would make or update the Python environment (about 5 GB with graphics card support)" }
else {
  if (-not (Test-Path $venvPy)) {
    Say "  making the Python environment"
    & $uv venv --python 3.12 --quiet (Join-Path $Tools ".venv")
    if (-not (Test-Path $venvPy)) { throw "The Python environment could not be made. Check your internet connection and run this again." }
  }
  Say "  installing Python packages, this can take several minutes the first time"
  & $uv pip install --quiet --python $venvPy -r (Join-Path $PSScriptRoot "requirements.txt")
  if ($LASTEXITCODE -ne 0) { throw "Installing the Python packages failed. Check your internet connection and run this again." }
}

# 4. REAPER scripts
Say "Step 4 of 9: REAPER scripts to $Scripts"
Get-ChildItem (Join-Path $Pkg "reaper-scripts") -Recurse -File | ForEach-Object {
  $rel = $_.FullName.Substring((Join-Path $Pkg "reaper-scripts").Length + 1)
  Copy-Safe $_.FullName (Join-Path $Scripts $rel)
}
$startup = Join-Path $Scripts "__startup.lua"
$snippet = @'
-- Screen reader editing: arrow-key preview helper: start
do
    local ok, err = pcall(dofile, reaper.GetResourcePath() .. "/Scripts/iMovie style/preview service.lua")
    if not ok then reaper.ShowConsoleMsg("Arrow-key preview helper did not start: " .. tostring(err) .. "\n") end
end
-- Screen reader editing: arrow-key preview helper: end
'@
$current = if (Test-Path $startup) { Get-Content -Encoding UTF8 $startup -Raw } else { "" }
if ($current -match "preview service\.lua") { }
elseif ($DryRun) { Say "  would start the preview helper from __startup.lua" }
else { Add-Content -Path $startup -Value $snippet -Encoding UTF8; Say "  preview helper starts with REAPER" }

$fxDir = Join-Path $Resource "Effects\Screen reader kit"
Get-ChildItem (Join-Path $Pkg "effects") -File | ForEach-Object { Copy-Safe $_.FullName (Join-Path $fxDir $_.Name) }

# 5. Claude Code and the REAPER bridge
Say "Step 5 of 9: connecting Claude Code to REAPER"
$claude = Find-Command @("claude")
if (-not $uvx) { Say "  uv is missing, so this step was skipped" }
elseif ($DryRun) { Say "  would install the TwelveTake REAPER MCP bridge into $Scripts and start it with REAPER" }
else {
  if ($Portable) { & $uvx twelvetake-reaper-mcp --install-bridge $Scripts --autostart | Out-Null }
  else { & $uvx twelvetake-reaper-mcp --install-bridge --autostart | Out-Null }
  Say "  bridge installed and set to start with REAPER"
}
if (-not $claude) {
  Say "  Claude Code is not installed yet. Install it (claude.com/claude-code), then run this again to connect it."
} else {
  $null = & $claude mcp get reaper 2>&1
  $have = ($LASTEXITCODE -eq 0)
  if ($have -and -not $Portable) { Say "  Claude already connects to REAPER" }
  elseif ($DryRun) { Say "  would add the reaper MCP server to Claude Code" }
  else {
    if ($have) { & $claude mcp remove reaper -s user 2>&1 | Out-Null }
    if ($Portable) {
      & $claude mcp add reaper -s user -e "REAPER_BRIDGE_DIR=$(Join-Path $Scripts 'mcp_bridge_data')" -- uvx twelvetake-reaper-mcp | Out-Null
    } else {
      & $claude mcp add reaper -s user -- uvx twelvetake-reaper-mcp | Out-Null
    }
    Say "  reaper MCP server added to Claude Code"
  }
}

# 6. Claude skills and memory
Say "Step 6 of 9: Claude skills and memory"
Get-ChildItem (Join-Path $Pkg "claude\skills") -Recurse -File | ForEach-Object {
  $rel = $_.FullName.Substring((Join-Path $Pkg "claude\skills").Length + 1)
  Copy-Safe $_.FullName (Join-Path $Skills $rel)
}
$index = Join-Path $Memory "MEMORY.md"
if (-not $NoMemory) {
Get-ChildItem (Join-Path $Pkg "claude\memory") -File | Where-Object Name -ne "MEMORY.md" | ForEach-Object {
  Copy-Safe $_.FullName (Join-Path $Memory $_.Name) -KeepExisting
}
$lines = Get-Content -Encoding UTF8 (Join-Path $Pkg "claude\memory\MEMORY.md") | Where-Object { $_ -like "- *" }
$have = if (Test-Path $index) { Get-Content -Encoding UTF8 $index -Raw } else { "" }
foreach ($l in $lines) {
  $file = [regex]::Match($l, '\(([^)]+\.md)\)').Groups[1].Value
  if ($have -match [regex]::Escape("($file)")) { continue }
  if ($DryRun) { Say "  would add $file to Claude's memory index" }
  else {
    if (-not (Test-Path $Memory)) { New-Item -ItemType Directory -Force $Memory | Out-Null }
    Add-Content -Path $index -Value $l -Encoding UTF8
  }
}
}

# 7. Media folders
Say "Step 7 of 9: media folders in $Docs"
foreach ($d in @("Sound Effects", "Music", "Subtitles")) {
  $p = Join-Path $Docs $d
  if ((-not (Test-Path $p)) -and (-not $DryRun)) { New-Item -ItemType Directory -Force $p | Out-Null }
}

# 8. Keys
Say "Step 8 of 9: keys"
$bind = Join-Path $PSScriptRoot "bind_keys.py"
$keyPy = if (Test-Path $venvPy) { $venvPy } else { $null }
$reg = Join-Path $Tools "registered_scripts.json"
$bound = $false
if ((Test-Path $reg) -and $keyPy) {
  $regText = Get-Content -Raw $reg
  $sameReaper = $regText -match [regex]::Escape(($Resource -replace '\\', '/'))
  if ($sameReaper) { & $keyPy $bind --check | Out-Null; $bound = ($LASTEXITCODE -eq 0) }
}
if ($bound) { Say "  keys already bound" }
elseif ($Update) { Say "  keys are not all bound: run install.cmd from the kit when REAPER can close for a moment" }
elseif ($DryRun) { Say "  would register the scripts in REAPER, then bind the keys while REAPER is closed" }
elseif (-not $keyPy) { Say "  skipped: Python is needed for the keys" }
else {
  $register = Join-Path $PSScriptRoot "register_scripts.lua"
  if (Test-Path $reg) { Remove-Item $reg }
  $wasOpen = Reaper-Running
  if ($wasOpen) {
    & $exe -nonewinst $register
  } else {
    Say "  opening REAPER for a few seconds to register the scripts"
    $env:SR_KIT_QUIT = "1"
    Start-Process $exe -ArgumentList "-nosplash", "`"$register`""
    Remove-Item Env:SR_KIT_QUIT
  }
  $t = 0
  while (-not (Test-Path $reg) -and $t -lt 60) { Start-Sleep 1; $t++ }
  if (-not (Test-Path $reg)) {
    Say "  REAPER did not answer. If a window is open in REAPER, close it and run this installer again."
  } else {
    if ($wasOpen) {
      Say "  Scripts registered. Now save your project and close REAPER. I am waiting for it to close."
      [console]::beep(880, 200)
    }
    $t = 0
    while ((Reaper-Running) -and $t -lt 900) { Start-Sleep 1; $t++ }
    if (Reaper-Running) {
      Say "  REAPER is still open. Close it, then run this installer again to finish the keys."
    } else {
      Start-Sleep 1
      & $keyPy $bind
      if ($wasOpen) { Say "  opening REAPER again"; Start-Process $exe; Start-Sleep 10 }
    }
  }
}

# 9. Check
Say "Step 9 of 9: checking"
if ($DryRun) { Say "Dry run finished. Nothing was changed." }
elseif (Test-Path $venvPy) {
  & $venvPy (Join-Path $Tools "check_setup.py")
} else {
  Say "Done. Python was skipped, so the clean-up and subtitle tools will not work yet."
}
