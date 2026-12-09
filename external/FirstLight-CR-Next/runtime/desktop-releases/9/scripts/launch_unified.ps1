# Open the English visual controller, the installed official app, or both.
[CmdletBinding(DefaultParameterSetName = 'Combined')]
param(
    [string]$AdbPath,
    [string]$MumuLauncher,
    [Parameter(ParameterSetName = 'GameOnly')][switch]$ScreenCheck,
    [string]$Serial = '127.0.0.1:16416',
    [Parameter(Mandatory, ParameterSetName = 'VisualOnly')][switch]$VisualOnly,
    [Parameter(Mandatory, ParameterSetName = 'GameOnly')][switch]$GameOnly
)
$ErrorActionPreference = 'Stop'
$root = if ($env:FIRSTLIGHT_PROJECT_ROOT) {
    (Resolve-Path -LiteralPath $env:FIRSTLIGHT_PROJECT_ROOT).Path
} else {
    Split-Path -Parent $PSScriptRoot
}
$controller = Join-Path $PSScriptRoot 'visual_policy_controller.py'
$runner = Join-Path $PSScriptRoot 'prepare_selected_policy.py'
$settingsPath = Join-Path $root 'ui\visual-english\local-paths.json'
if (-not $GameOnly) {
    foreach ($file in @($controller, $runner, $settingsPath)) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
            throw "Required local file not found: $file"
        }
    }
    $settings = Get-Content -LiteralPath $settingsPath -Raw | ConvertFrom-Json
    $python = $settings.python
    if (-not $python -or -not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw 'Original visual Python environment not found.'
    }
}

function Invoke-GameAdb {
    # ADB reports daemon startup on stderr even when the command succeeds.
    $ErrorActionPreference = 'Continue'
    $lines = @(& $AdbPath @args 2>&1 | ForEach-Object { $_.ToString() })
    [PSCustomObject]@{ ExitCode = $LASTEXITCODE; Lines = $lines }
}

function Get-OnlineAndroidDevices {
    $result = Invoke-GameAdb devices
    if ($result.ExitCode -ne 0) { throw "ADB device discovery failed: $($result.Lines -join ' ')" }
    foreach ($line in $result.Lines) {
        if ($line -match '^(\S+)\s+device\s*$') { $Matches[1] }
    }
}

if (-not $VisualOnly) {
    $mumuRoots = @(Join-Path $env:ProgramFiles 'Netease\MuMuPlayer-12.0')
    if (${env:ProgramFiles(x86)}) {
        $mumuRoots += Join-Path ${env:ProgramFiles(x86)} 'Netease\MuMuPlayer-12.0'
    }
    $mumu = $env:CR_MUMU_EXE
    if ($MumuLauncher) {
        $MumuLauncher = (Resolve-Path -LiteralPath $MumuLauncher).Path
        $mumu = $MumuLauncher
        if ([IO.Path]::GetExtension($MumuLauncher) -eq '.lnk') {
            $shell = New-Object -ComObject WScript.Shell
            $mumu = $shell.CreateShortcut($MumuLauncher).TargetPath
        }
        if ([IO.Path]::GetFileName($mumu) -notin @('MuMuPlayer.exe', 'MuMuPlayer-12.0.exe', 'MuMuNxMain.exe') -or
            -not (Test-Path -LiteralPath $mumu -PathType Leaf)) {
            throw 'The linked shortcut does not point to an existing MuMu Player executable. Choose the installed MuMu Player again.'
        }
    }
    if (-not $mumu) {
        $mumu = Get-Process -Name MuMuPlayer -ErrorAction SilentlyContinue |
            ForEach-Object { $_.Path } | Where-Object { $_ } | Select-Object -First 1
    }
    if (-not $mumu) {
        $mumu = $mumuRoots | ForEach-Object { Join-Path $_ 'shell\MuMuPlayer.exe' } |
            Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    }
    if (-not $AdbPath) { $AdbPath = $env:CR_ADB }
    if (-not $AdbPath) {
        $adbCandidates = @()
        if ($mumu) { $adbCandidates += Join-Path (Split-Path -Parent $mumu) 'adb.exe' }
        $adbCandidates += foreach ($install in $mumuRoots) {
            Join-Path $install 'shell\adb.exe'
            Join-Path $install 'adb\adb.exe'
        }
        $adbCandidates += "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
        $AdbPath = $adbCandidates | Where-Object {
            Test-Path -LiteralPath $_ -PathType Leaf
        } | Select-Object -First 1
        if (-not $AdbPath) {
            $cmd = Get-Command adb.exe -CommandType Application -ErrorAction SilentlyContinue
            if ($cmd) { $AdbPath = $cmd.Source }
        }
    }
    if (-not $AdbPath -or -not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
        throw 'ADB not found. Set CR_ADB to the full path of your existing adb.exe.'
    }

    $managerCandidates = @($env:CR_MUMU_MANAGER)
    if ($mumu) { $managerCandidates += Join-Path (Split-Path -Parent $mumu) 'MuMuManager.exe' }
    $managerCandidates += $mumuRoots | ForEach-Object { Join-Path $_ 'shell\MuMuManager.exe' }
    $manager = $managerCandidates | Where-Object {
        $_ -and (Test-Path -LiteralPath $_ -PathType Leaf)
    } | Select-Object -First 1
    $vmIndex = if ($env:CR_MUMU_VM_INDEX) { $env:CR_MUMU_VM_INDEX } else { '0' }
    if ($vmIndex -notmatch '^[0-9]+$') { throw 'CR_MUMU_VM_INDEX must be the MuMu instance number.' }

    $package = 'com.supercell.clashroyale'
    $allowDiscovery = -not $PSBoundParameters.ContainsKey('Serial')
    $localEndpoint = $Serial -match '^(127[.]0[.]0[.]1|localhost):[0-9]+$'
    $deadline = (Get-Date).AddSeconds(65)
    $launchAttempted = $false
    do {
        $online = @(Get-OnlineAndroidDevices)
        if ($online -contains $Serial) { break }
        if ($allowDiscovery) {
            $matching = @(foreach ($device in $online) {
                if ($device -match '^(emulator-[0-9]+|(127[.]0[.]0[.]1|localhost):[0-9]+)$') {
                    $probe = Invoke-GameAdb -s $device shell pm path $package
                    if ($probe.ExitCode -eq 0 -and ($probe.Lines -match '^package:')) { $device }
                }
            })
            if ($matching.Count -gt 1) {
                throw "Multiple local emulators have Clash Royale. Set FIRSTLIGHT_GAME_SERIAL to the intended ADB serial."
            }
            if ($matching.Count -eq 1) { $Serial = $matching[0]; break }
        }
        if (-not $localEndpoint) { break }
        if (-not $launchAttempted -and $mumu -and (Test-Path -LiteralPath $mumu -PathType Leaf)) {
            $launchAttempted = $true
            $processName = [IO.Path]::GetFileNameWithoutExtension($mumu)
            if (-not (Get-Process -Name $processName -ErrorAction SilentlyContinue)) {
                $startTarget = if ($MumuLauncher) { $MumuLauncher } else { $mumu }
                Start-Process -FilePath $startTarget
            }
        }
        if ($allowDiscovery -and $manager) {
            $info = & {
                $ErrorActionPreference = 'Continue'
                $payload = & $manager info --vmindex $vmIndex 2>$null
                if ($LASTEXITCODE -eq 0 -and $payload) {
                    ($payload -join "`n") | ConvertFrom-Json -ErrorAction SilentlyContinue
                }
            }
            if ($info.adb_host_ip -in @('127.0.0.1', 'localhost') -and
                "$($info.adb_port)" -match '^[0-9]{1,5}$' -and
                [int]$info.adb_port -ge 1 -and [int]$info.adb_port -le 65535) {
                $Serial = "$($info.adb_host_ip):$($info.adb_port)"
            }
        }
        $connection = Invoke-GameAdb connect $Serial
        if (-not $mumu -and -not $manager -and -not (@(Get-OnlineAndroidDevices) -contains $Serial)) { break }
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $deadline)
    if (@(Get-OnlineAndroidDevices) -notcontains $Serial) {
        throw "MuMu ADB device $Serial is unavailable. Open the MuMu instance with Clash Royale and retry. $($connection.Lines -join ' ')"
    }
    $paths = Invoke-GameAdb -s $Serial shell pm path $package
    if ($paths.ExitCode -ne 0 -or -not ($paths.Lines -match '^package:')) {
        throw "Official Clash Royale is not installed on Android device $Serial."
    }
    if ($ScreenCheck) {
        # Read stdout as bytes to avoid PowerShell 5.1 text transcoding the PNG.
        $capture = New-Object System.Diagnostics.Process
        $capture.StartInfo.FileName = $AdbPath
        if ($Serial -notmatch '^(emulator-[0-9]+|(127[.]0[.]0[.]1|localhost):[0-9]+)$') {
            throw 'The screen check requires a local emulator serial.'
        }
        $capture.StartInfo.Arguments = "-s $Serial exec-out screencap -p"
        $capture.StartInfo.UseShellExecute = $false
        $capture.StartInfo.RedirectStandardOutput = $true
        $capture.StartInfo.CreateNoWindow = $true
        $buffer = New-Object IO.MemoryStream
        try {
            [void]$capture.Start()
            $copy = $capture.StandardOutput.BaseStream.CopyToAsync($buffer)
            if (-not $capture.WaitForExit(12000) -or -not $copy.Wait(2000)) {
                if (-not $capture.HasExited) { $capture.Kill() }
                throw 'MuMu screen capture timed out.'
            }
            $png = $buffer.ToArray()
            if ($capture.ExitCode -ne 0 -or $png.Length -lt 33 -or
                [BitConverter]::ToString($png, 0, 8) -ne '89-50-4E-47-0D-0A-1A-0A' -or
                [Text.Encoding]::ASCII.GetString($png, 12, 4) -ne 'IHDR' -or
                [Text.Encoding]::ASCII.GetString($png, $png.Length - 8, 4) -ne 'IEND') {
                throw 'MuMu returned an incomplete or invalid screen image.'
            }
            $width = [Net.IPAddress]::NetworkToHostOrder([BitConverter]::ToInt32($png, 16))
            $height = [Net.IPAddress]::NetworkToHostOrder([BitConverter]::ToInt32($png, 20))
            if ($width -le 0 -or $height -le 0) { throw 'MuMu returned invalid screen dimensions.' }
            Write-Output "LIVE SCREEN CHECK OK - ${width}x${height} from $Serial"
        } finally {
            $capture.Dispose()
            $buffer.Dispose()
        }
        return
    }
    $resolved = Invoke-GameAdb -s $Serial shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER $package
    if ($resolved.ExitCode -ne 0) { throw "Could not resolve the launcher activity: $($resolved.Lines -join ' ')" }
    $activity = $resolved.Lines | Where-Object {
        $_.Trim() -match '^com\.supercell\.clashroyale/[A-Za-z0-9_.$]+$'
    } | Select-Object -Last 1
    if (-not $activity) { throw 'No official launcher activity found.' }
    $result = Invoke-GameAdb -s $Serial shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n $activity.Trim()
    $result.Lines | Write-Host
    if ($result.ExitCode -ne 0 -or ($result.Lines -match '(?i)error:|exception|status:\s*timeout')) {
        throw "Android app launch failed: $($result.Lines -join ' ')"
    }
    Write-Host 'Official app launch requested successfully.' -ForegroundColor Green
}
if ($GameOnly) { return }

if ($PSBoundParameters.ContainsKey('AdbPath')) { $env:CR_ADB = $AdbPath }
if ($PSBoundParameters.ContainsKey('Serial')) { $env:FIRSTLIGHT_GAME_SERIAL = $Serial }
Write-Host 'Opening original visual English interface with F9/F10 local policy controls.'
Push-Location $root
try {
    & $python -X utf8 $controller
    if ($LASTEXITCODE -ne 0) { throw "Visual controller failed: $LASTEXITCODE" }
} finally { Pop-Location }
