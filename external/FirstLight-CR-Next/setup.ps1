[CmdletBinding()]
param(
    [switch]$SkipDependencies,
    [switch]$CheckModels
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$scripts = Join-Path $root 'scripts'
$upstream = Join-Path $root 'upstream\firstlight'

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Executable failed with exit code $LASTEXITCODE."
    }
}

Push-Location $root
try {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        throw 'Install Python 3.12 with the Windows Python launcher and Tkinter.'
    }
    Invoke-Checked -Executable 'py' -Arguments @('-3.12', '-c', 'import sys, tkinter; assert sys.version_info[:2] == (3, 12)')
    & (Join-Path $scripts 'prepare_source.ps1')
    $venv = Join-Path $upstream '.venv'
    $python = Join-Path $venv 'Scripts\python.exe'
    $pythonw = Join-Path $venv 'Scripts\pythonw.exe'
    if (-not (Test-Path -LiteralPath $venv)) {
        Invoke-Checked -Executable 'py' -Arguments @('-3.12', '-m', 'venv', $venv)
    }
    if (-not (Test-Path -LiteralPath $python) -or -not (Test-Path -LiteralPath $pythonw)) {
        throw 'Existing virtual environment is incomplete; repair it manually.'
    }
    Invoke-Checked -Executable $python -Arguments @('-c', 'import sys, tkinter; assert sys.version_info[:2] == (3, 12)')
    if (-not $SkipDependencies) {
        Invoke-Checked -Executable $python -Arguments @('-m', 'pip', 'install', '-r', (Join-Path $upstream 'requirements.txt'))
    }
    Invoke-Checked -Executable $python -Arguments @('-m', 'pip', 'check')

    $envPath = Join-Path $upstream '.env'
    if (-not (Test-Path -LiteralPath $envPath)) {
        $template = [IO.File]::ReadAllLines((Join-Path $upstream '.env.example'))
        $lines = foreach ($line in $template) {
            if ($line.StartsWith('#') -and $line -match '[\u3400-\u9fff]') { continue }
            if ($line -eq 'CR_PYTHON=') { 'CR_PYTHON="' + $python + '"' }
            elseif ($line -eq 'CR_PYTHONW=') { 'CR_PYTHONW="' + $pythonw + '"' }
            else { $line }
        }
        [IO.File]::WriteAllLines($envPath, [string[]]$lines, [Text.UTF8Encoding]::new($false))
        Write-Host 'Created local .env. Dedicated offline VM settings remain blank.'
    } else {
        Write-Host 'Existing .env preserved. Verify its Python and offline VM settings.'
    }
    Invoke-Checked -Executable $python -Arguments @((Join-Path $scripts 'verify_project.py'), '--check-upstream')
    Invoke-Checked -Executable $python -Arguments @((Join-Path $scripts 'apply_english.py'))
    Invoke-Checked -Executable $python -Arguments @((Join-Path $scripts 'runtime_diagnostics.py'))
    if ($CheckModels) {
        Push-Location $upstream
        try {
            Invoke-Checked -Executable $python -Arguments @('tools/check_install.py')
        } finally { Pop-Location }
    }
    Write-Host 'Desktop preparation finished. No emulator or game was modified.'
    Write-Host 'Review diagnostics and configure the dedicated offline environment before using launch.cmd.'
} finally { Pop-Location }
