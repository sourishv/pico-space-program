<#
.SYNOPSIS
  One-time setup of the build PC for the "Impedance Atlas" PICO competition entry. Costs nothing.

.DESCRIPTION
  Put this folder somewhere that is NOT synced (not Dropbox/OneDrive), e.g.
  C:\Users\<you>\AndroidStudioProjects\pico-space-program, then run from that folder:

      powershell -NoProfile -ExecutionPolicy Bypass -File .\setup-build-pc.ps1 -CheckOnly   # look first
      powershell -NoProfile -ExecutionPolicy Bypass -File .\setup-build-pc.ps1              # do it

  (-ExecutionPolicy Bypass applies to that one process only; it doesn't change your settings.)

  Steps (each is skipped when already done):
    1. Check git, Node.js 20+, npm, Python 3.10+ and the Claude Code CLI ("claude").
    2. npm install -g @picoxr/pico-cli@0.7.0
    3. pico-cli setup --agent-tool claude-code --region us --yes
       (user-level: Java runtime, PICO knowledge data, Unity CLI, PICO plugin + MCP servers for Claude Code)
    4. Rebuild the EIS dataset + 3D models in eis-assets (Python venv).
    5. pico-cli project create --template volumetric --dir .\app --name ImpedanceAtlas --package com.sourishv.impedanceatlas
    6. pico-cli project configure --platform spatial --project <app> --workspace-root . --agent-tool claude-code --yes
    7. PICO Emulator: emulator setup (diagnose), install (free download), create an AVD.  Skip with -SkipEmulator.
    8. pico-cli doctor -> setup-logs\doctor.json, with a summary of anything that needs attention.

  PICO CLI telemetry is turned off for these commands (PICO_CLI_NO_TELEMETRY=1).
  Works in Windows PowerShell 5.1 and PowerShell 7.
#>
[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$SkipEmulator
)

# Native tools write progress to stderr; 'Continue' keeps Windows PowerShell 5.1 from treating that as a
# fatal error. Failures are detected from exit codes instead (Invoke-Native throws on a non-zero exit).
$ErrorActionPreference = 'Continue'
$env:PICO_CLI_NO_TELEMETRY = '1'
$Root = $PSScriptRoot
$App = Join-Path $Root 'app'
$Logs = Join-Path $Root 'setup-logs'
$PicoCliVersion = '0.7.0'
$AgentTool = 'claude-code'
$Region = 'us'

function Write-Step([string]$n, [string]$text) { Write-Host ''; Write-Host "[$n] $text" -ForegroundColor Cyan }

function Find-Command([string[]]$names) {
    foreach ($n in $names) {
        $c = Get-Command $n -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($c) { return $c.Source }
    }
    return $null
}

function Invoke-Native([string]$exe, [string[]]$argList, [string]$what) {
    Write-Host "  > $exe $($argList -join ' ')" -ForegroundColor DarkGray
    & $exe @argList
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)." }
}

function Get-FirstLine([string]$exe, [string[]]$argList) {
    try { $out = & $exe @argList 2>$null; if ($LASTEXITCODE -eq 0 -and $out) { return ([string]@($out)[0]).Trim() } } catch { }
    return $null
}

function Get-PicoCli {
    $p = Find-Command @('pico-cli.cmd', 'pico-cli')
    if ($p) { return $p }
    $fallback = Join-Path $env:APPDATA 'npm\pico-cli.cmd'
    if (Test-Path $fallback) { return $fallback }
    return $null
}

function Find-SpatialProject {
    if (-not (Test-Path $App)) { return $null }
    $s = Get-ChildItem -Path $App -Recurse -Depth 2 -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -in @('settings.gradle.kts', 'settings.gradle') } | Select-Object -First 1
    if ($s) { return $s.DirectoryName }
    return $null
}

# ---------------------------------------------------------------------------------------------- 1
Write-Step 1 'Checking prerequisites'
if ($Root -match 'Dropbox|OneDrive') {
    Write-Host "  This folder is inside a synced folder ($Root)." -ForegroundColor Red
    Write-Host '  Move it to an unsynced place such as C:\Users\<you>\AndroidStudioProjects\ and run again.'
    exit 1
}

$cs = Get-CimInstance Win32_ComputerSystem
$ramGB = [math]::Round($cs.TotalPhysicalMemory / 1GB)
$cpuName = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name.Trim()
$gpuNames = (Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }) -join ', '
Write-Host "  $($env:COMPUTERNAME): $cpuName, $ramGB GB RAM, $gpuNames"
if ($ramGB -lt 24) {
    Write-Host '  Warning: the PICO Emulator reserves 6 GB of RAM. On a 16 GB laptop (i5-1135G7) it could not start at 6 GB,' -ForegroundColor Yellow
    Write-Host '  and at 4 GB the PICO shell crash-looped with the CPU at 100%. Prefer a PC with 24+ GB RAM and a desktop CPU.' -ForegroundColor Yellow
}

$missing = @()
$git = Find-Command @('git')
if ($git) { Write-Host "  $(Get-FirstLine $git @('--version'))" } else { $missing += 'git             ->  winget install Git.Git' }

$node = Find-Command @('node')
$npm = Find-Command @('npm.cmd', 'npm')
$nodeVersion = if ($node) { Get-FirstLine $node @('--version') } else { $null }
$nodeOk = $false
if ($nodeVersion) {
    $nodeOk = ([int]($nodeVersion.TrimStart('v').Split('.')[0])) -ge 20
    Write-Host "  node $nodeVersion"
}
if (-not $nodeOk) { $missing += 'Node.js 20+     ->  winget install OpenJS.NodeJS.LTS   (then open a new terminal)' }
elseif (-not $npm) { $missing += 'npm             ->  reinstall Node.js LTS' }

$Py = $null
foreach ($spec in @('py -3', 'python')) {
    $parts = $spec.Split(' ')
    $exe = Find-Command @($parts[0])
    if (-not $exe) { continue }
    # No quotes inside the -c code: PowerShell 5.1 and 7 escape embedded quotes differently.
    $pyArgs = @($parts | Select-Object -Skip 1) + @('-c', 'import sys; print(sys.version_info[0], sys.version_info[1])')
    $v = Get-FirstLine $exe $pyArgs
    if ($v -and $v -match '^3 (\d+)$' -and [int]$Matches[1] -ge 10) {
        $Py = @($exe) + @($parts | Select-Object -Skip 1)
        Write-Host "  python 3.$($Matches[1])"
        break
    }
}
if (-not $Py) { $missing += 'Python 3.10+    ->  winget install Python.Python.3.12' }

$claude = Find-Command @('claude')
if (-not $claude) {
    # The Claude Code VS Code extension bundles the CLI. Use the newest one for this script's commands.
    $bundled = Get-ChildItem -Path (Join-Path $HOME '.vscode\extensions') -Filter 'anthropic.claude-code-*' -Directory -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        ForEach-Object { Join-Path $_.FullName 'resources\native-binary\claude.exe' } |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($bundled) {
        $env:PATH = (Split-Path $bundled) + ';' + $env:PATH
        $claude = $bundled
        Write-Host '  (using the Claude Code CLI bundled with the VS Code extension)'
    }
}
if ($claude) { Write-Host "  claude $(Get-FirstLine $claude @('--version'))" }
else { $missing += 'Claude Code CLI ->  irm https://claude.ai/install.ps1 | iex   (then run "claude" once to sign in)' }

$pico = Get-PicoCli
if ($pico) { Write-Host "  pico-cli $(Get-FirstLine $pico @('--version'))" } else { Write-Host '  pico-cli: not installed yet (step 2 installs it)' }

if ($missing.Count -gt 0) {
    Write-Host ''
    Write-Host '  Missing (all free). Install these, open a new terminal, then run this script again:' -ForegroundColor Yellow
    $missing | ForEach-Object { Write-Host "    - $_" }
    exit 1
}
Write-Host '  All prerequisites found.' -ForegroundColor Green

if ($CheckOnly) {
    Write-Host ''
    Write-Host 'Check only: nothing was changed. Run again without -CheckOnly to set up.' -ForegroundColor Green
    exit 0
}

try {
    New-Item -ItemType Directory -Force -Path $Logs -ErrorAction Stop | Out-Null

    # ------------------------------------------------------------------------------------------ 2
    Write-Step 2 "PICO CLI $PicoCliVersion"
    $current = if ($pico) { Get-FirstLine $pico @('--version') } else { $null }
    if ($current -and $current -match [regex]::Escape($PicoCliVersion)) {
        Write-Host '  Already installed.'
    } else {
        Invoke-Native $npm @('install', '-g', "@picoxr/pico-cli@$PicoCliVersion") 'Installing PICO CLI'
        $pico = Get-PicoCli
        if (-not $pico) { throw 'pico-cli was installed but is not on PATH. Open a new terminal and run this script again.' }
    }

    # ------------------------------------------------------------------------------------------ 3
    Write-Step 3 "pico-cli setup (Agent: $AgentTool, region: $Region). Can take several minutes"
    Invoke-Native $pico @('setup', '--agent-tool', $AgentTool, '--region', $Region, '--yes') 'pico-cli setup'
    # setup records PICO_HOME in ~/.pico/config.json but doesn't export it; builds and new sessions need it.
    $picoConfig = Join-Path $HOME '.pico\config.json'
    if (Test-Path $picoConfig) {
        $picoHome = (Get-Content $picoConfig -Raw | ConvertFrom-Json).picoHome
        if ($picoHome -and -not [Environment]::GetEnvironmentVariable('PICO_HOME', 'User')) {
            [Environment]::SetEnvironmentVariable('PICO_HOME', $picoHome, 'User')
            Write-Host "  Saved PICO_HOME=$picoHome for new terminals."
        }
        if ($picoHome) { $env:PICO_HOME = $picoHome }
    }

    # ------------------------------------------------------------------------------------------ 4
    Write-Step 4 'EIS dataset and 3D models'
    $assets = Join-Path $Root 'eis-assets'
    $venvPy = Join-Path $assets '.venv\Scripts\python.exe'
    if (-not (Test-Path $venvPy)) {
        $venvArgs = @($Py | Select-Object -Skip 1) + @('-m', 'venv', (Join-Path $assets '.venv'))
        Invoke-Native $Py[0] $venvArgs 'Creating the Python venv'
    }
    Invoke-Native $venvPy @('-m', 'pip', 'install', '-q', '--disable-pip-version-check', '-r', (Join-Path $assets 'requirements.txt')) 'Installing Python packages'
    Invoke-Native $venvPy @((Join-Path $assets 'build_assets.py')) 'Building the EIS assets'

    # ------------------------------------------------------------------------------------------ 5
    Write-Step 5 'Spatial app project (volumetric template)'
    $Project = Find-SpatialProject
    if ($Project) {
        Write-Host "  Project already exists at $Project"
    } else {
        New-Item -ItemType Directory -Force -Path $App -ErrorAction Stop | Out-Null
        Invoke-Native $pico @('project', 'create', '--sdk-type', 'spatial', '--template', 'volumetric', '--dir', $App,
            '--name', 'ImpedanceAtlas', '--package', 'com.sourishv.impedanceatlas') 'pico-cli project create'
        $Project = Find-SpatialProject
        if (-not $Project) { throw "project create finished, but no settings.gradle(.kts) was found under $App." }
        Write-Host "  Created at $Project"
    }

    # ------------------------------------------------------------------------------------------ 6
    Write-Step 6 'Configure the project for Claude Code'
    $configureJson = Join-Path $Logs 'configure.json'
    & $pico project configure --platform spatial --project $Project --workspace-root $Root --agent-tool $AgentTool --yes --format json |
        Out-File -Encoding utf8 $configureJson
    try {
        $cfg = Get-Content $configureJson -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
        Write-Host "  tool_status: $($cfg.tool_status)"
        foreach ($e in @($cfg.errors)) { if ($e) { Write-Host "  error $($e.code): $($e.message)" -ForegroundColor Yellow } }
        foreach ($a in @($cfg.data.hostActions)) { if ($a) { Write-Host "  TO DO in Claude Code: $($a | ConvertTo-Json -Compress -Depth 5)" -ForegroundColor Yellow } }
    } catch {
        Write-Host "  Could not read $configureJson. Open it for details." -ForegroundColor Yellow
    }

    # ------------------------------------------------------------------------------------------ 7
    if ($SkipEmulator) {
        Write-Step 7 'PICO Emulator: skipped (-SkipEmulator)'
    } else {
        Write-Step 7 'PICO Emulator (free download)'
        & $pico emulator setup 2>&1 | Tee-Object -FilePath (Join-Path $Logs 'emulator-setup.txt')
        try {
            Invoke-Native $pico @('emulator', 'install', '--yes') 'pico-cli emulator install'
            $avds = (& $pico emulator list 2>&1 | Out-String)
            if ($avds -match 'ImpedanceAtlas_Emu') {
                Write-Host '  AVD ImpedanceAtlas_Emu already exists.'
            } else {
                Invoke-Native $pico @('emulator', 'create', '--avd', 'ImpedanceAtlas_Emu', '--yes') 'pico-cli emulator create'
            }
        } catch {
            Write-Host "  $($_.Exception.Message) See setup-logs\emulator-setup.txt for repair guidance." -ForegroundColor Yellow
        }
    }

    # ------------------------------------------------------------------------------------------ 8
    Write-Step 8 'pico-cli doctor'
    $doctorJson = Join-Path $Logs 'doctor.json'
    & $pico doctor --project $Project --workspace-root $Root --agent-tool $AgentTool --platform spatial --format json |
        Out-File -Encoding utf8 $doctorJson
    $doctorExit = $LASTEXITCODE
    $meaning = @{ 0 = 'all checks passed'; 4 = 'usable, with warnings'; 3 = 'errors found' }
    Write-Host "  doctor exit code $doctorExit ($($meaning[$doctorExit]))"
    Write-Host '  Expected on US Windows: managed-tool.* items for pico-aps/auth/release/sgs (store tools, not needed here).' -ForegroundColor DarkGray
    try {
        $doc = Get-Content $doctorJson -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
        foreach ($group in @($doc.data.checks)) {
            foreach ($c in @($group.checks)) {
                if ($c -and $c.status -ne 'ok' -and $c.status -ne 'skip') {
                    Write-Host "  [$($c.status)] $($c.id): $($c.nextAction)" -ForegroundColor Yellow
                }
            }
        }
    } catch {
        Write-Host "  Could not read $doctorJson. Open it for details." -ForegroundColor Yellow
    }
} catch {
    Write-Host ''
    Write-Host "Stopped: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'Fix the cause and run the script again; finished steps are skipped or safely repeated.'
    exit 1
}

Write-Host ''
Write-Host 'Done. Next:' -ForegroundColor Green
Write-Host "  1. Open a NEW terminal (PATH changed), start Claude Code in $Root and approve the PICO MCP servers."
Write-Host '  2. Ask it: "Read CLAUDE.md, run the PICO smoke test on the emulator, then start the Impedance Atlas build."'
Write-Host '  3. If anything above is yellow, paste setup-logs\doctor.json into the chat.'
