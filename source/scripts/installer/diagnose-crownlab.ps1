# Crownlab local read-only diagnostic. Run from PowerShell as a normal user.
param([Parameter(Mandatory=$true)][string]$InstallDir)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $InstallDir).Path
if (!(Test-Path -LiteralPath (Join-Path $root 'Crownlab.exe') -PathType Leaf)) { throw 'Select the Crownlab installation directory.' }
$checks = [ordered]@{}
foreach ($relative in @('Crownlab.exe','PACKAGE.json','app/src/main.py','app/src/gui.py','app/src/launch.py','app/src/startup_status.py','app/src/royale/update_supervisor.py','app/src/royale/mumu_setup_service.py','app/web/dist/index.html','runtime/python/python.exe','runtime/python/pythonw.exe')) {
    $file = Join-Path $root $relative
    $checks[$relative] = if (Test-Path -LiteralPath $file -PathType Leaf) { 'present' } else { 'missing' }
}
$meta = $null
try { $meta = Get-Content -LiteralPath (Join-Path $root 'PACKAGE.json') -Raw | ConvertFrom-Json } catch {}
$logs = [ordered]@{}
foreach ($name in @('crownlab-update.log','crownlab-supervisor-console.log','crownlab-child-console.log','crownlab-start.log')) {
    $path = Join-Path $root $name
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $item = Get-Item -LiteralPath $path
        $logs[$name] = [ordered]@{ present=$true; bytes=$item.Length; last_write_utc=$item.LastWriteTimeUtc.ToString('o') }
    } else { $logs[$name] = @{present=$false} }
}
$report = [ordered]@{
    timestamp_utc = [DateTime]::UtcNow.ToString('o')
    windows_version = [Environment]::OSVersion.Version.ToString()
    package_version = $meta.version
    package_release = $meta.release_tag
    build_commit = $meta.preview_ui_commit
    auto_apply = $meta.auto_apply
    required_files = $checks
    log_metadata = $logs
    launcher_sha256 = (Get-FileHash -LiteralPath (Join-Path $root 'Crownlab.exe') -Algorithm SHA256).Hash
    note = 'Read-only inventory. No program launch, account data, log contents, credentials, game access or configuration changes. Not a runtime readiness test.'
}
$report | ConvertTo-Json -Depth 6
