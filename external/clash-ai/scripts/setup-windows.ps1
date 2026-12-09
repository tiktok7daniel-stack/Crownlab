[CmdletBinding()]
param([switch]$RunTests)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root '.venv-yolo'
$python = Join-Path $venv 'Scripts\python.exe'
$manifest = Join-Path $root 'requirements-windows.txt'

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Executable exited with code $LASTEXITCODE"
    }
}

if (-not (Test-Path -LiteralPath $venv)) {
    $version = Invoke-Checked -Executable 'py' -Arguments @('-3.11', '--version')
    if ($version -ne 'Python 3.11.9') { throw "Expected Python 3.11.9. Found $version" }

    Invoke-Checked -Executable 'py' -Arguments @('-3.11', '-m', 'venv', $venv)
    $packages = Get-Content -LiteralPath $manifest
    $torch = $packages -match '^(torch|torchvision)=='
    $pypi = $packages -notmatch '^(torch|torchvision)=='
    Invoke-Checked -Executable $python -Arguments (
        @('-m', 'pip', 'install', '--no-deps', '--index-url', 'https://download.pytorch.org/whl/cu128') + $torch
    )
    Invoke-Checked -Executable $python -Arguments (
        @('-m', 'pip', 'install', '--no-deps', '--index-url', 'https://pypi.org/simple') + $pypi
    )
}

Invoke-Checked -Executable $python -Arguments @('-m', 'pip', 'check')
Invoke-Checked -Executable $python -Arguments @(
    '-c', 'import av, cv2, lap, torch, ultralytics; print(torch.__version__, torch.cuda.is_available())'
)
if ($RunTests) {
    $testTemp = Join-Path ([System.IO.Path]::GetTempPath()) ('clash-ai-tests-' + [guid]::NewGuid())
    Push-Location $root
    try {
        Invoke-Checked -Executable $python -Arguments @(
            '-m', 'pytest', '-q', '--confcutdir', $root, '--basetemp', $testTemp, 'tests'
        )
    } finally {
        Pop-Location
    }
}
