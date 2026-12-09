param([string]$ProjectRoot = "C:\AI\FirstLight-CR-Next",
      [string]$OriginalRoot = "C:\AI\ClashMaster-main")
$ErrorActionPreference = "Stop"
$stage = $PSScriptRoot
$manifest = Get-Content -LiteralPath (Join-Path $stage "manifest.json") -Raw | ConvertFrom-Json
foreach ($property in $manifest.modules.PSObject.Properties) {
    $entry = $property.Value
    $relative = $entry.path.Replace('/', '\')
    $original = Join-Path $OriginalRoot $relative
    $translated = Join-Path (Join-Path $stage "translated") $relative
    foreach ($item in @(@{File=$original; Hash=$entry.original_sha256}, @{File=$translated; Hash=$entry.translated_sha256})) {
        if (-not (Test-Path -LiteralPath $item.File -PathType Leaf)) { throw "Missing file: $($item.File)" }
        if ((Get-FileHash -LiteralPath $item.File -Algorithm SHA256).Hash.ToLowerInvariant() -ne $item.Hash) {
            throw "Hash mismatch: $($item.File). No original file was changed."
        }
    }
    Write-Host "[VERIFIED] $relative" -ForegroundColor Green
}
$art = Join-Path $OriginalRoot "native_runner\assets\cards"
if (-not (Test-Path -LiteralPath $art -PathType Container)) { throw "Original card artwork not found: $art" }
$images = @(Get-ChildItem -LiteralPath $art -File -Filter "*.png")
if ($images.Count -eq 0) { throw "No original card images found" }
Write-Host "Original card images found: $($images.Count)" -ForegroundColor Green
foreach ($name in @("26000036-1.png","26000050-1.png","26000062-2.png","26000004.png","26000046.png","26000042.png","28000000.png","28000008.png")) {
    if (-not (Test-Path -LiteralPath (Join-Path $art $name) -PathType Leaf)) {
        Write-Warning "Specific image not present: $name (original fallback behavior retained)"
    }
}

# Use exactly the Python configured by the original launcher.
Push-Location -LiteralPath $OriginalRoot
try {
    . (Join-Path $OriginalRoot "native_runner\local_config.ps1")
    $python = Get-LocalSetting "CR_PYTHON"
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw "Original Python not found: $python" }
    $previousPath = $env:PYTHONPATH
    $previousOriginal = $env:FIRSTLIGHT_VISUAL_ORIGINAL
    $previousStage = $env:FIRSTLIGHT_VISUAL_STAGE
    try {
        $env:FIRSTLIGHT_VISUAL_ORIGINAL = $OriginalRoot
        $env:FIRSTLIGHT_VISUAL_STAGE = $stage
        $env:PYTHONPATH = (Join-Path $stage "bootstrap") + $(if ($previousPath) { ";" + $previousPath } else { "" })
        & $python -X utf8 (Join-Path $stage "bootstrap\launch_visual.py") --translation-check
        if ($LASTEXITCODE -ne 0) { throw "Translation verification failed" }
        & $python -X utf8 -c "import importlib.util; from visual_translation import VisualEnglishLoader; s=importlib.util.find_spec('native_runner.native_overlay'); assert s is not None and isinstance(s.loader, VisualEnglishLoader), 'Translation startup hook inactive'; s.loader.get_code(s.name); print('CHILD PROCESS TRANSLATION VERIFIED')"
        if ($LASTEXITCODE -ne 0) { throw "Translation startup hook inactive. Original files remain unchanged." }
    } finally {
        $env:PYTHONPATH = $previousPath
        $env:FIRSTLIGHT_VISUAL_ORIGINAL = $previousOriginal
        $env:FIRSTLIGHT_VISUAL_STAGE = $previousStage
    }
} finally { Pop-Location }

# Save absolute runtime selection for the launcher, without changing either original project.
$settingsPath = Join-Path $stage "local-paths.json"
@{original=$OriginalRoot; python=$python; stage=$stage} | ConvertTo-Json | Set-Content -LiteralPath $settingsPath -Encoding UTF8
$launcher = Join-Path $ProjectRoot "launch-visual-en.cmd"
$cmd = @"
@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$stage\Launch.ps1" %*
exit /b %ERRORLEVEL%
"@
if (Test-Path -LiteralPath $launcher) {
    if ((Get-Content -LiteralPath $launcher -Raw).Trim() -ne $cmd.Trim()) {
        throw "Existing launcher differs; not overwriting: $launcher"
    }
} else {
    Set-Content -LiteralPath $launcher -Value $cmd -Encoding ASCII
}
Write-Host "`n=== VISUAL ENGLISH READY ===" -ForegroundColor Green
Write-Host "Launcher: $launcher"
Write-Host "Original UI source and card images are unchanged."
Write-Host "The previous launch.cmd remains unchanged."
