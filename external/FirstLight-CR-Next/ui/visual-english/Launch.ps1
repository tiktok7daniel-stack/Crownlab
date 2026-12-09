param([Parameter(ValueFromRemainingArguments=$true)][string[]]$InterfaceArguments)
$ErrorActionPreference = "Stop"
$settings = Get-Content -LiteralPath (Join-Path $PSScriptRoot "local-paths.json") -Raw | ConvertFrom-Json
$env:FIRSTLIGHT_VISUAL_ORIGINAL = $settings.original
$env:FIRSTLIGHT_VISUAL_STAGE = $PSScriptRoot
$env:PYTHONPATH = (Join-Path $PSScriptRoot "bootstrap") + $(if ($env:PYTHONPATH) { ";" + $env:PYTHONPATH } else { "" })
Set-Location -LiteralPath $settings.original
& $settings.python -X utf8 (Join-Path $PSScriptRoot "bootstrap\launch_visual.py") @InterfaceArguments
exit $LASTEXITCODE
