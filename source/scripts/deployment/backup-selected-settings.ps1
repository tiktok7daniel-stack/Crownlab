# Default preview. Local-only settings copy; may contain private credentials.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param([Parameter(Mandatory)][string[]]$RelativeFile,[Parameter(Mandatory)][string]$Destination,[string]$DataRoot=(Join-Path ([Environment]::GetFolderPath('UserProfile')) '.CoC_Bot'),[switch]$Execute)
$ErrorActionPreference='Stop'
function NoLink([string]$Path){
    $f=Get-Item -LiteralPath $Path -Force
    if($f.PSProvider.Name -ne 'FileSystem'){throw 'FileSystem only'}
    for($i=$f;$i;){
        if($i.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Reparse points are not allowed'}
        if($i -is [IO.FileInfo]){$i=$i.Directory}else{$i=$i.Parent}
    }
    return $f
}
function PrivateAcl([string]$Path){
    $acl=Get-Acl -LiteralPath $Path
    $me=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $allowed=@($me,'S-1-5-18','S-1-5-32-544')
    $owner=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value
    if($owner -notin $allowed){throw 'Untrusted destination owner'}
    foreach($a in $acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])){
        if($a.AccessControlType -eq 'Allow' -and $a.IdentityReference.Value -notin $allowed){throw 'Destination ACL grants access to another principal'}
    }
}
$root=NoLink $DataRoot
if(!$root.PSIsContainer){throw 'DataRoot must be a directory'}
$dst=[IO.Path]::GetFullPath($Destination)
if($dst -notmatch '^[A-Za-z]:\\' -or $dst.StartsWith($root.FullName.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase) -or $dst.Equals($root.FullName,[StringComparison]::OrdinalIgnoreCase)){throw 'Choose a new local directory outside data tree'}
$drive=New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($dst))
if($drive.DriveType -ne [IO.DriveType]::Fixed){throw 'Local fixed drive required'}
if(Test-Path -LiteralPath $dst){throw 'Destination exists; no overwrite'}
$parent=NoLink (Split-Path -Parent $dst)
if(!$parent.PSIsContainer){throw 'Destination parent must exist'}
$entries=@();$seen=@{}
foreach($name in $RelativeFile){
    if($name -cnotmatch '^(?:app_settings\.json|crownlab_window\.json|royale_decks\.json|settings[/\\][\p{L}\p{N}_-]+\.json)$'){throw 'Only selected global/window/account/deck JSON allowed'}
    $rel=$name -replace '/','\'
    if($seen.ContainsKey($rel)){throw 'Duplicate selection'}
    $seen[$rel]=$true
    $src=NoLink (Join-Path $root.FullName $rel)
    if($src.PSIsContainer){throw 'Expected regular file'}
    $entries+=@([pscustomobject]@{Source=$src.FullName;Relative=$rel;Bytes=$src.Length})
}
$total=($entries|Measure-Object Bytes -Sum).Sum
if(!$Execute){[pscustomobject]@{Mode='Preview';Files=$entries.Count;Bytes=$total;Written=$false};return}
PrivateAcl $parent.FullName
if(!$PSCmdlet.ShouldProcess('new private local backup directory','Copy selected private settings; no upload')){return}
$null=NoLink $parent.FullName
$null=New-Item -ItemType Directory -Path $dst -ErrorAction Stop
PrivateAcl $dst
foreach($e in $entries){
    $src=NoLink $e.Source
    $target=Join-Path $dst $e.Relative
    $tp=Split-Path -Parent $target
    if(!(Test-Path -LiteralPath $tp)){$null=New-Item -ItemType Directory -Path $tp -ErrorAction Stop}
    $null=NoLink $tp
    PrivateAcl $tp
    $inStream=[IO.File]::Open($src.FullName,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    try{
        $outStream=[IO.File]::Open($target,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try{$inStream.CopyTo($outStream)}finally{$outStream.Dispose()}
        $inStream.Position=0
        $sha=[Security.Cryptography.SHA256]::Create()
        try{$expected=[BitConverter]::ToString($sha.ComputeHash($inStream)).Replace('-','')}finally{$sha.Dispose()}
        if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $expected){throw 'Backup mismatch; preserve partial backup for review'}
    }finally{$inStream.Dispose()}
}
[pscustomobject]@{Mode='LocalBackup';Files=$entries.Count;Bytes=$total;Written=$true;HashVerified=$true}
