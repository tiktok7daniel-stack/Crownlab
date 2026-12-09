# Open the installed official app and the existing English visual interface.
# No install, root, game input, matchmaking, or changes to the original runner.
[CmdletBinding()]
param(
    [string]$AdbPath,
    [string]$Serial
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$ui = Join-Path $root 'launch-visual-en.cmd'
if (-not (Test-Path -LiteralPath $ui -PathType Leaf)) {
    throw "Existing English visual launcher not found: $ui"
}

if (-not $AdbPath) {
    $cmd = Get-Command adb.exe -ErrorAction SilentlyContinue
    if ($cmd) { $AdbPath = $cmd.Source }
}
if (-not $AdbPath -and $env:CR_ADB) {
    $AdbPath = $env:CR_ADB
}
if (-not $AdbPath) {
    $candidates = @(
        'C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe',
        'C:\Program Files\Netease\MuMuPlayer-12.0\adb\adb.exe',
        "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
    )
    $AdbPath = $candidates | Where-Object {
        Test-Path -LiteralPath $_ -PathType Leaf
    } | Select-Object -First 1
}
if (-not $AdbPath -or -not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
    throw 'ADB not found. Supply -AdbPath with the full path to your existing adb.exe.'
}
$devices = & $AdbPath devices
if ($LASTEXITCODE -ne 0) { throw 'ADB device discovery failed.' }
$online = @($devices | ForEach-Object {
    if ($_ -match '^(\S+)\s+device\s*$') { $Matches[1] }
})
if ($Serial) {
    if ($online -notcontains $Serial) { throw 'Requested device is not connected and authorized.' }
} else {
    if ($online.Count -ne 1) {
        throw 'Connect exactly one authorized Android device or emulator, or specify -Serial.'
    }
    $Serial = $online[0]
}
$package = 'com.supercell.clashroyale'
$paths = & $AdbPath -s $Serial shell pm path $package
if ($LASTEXITCODE -ne 0 -or -not ($paths -match '^package:')) {
    throw 'Official Clash Royale is not installed on the selected device.'
}
$resolved = & $AdbPath -s $Serial shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER $package
if ($LASTEXITCODE -ne 0) { throw 'Could not resolve the launcher activity.' }
$activity = $resolved | Where-Object {
    $_.Trim() -match '^com\.supercell\.clashroyale/[A-Za-z0-9_.$]+$'
} | Select-Object -Last 1
if (-not $activity) { throw 'No official launcher activity found.' }
$result = & $AdbPath -s $Serial shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n $activity.Trim()
$result | Write-Host
if ($LASTEXITCODE -ne 0 -or ($result -match '(?i)error:|exception|status:\s*timeout')) {
    throw 'Android app launch failed.'
}
Write-Host 'Official app launch requested successfully.' -ForegroundColor Green
Write-Host 'Opening original visual English interface. Its existing battle controls remain offline-only.'
Push-Location $root
try {
    & $ui
    if ($LASTEXITCODE -ne 0) { throw "Visual launcher failed: $LASTEXITCODE" }
} finally { Pop-Location }
