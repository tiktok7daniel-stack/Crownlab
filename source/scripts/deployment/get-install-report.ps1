# Inventory only. Does not read settings, secrets, or log bodies.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$InstallRoot)
$ErrorActionPreference='Stop'
function SafePath([string]$Path,[bool]$Directory=$false){
    $f=Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if(!$f -or $f.PSProvider.Name -ne 'FileSystem' -or [bool]$f.PSIsContainer -ne $Directory){return $null}
    for($i=$f;$i;){
        if($i.Attributes -band [IO.FileAttributes]::ReparsePoint){return $null}
        if($i -is [IO.FileInfo]){$i=$i.Directory}else{$i=$i.Parent}
    }
    return $f
}
$root=SafePath $InstallRoot $true
if(!$root){throw 'Invalid installation directory'}
$active=$root.FullName
$pointer=Join-Path $active 'crownlab-current.txt'
$state='Root'
if(Test-Path -LiteralPath $pointer){
    $state='InvalidPointer'
    $p=SafePath $pointer
    if($p -and $p.Length -ge 1 -and $p.Length -le 128){
        $name=(Get-Content -LiteralPath $p.FullName -Raw -Encoding ASCII).Trim()
        if($name -cmatch '^v(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})-[0-9a-f]{16}$'){
            $next=SafePath (Join-Path (Join-Path $active 'versions') $name) $true
            if($next){$active=$next.FullName;$state='Activated'}
        }
    }
}
function Identity([string]$Relative,[long]$Limit){
    if($state -eq 'InvalidPointer'){return @{Status='InvalidPointer'}}
    $f=SafePath (Join-Path $active $Relative)
    if(!$f){return @{Status='MissingOrUnsafe'}}
    if($f.Length -gt $Limit){return @{Status='Oversized'}}
    try{
        $j=Get-Content -LiteralPath $f.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
        $v=[string]$j.version;$c=[string]$j.commit
        if($v -notmatch '^\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]{1,32})?$' -or $c -notmatch '^[0-9a-fA-F]{7,40}$'){return @{Status='InvalidIdentity'}}
        return @{Status='Present';Version=$v;Commit=$c;FullCommit=($c.Length -eq 40)}
    }catch{return @{Status='Malformed'}}
}
function Present($relative){return ($state -ne 'InvalidPointer' -and $null -ne (SafePath (Join-Path $active $relative)))}
$profile=Join-Path ([Environment]::GetFolderPath('UserProfile')) '.CoC_Bot'
[pscustomobject]@{
 Schema=2;Activation=$state;Package=(Identity 'PACKAGE.json' 1MB);Manifest=(Identity 'BUILD-MANIFEST.json' 64MB)
 LauncherPresent=(Present 'Crownlab.exe');RuntimePresent=(Present 'runtime\python\python.exe');WebPresent=(Present 'app\web\dist\index.html')
 UserDataPresent=(Test-Path -LiteralPath $profile -PathType Container)
 UserDataLocation='%USERPROFILE%\.CoC_Bot';Logs='Consult launcher error or CF_STARTUP_STATUS location locally.'
 Notes='Untrusted metadata, not cryptographic proof. No log bodies, settings, usernames or absolute paths exported.'
} | ConvertTo-Json -Depth 5
