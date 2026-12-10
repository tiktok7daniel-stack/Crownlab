# Creates only a unique synthetic lab folder; does not provision a VM or modify a profile.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='Medium')]
param([Parameter(Mandatory)][string]$Parent,
      [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string]$Commit,
      [Parameter(Mandatory)][ValidatePattern('^\d{1,6}\.\d{1,6}\.\d{1,6}$')][string]$Version,
      [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$InstallerSha256,
      [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ManifestSha256,
      [switch]$Execute)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'deployment-common.ps1')
$base=(Get-DeploymentItem $Parent $true).FullName
if(!$Execute){[pscustomobject]@{Mode='Plan';Written=$false;Cases=11;Readiness='BLOCKED'};return}
if(!$PSCmdlet.ShouldProcess('new synthetic acceptance folder','Create fixtures and blank evidence checklist')){return}
$lab=Join-Path $base ('crownlab-acceptance-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $lab
$data=Join-Path $lab 'fixture-data'
$null=New-Item -ItemType Directory -Path (Join-Path $data 'settings') -Force
# Copy/diagnostic fixtures only, never seed these into a real application's profile.
$fixtures=[ordered]@{
  'app_settings.json'='{"accounts":["qa-fixture"]}'
  'settings/qa-fixture.json'='{"placeholder":"synthetic"}'
  'royale_decks.json'='{"custom":[],"favorites":[],"active":null}'
  'crownlab_window.json'='{"placeholder":"synthetic-window"}'
}
$encoding=New-Object Text.UTF8Encoding($false)
$rows=@()
foreach($rel in $fixtures.Keys){
    $path=Join-Path $data $rel
    [IO.File]::WriteAllText($path,$fixtures[$rel],$encoding)
    $rows+=@([pscustomobject]@{path=$rel;sha256=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()})
}
$expected=Join-Path $lab 'expected-fixture-hashes.json'
[IO.File]::WriteAllText($expected,([pscustomobject]@{schema=1;files=$rows}|ConvertTo-Json -Depth 4),$encoding)
$cases=@(1..11|ForEach-Object {[pscustomobject]@{id=('W{0:D2}' -f $_);status='NOT TESTED';evidence=''}})
$record=[pscustomobject]@{commit=$Commit;version=$Version;installerSha256=$InstallerSha256;manifestSha256=$ManifestSha256;osBuild='UNRECORDED';cases=$cases;releaseReadiness='BLOCKED'}
[IO.File]::WriteAllText((Join-Path $lab 'acceptance-evidence.json'),($record|ConvertTo-Json -Depth 5),$encoding)
[pscustomobject]@{Mode='SyntheticLab';Written=$true;LabDirectory=$lab;FixtureFiles=$rows.Count;FixtureHashManifestSha256=(Get-FileHash -LiteralPath $expected -Algorithm SHA256).Hash;Cases=11;ActualVmProvisioned=$false;Readiness='BLOCKED'}
