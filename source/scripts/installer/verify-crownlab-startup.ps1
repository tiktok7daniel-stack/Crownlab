# Interactive local Crownlab startup/exit verifier.
# Run as the ordinary user, with Crownlab closed. The script does not launch or
# terminate any process, install updates, access game data, or alter settings.
param(
    [Parameter(Mandatory=$true)][string]$InstallDir,
    [ValidateRange(30,600)][int]$WaitSeconds=180
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $InstallDir).Path
$exe=Join-Path $root 'Crownlab.exe'
$log=Join-Path $root 'crownlab-update.log'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'Crownlab.exe missing in selected folder.' }
if (Get-Process -Name 'Crownlab' -ErrorAction SilentlyContinue) { throw 'Close all Crownlab windows before testing.' }
function Get-ActivePackage {
    $pointer=Join-Path $root 'crownlab-current.txt'
    $active=$root
    $name=$null
    if (Test-Path -LiteralPath $pointer) {
        $item=Get-Item -LiteralPath $pointer -Force
        if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -gt 128) { throw 'Invalid activation pointer.' }
        $name=(Get-Content -LiteralPath $pointer -Raw).Trim()
        if ($name -cnotmatch '^v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,8}))?-[0-9a-f]{16}$') { throw 'Invalid activation name.' }
        $versions=Join-Path $root 'versions'
        $active=Join-Path $versions $name
        foreach ($p in @($versions,$active)) {
            $dir=Get-Item -LiteralPath $p -Force
            if (!$dir.PSIsContainer -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Invalid activation directory.' }
        }
    }
    $mp=Join-Path $active 'PACKAGE.json'
    $mi=Get-Item -LiteralPath $mp -Force
    if ($mi.PSIsContainer -or ($mi.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $mi.Length -gt 1048576) { throw 'Invalid package metadata.' }
    $m=Get-Content -LiteralPath $mp -Raw | ConvertFrom-Json
    if ($name -and $m.release_tag -cne ($name -replace '-[0-9a-f]{16}$','')) { throw 'Active package version mismatch.' }
    return @{path=$active; name=$name; meta=$m}
}
$activeBefore=Get-ActivePackage
$meta=$activeBefore.meta
$offset=if (Test-Path -LiteralPath $log) { (Get-Item -LiteralPath $log).Length } else { 0 }
$started=Get-Date
function Read-NewLog {
    if (!(Test-Path -LiteralPath $log -PathType Leaf)) { return '' }
    $stream=[IO.File]::Open($log,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
    try {
        if ($stream.Length -lt $offset) { throw 'Log was reset during verification; rerun the test.' }
        if (($stream.Length-$offset) -gt 1048576) { throw 'New log exceeded diagnostic limit.' }
        $null=$stream.Seek($offset,[IO.SeekOrigin]::Begin)
        $reader=[IO.StreamReader]::new($stream,[Text.Encoding]::UTF8)
        try { return $reader.ReadToEnd() } finally { $reader.Dispose() }
    } finally { $stream.Dispose() }
}
$report=[ordered]@{
    timestamp_utc=[DateTime]::UtcNow.ToString('o')
    version=$meta.version
    build_commit=if ($meta.distribution_build -eq 'fresh-source') { $meta.commit } else { $meta.preview_ui_commit }
    active_directory=$activeBefore.name
    visible_ui='NOT TESTED'
    bridge_functions='NOT TESTED'
    launcher_sha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
    actual_startup='NOT TESTED'
    clean_exit='NOT TESTED'
    emulator_checks='NOT TESTED'
    signed_update='NOT TESTED'
}
Write-Host "Open the installed Crownlab normally now. Do not start a match, emulator task or update."
$deadline=(Get-Date).AddSeconds($WaitSeconds)
$childId=$null
while ((Get-Date) -lt $deadline) {
    $fresh=Read-NewLog
    if ($fresh -match 'GUI readiness failed|Supervisor stopped:') { $report.actual_startup='FAIL'; break }
    $matchesFound=[regex]::Matches($fresh,'GUI readiness verified; pid=(\d+)')
    if ($matchesFound.Count -gt 1) { throw 'Multiple startups detected; close Crownlab and rerun.' }
    if ($matchesFound.Count -eq 1) {
        $childId=[int]$matchesFound[0].Groups[1].Value
        $proc=Get-Process -Id $childId -ErrorAction SilentlyContinue
        if ($proc -and $proc.Path -and $proc.StartTime -ge $started.AddSeconds(-2)) {
            $activeNow=Get-ActivePackage
            $expected=Join-Path $activeNow.path 'runtime\python\python.exe'
            if ($activeNow.name -ceq $activeBefore.name -and $proc.Path.Equals($expected,[StringComparison]::OrdinalIgnoreCase)) {
                $report.actual_startup='PASS'
                break
            }
        }
        $report.actual_startup='FAIL'
        break
    }
    Start-Sleep -Milliseconds 500
}
if ($report.actual_startup -eq 'PASS') {
    Write-Host 'Verified child readiness. Check the actual Crownlab window.'
    $visible=Read-Host 'Is Crownlab visible and responsive? Type YES, NO, or SKIP'
    $report.visible_ui=if ($visible -eq 'YES') { 'MANUAL PASS' } elseif ($visible -eq 'NO') { 'FAIL' } else { 'NOT TESTED' }
    Write-Host 'Close Crownlab normally now.'
    $deadline=(Get-Date).AddSeconds($WaitSeconds)
    while ((Get-Date) -lt $deadline) {
        $fresh=Read-NewLog
        if ($fresh -match ('GUI exited; pid='+$childId+'; code=(-?\d+)')) {
            $exitCode=[int]$Matches[1]
            $proc=Get-Process -Id $childId -ErrorAction SilentlyContinue
            $report.clean_exit=if ($exitCode -eq 0 -and !$proc) { 'PASS' } else { 'FAIL' }
            break
        }
        Start-Sleep -Milliseconds 500
    }
}
$activeAfter=Get-ActivePackage
$report.active_directory_after=$activeAfter.name
$report.active_version_after=$activeAfter.meta.version
$report.active_commit_after=if ($activeAfter.meta.distribution_build -eq 'fresh-source') { $activeAfter.meta.commit } else { $activeAfter.meta.preview_ui_commit }
$report.activation_unchanged=($activeAfter.name -ceq $activeBefore.name)
$report | ConvertTo-Json -Depth 4
# A timeout is NOT TESTED, not a pass. No raw log lines are emitted.
