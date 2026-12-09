[CmdletBinding()]
param(
    [ValidateSet('phone','native','hog26')][string]$Deck = 'phone',
    [ValidateSet('native','cr-bot')][string]$Engine = 'native',
    [ValidateSet('cpu','cuda')][string]$PolicyDevice = 'cuda',
    [string]$Evidence,
    [ValidateCount(3,3)][string[]]$KataHud,
    [string]$OpeningOcr,
    [ValidateSet(1280,1920,2688)][int]$Resolution = 1280,
    [string]$Device,
    [string]$ScrcpyDirectory = 'C:\AI\scrcpy-4.1\scrcpy-win64-v4.1',
    [string]$Source,
    [string]$Output,
    [double]$Duration = 0,
    [switch]$Console,
    [switch]$SaveImages
)

$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv-yolo\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Project Python is missing. Restore .venv-yolo or run scripts/setup-windows.ps1.'
}

$childArguments = @((Join-Path $PSScriptRoot 'scripts\analyze_readonly.py'), '--profile', $Deck, '--resolution', $Resolution,
    '--engine', $Engine, '--policy-device', $PolicyDevice)
if ($Evidence) { $childArguments += @('--evidence', $Evidence) }
if ($KataHud) { $childArguments += @('--katacr-hud') + $KataHud }
if ($OpeningOcr) { $childArguments += @('--opening-ocr', $OpeningOcr) }
if ($Device) { $childArguments += @('--device', $Device) }
if ($Source) { $childArguments += @('--source', $Source) }
if ($Output) { $childArguments += @('--out', $Output) }
if ($Duration -gt 0) { $childArguments += @('--duration', $Duration.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($SaveImages) { $childArguments += '--save-images' }
if (-not $Console -and -not $Source) { $childArguments += '--gui' }

$originalAdb = $env:ADB
$originalServer = $env:SCRCPY_SERVER_PATH
try {
    if (-not $Source) {
        $scrcpy = Join-Path $ScrcpyDirectory 'scrcpy.exe'
        $env:ADB = Join-Path $ScrcpyDirectory 'adb.exe'
        $env:SCRCPY_SERVER_PATH = Join-Path $ScrcpyDirectory 'scrcpy-server'
        foreach ($file in @($env:ADB, $env:SCRCPY_SERVER_PATH, $scrcpy)) {
            if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing scrcpy 4.1 file: $file" }
        }
        $versionOutput = @(& $scrcpy --version)
        $version = $versionOutput | Select-Object -First 1
        if ($LASTEXITCODE -ne 0 -or $version -notmatch '^scrcpy 4\.1(?:\s|$)') {
            throw "Expected official scrcpy 4.1 in $ScrcpyDirectory. Found $version"
        }
    }
    & $python @childArguments
    if ($LASTEXITCODE -ne 0) { throw "Analysis exited with code $LASTEXITCODE." }
} finally {
    $env:ADB = $originalAdb
    $env:SCRCPY_SERVER_PATH = $originalServer
}
