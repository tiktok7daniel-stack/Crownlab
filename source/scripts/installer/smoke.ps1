# Windows-only test with a disposable synthetic payload. Never starts the game or Crownlab.
$ErrorActionPreference = 'Stop'
$root = Join-Path ([IO.Path]::GetTempPath()) ("crownlab-installer-smoke-" + [Guid]::NewGuid().ToString('N'))
$stage = Join-Path $root 'stage'
$out = Join-Path $root 'output'
$dest = Join-Path $root 'installed'
$iss = (Resolve-Path (Join-Path $PSScriptRoot 'Crownlab.iss')).Path
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($compiler) {
    $iscc = $compiler.Source
} else {
    $iscc = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Inno Setup 6\ISCC.exe'
    if (!(Test-Path -LiteralPath $iscc -PathType Leaf)) {
        $iscc = Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'
    }
}
if (!(Test-Path -LiteralPath $iscc -PathType Leaf)) { throw 'Inno Setup 6 compiler not available' }

$files = @{
    'Crownlab.exe' = 'synthetic executable placeholder - do not launch'
    'PACKAGE.json' = '{"name":"Crownlab","version":"0.0.1","fixture":true}'
    'app\src\main.py' = '# synthetic fixture only'
    'app\web\dist\index.html' = '<html>fixture</html>'
    'runtime\python\pythonw.exe' = 'synthetic runtime placeholder'
    'LICENSES\fixture.txt' = 'Synthetic smoke-test data only'
}
foreach ($relative in $files.Keys) {
    $path = Join-Path $stage $relative
    New-Item -ItemType Directory -Force (Split-Path -Parent $path) | Out-Null
    [IO.File]::WriteAllText($path, $files[$relative])
}
New-Item -ItemType Directory -Force $out | Out-Null
$shortcutName = "Crownlab Smoke " + [Guid]::NewGuid().ToString('N')
& $iscc "/DStageDir=$stage" "/DOutputDir=$out" "/DPackageVersion=0.0.1" "/DPackageId=Crownlab.InstallerSmoke" "/DShortcutName=$shortcutName" $iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed: $LASTEXITCODE" }
$setup = Join-Path $out 'Crownlab-Setup.exe'
if (!(Test-Path -LiteralPath $setup -PathType Leaf)) { throw 'Installer is missing' }
$pe = [IO.File]::ReadAllBytes($setup)
if ($pe.Length -lt 2 -or $pe[0] -ne 77 -or $pe[1] -ne 90) { throw 'Installer is not a Windows PE' }
$args = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', ('/DIR="' + $dest + '"'), ('/LOG="' + (Join-Path $root 'install.log') + '"'))
$proc = Start-Process -FilePath $setup -ArgumentList $args -PassThru -Wait
if ($proc.ExitCode -ne 0) { throw "Fixture installation failed: $($proc.ExitCode)" }
foreach ($relative in $files.Keys) {
    $path = Join-Path $dest $relative
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing installed file: $relative" }
    if ([IO.File]::ReadAllText($path) -cne $files[$relative]) { throw "Changed fixture: $relative" }
}
# Inspect the actual desktop and Start Menu links, without launching a fixture.
$desktop = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) "$shortcutName.lnk"
$startMenu = Join-Path ([Environment]::GetFolderPath('Programs')) "$shortcutName.lnk"
try {
    $shell = New-Object -ComObject WScript.Shell
    foreach ($path in @($desktop, $startMenu)) {
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Shortcut missing: $path" }
        $link = $shell.CreateShortcut($path)
        $expected = Join-Path $dest 'Crownlab.exe'
        if ($link.TargetPath -ine $expected -or $link.WorkingDirectory -ine $dest) { throw "Incorrect shortcut target: $path" }
        if ($link.IconLocation -ine "$expected,0") { throw "Incorrect shortcut icon: $path" }
    }
} finally {
    Remove-Item -LiteralPath $desktop, $startMenu -Force -ErrorAction SilentlyContinue
}
# A second attempt must not overwrite an existing installation or unrelated data.
$sentinel = Join-Path $dest 'local-user-data.txt'
[IO.File]::WriteAllText($sentinel, 'preserve')
$launcher = Join-Path $dest 'Crownlab.exe'
[IO.File]::WriteAllText($launcher, 'existing launcher')
$args[-1] = '/LOG="' + (Join-Path $root 'blocked.log') + '"'
$proc = Start-Process -FilePath $setup -ArgumentList $args -PassThru -Wait
if ($proc.ExitCode -eq 0) { throw 'Installer unexpectedly accepted a non-empty destination' }
if ([IO.File]::ReadAllText($sentinel) -cne 'preserve' -or [IO.File]::ReadAllText($launcher) -cne 'existing launcher') {
    throw 'Existing installation or user data was modified'
}
Write-Host 'PASS: installer compilation, synthetic installation, file verification and overwrite refusal.'
Write-Host 'Fixture only; do not publish or run the placeholder executable. Real runtime and update are not tested.'

# Update staging must install into a fresh side-by-side directory without shortcuts or uninstaller.
$side = Join-Path $root 'side-by-side'
$stageArgs = @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/CROWNLABSTAGE=1',('/DIR="' + $side + '"'))
$proc = Start-Process -FilePath $setup -ArgumentList $stageArgs -PassThru -Wait
if ($proc.ExitCode -ne 0) { throw "Stage-only installation failed: $($proc.ExitCode)" }
foreach ($relative in $files.Keys) {
    $path = Join-Path $side $relative
    if (!(Test-Path -LiteralPath $path -PathType Leaf) -or [IO.File]::ReadAllText($path) -cne $files[$relative]) {
        throw "Stage-only payload mismatch: $relative"
    }
}
if ((Test-Path -LiteralPath $desktop) -or (Test-Path -LiteralPath $startMenu) -or @(Get-ChildItem -LiteralPath $side -Filter 'unins*').Count) {
    throw 'Stage-only install changed shortcuts or generated uninstall files'
}
if ([IO.File]::ReadAllText($sentinel) -cne 'preserve' -or [IO.File]::ReadAllText($launcher) -cne 'existing launcher') {
    throw 'Stage-only install damaged the old package'
}
Write-Host 'PASS: stage-only install preserved the existing package and created no shortcuts or uninstaller.'
