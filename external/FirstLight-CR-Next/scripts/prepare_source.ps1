$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git is required.' }
    & git submodule update --init --recursive
    if ($LASTEXITCODE -ne 0) { throw 'Upstream source checkout failed.' }
    $expected = '4c82496ad5af49a3c7ea2392f26ff7bac33d9707'
    $actual = (& git -C upstream/firstlight rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0 -or $actual -ne $expected) { throw 'Unexpected upstream revision.' }
    if (-not (Test-Path 'upstream/firstlight/launch_interface.cmd')) { throw 'Original launcher not found.' }
    Write-Host 'Original FirstLight source verified.'
    Write-Host 'Revision:' $actual
    Write-Host 'Follow upstream installation instructions before running the original launcher.'
} finally { Pop-Location }
