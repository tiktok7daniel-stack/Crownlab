# Preview by default. Local-only copy of owner-selected settings; never export contents.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param([Parameter(Mandatory)][string[]]$RelativeFile,[Parameter(Mandatory)][string]$Destination,[switch]$Execute)
$ErrorActionPreference='Stop'
function NoLink([string]$Path) {
    $item=Get-Item -LiteralPath $Path -Force
    if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Reparse points are not allowed'}
    $item
}
$root=Join-Path ([Environment]::GetFolderPath('UserProfile')) '.CoC_Bot'
$null=NoLink $root
$dst=[IO.Path]::GetFullPath($Destination)
if($dst -notmatch '^[A-Za-z]:\\' -or $dst.StartsWith($root+'\',[StringComparison]::OrdinalIgnoreCase) -or $dst.Equals($root,[StringComparison]::OrdinalIgnoreCase)){throw 'Choose a new local directory outside the data tree'}
$drive=New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($dst))
if($drive.DriveType -ne [IO.DriveType]::Fixed){throw 'Destination must be on a local fixed drive'}
if(Test-Path -LiteralPath $dst){throw 'Destination already exists; no overwrite'}
$parent=Split-Path -Parent $dst
if(!(Test-Path -LiteralPath $parent -PathType Container)){throw 'Create and secure the parent directory yourself first'}
for($d=$parent;$d;$d=Split-Path -Parent $d){
    $null=NoLink $d
    if($d -eq [IO.Path]::GetPathRoot($d)){break}
}
$entries=@()
$seen=@{}
foreach($name in $RelativeFile){
    if($name -notmatch '^(?:crownlab_window\.json|settings[/\\][A-Za-z0-9_-]+\.json)$'){throw 'Only explicitly selected settings JSON or crownlab_window.json accepted'}
    $rel=$name -replace '/','\'
    if($seen.ContainsKey($rel)){throw 'Duplicate selection'}
    $seen[$rel]=$true
    if($rel.StartsWith('settings\')){$null=NoLink (Join-Path $root 'settings')}
    $src=NoLink (Join-Path $root $rel)
    if($src.PSIsContainer){throw 'Expected regular file'}
    $entries+=@([pscustomobject]@{Source=$src.FullName;Relative=$rel;Bytes=$src.Length})
}
$total=($entries | Measure-Object Bytes -Sum).Sum
if(!$Execute){[pscustomobject]@{Mode='Preview';Files=$entries.Count;Bytes=$total;Written=$false};return}
if(!$PSCmdlet.ShouldProcess('new private local backup directory','Copy selected settings (may contain sensitive values; no upload)')){return}
# The owner must pre-secure the parent ACL; this script does not change Windows permissions.
$null=New-Item -ItemType Directory -Path $dst -ErrorAction Stop
foreach($e in $entries){
    $src=NoLink $e.Source
    $target=Join-Path $dst $e.Relative
    $tp=Split-Path -Parent $target
    if(!(Test-Path -LiteralPath $tp)){ $null=New-Item -ItemType Directory -Path $tp -ErrorAction Stop }
    $null=NoLink $tp
    [IO.File]::Copy($src.FullName,$target,$false)
    if((Get-FileHash -LiteralPath $src.FullName -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash){throw 'Backup mismatch; preserve partial backup for owner review'}
}
[pscustomobject]@{Mode='LocalBackup';Files=$entries.Count;Bytes=$total;Written=$true;HashVerified=$true}
