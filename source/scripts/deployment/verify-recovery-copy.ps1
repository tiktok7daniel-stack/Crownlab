# Verify selected backup/restored copy against independent trusted hashes; no restore or modification.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$CopyRoot,
      [Parameter(Mandatory)][string]$ExpectedHashManifest,
      [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedManifestSha256)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'deployment-common.ps1')
$root=(Get-DeploymentItem $CopyRoot $true).FullName
$mf=Get-DeploymentItem $ExpectedHashManifest
if($mf.FullName.StartsWith($root.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Expected manifest must be outside copy root'}
if((Get-FileHash -LiteralPath $mf.FullName -Algorithm SHA256).Hash -ne $ExpectedManifestSha256){throw 'Expected hash manifest SHA-256 mismatch'}
$m=Read-DeploymentJson $mf.FullName 1048576
if($m.schema -ne 1 -or $m.files -isnot [array] -or $m.files.Count -lt 1 -or $m.files.Count -gt 100){throw 'Expected manifest inventory invalid'}
$seen=@{}
foreach($row in $m.files){
    if($row.path -isnot [string] -or $row.path -cnotmatch '^(?:app_settings\.json|crownlab_window\.json|royale_decks\.json|settings[/\\][\p{L}\p{N}_-]+\.json)$' -or $row.sha256 -isnot [string] -or $row.sha256 -notmatch '^[0-9a-fA-F]{64}$'){throw 'Invalid selected file record'}
    $rel=$row.path -replace '/','\'
    if($seen.ContainsKey($rel)){throw 'Duplicate selected file'}
    $seen[$rel]=$true
    $f=Get-DeploymentItem (Join-Path $root $rel)
    if((Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash -ne $row.sha256){throw 'Selected recovery copy hash mismatch'}
}
[pscustomobject]@{SelectedFiles=$seen.Count;HashesVerified=$true;Restored=$false;LiveProfileModified=$false;ActualRollback='NOT TESTED'}
