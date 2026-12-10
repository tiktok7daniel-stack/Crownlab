# Safe support inventory: does not read settings, credentials or log bodies.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$InstallRoot)
$ErrorActionPreference='Stop'
$root=Get-Item -LiteralPath $InstallRoot
if(!$root.PSIsContainer -or ($root.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Supply a regular installation directory'}
$package=Join-Path $root.FullName 'PACKAGE.json'
$manifest=Join-Path $root.FullName 'BUILD-MANIFEST.json'
function Present($relative){Test-Path -LiteralPath (Join-Path $root.FullName $relative) -PathType Leaf}
function SafeIdentity($path){
    if(!(Test-Path -LiteralPath $path -PathType Leaf)){return $null}
    $f=Get-Item -LiteralPath $path
    if(($f.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $f.Length -gt 64MB){return $null}
    $j=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    $v=[string]$j.version;$c=[string]$j.commit
    if($v -notmatch '^\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]{1,32})?$'){$v='unknown'}
    if($c -notmatch '^[0-9a-fA-F]{7,40}$'){$c='unknown'}
    [pscustomobject]@{Version=$v;Commit=$c}
}
$profile=Join-Path ([Environment]::GetFolderPath('UserProfile')) '.CoC_Bot'
[pscustomobject]@{
    Schema=1; Package=(SafeIdentity $package); Manifest=(SafeIdentity $manifest)
    LauncherPresent=(Present 'Crownlab.exe')
    RuntimePresent=(Present 'runtime\python\python.exe')
    WebPresent=(Present 'app\web\dist\index.html')
    UserDataPresent=(Test-Path -LiteralPath $profile -PathType Container)
    UserDataLocation='%USERPROFILE%\.CoC_Bot'
    Logs='Consult launcher error or CF_STARTUP_STATUS location locally; actual log path not inferred.'
    Notes='Metadata is not cryptographic proof. No environment dump, paths containing user names, settings or log bodies exported.'
} | ConvertTo-Json -Depth 4
