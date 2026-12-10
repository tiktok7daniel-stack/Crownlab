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
$meta=Get-Content -LiteralPath (Join-Path $root 'PACKAGE.json') -Raw | ConvertFrom-Json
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
    build_commit=$meta.preview_ui_commit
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
            $prefix=$root.TrimEnd('\','/')+'\'
            if ($proc.Path.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -and $proc.Path.EndsWith('\runtime\python\python.exe',[StringComparison]::OrdinalIgnoreCase)) {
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
    Write-Host 'Verified child readiness. Confirm the UI is visible, then close Crownlab normally.'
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
$report | ConvertTo-Json -Depth 4
# A timeout is NOT TESTED, not a pass. No raw log lines are emitted.
