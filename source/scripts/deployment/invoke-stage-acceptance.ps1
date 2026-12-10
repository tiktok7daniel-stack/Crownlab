# Isolated installer staging check. Never performs a normal install, launch, update or uninstall.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param([Parameter(Mandatory)][string]$CandidateDirectory,
      [Parameter(Mandatory)][string]$LabParent,
      [Parameter(Mandatory)][string]$Commit,
      [Parameter(Mandatory)][string]$Version,
      [Parameter(Mandatory)][string]$InstallerSha256,
      [Parameter(Mandatory)][string]$ManifestSha256,
      [ValidatePattern('^[0-9a-fA-F]{40}$')][string]$ExpectedSignerThumbprint,
      [switch]$ReviewUnsigned,[switch]$Execute,[switch]$DisposableVmConfirmed)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'deployment-common.ps1')
if($Commit -cnotmatch '^[0-9a-f]{40}$' -or $Version -cnotmatch '^\d{1,6}\.\d{1,6}\.\d{1,6}$'){throw 'Invalid candidate identity'}
$null=Assert-ReviewFiles $CandidateDirectory $Commit $Version $InstallerSha256 $ManifestSha256
$dir=(Get-DeploymentItem $CandidateDirectory $true).FullName
$parent=(Get-DeploymentItem $LabParent $true).FullName
$installer=Join-Path $dir 'Crownlab-Setup.exe'
$verify=@{Installer=$installer;ExpectedSha256=$InstallerSha256;ReviewUnsigned=$ReviewUnsigned}
if($ExpectedSignerThumbprint){$verify.ExpectedSignerThumbprint=$ExpectedSignerThumbprint}
$verified=& (Join-Path $PSScriptRoot 'verify-installer.ps1') @verify
if(!$Execute){[pscustomobject]@{Mode='Plan';Commit=$Commit;Version=$Version;Authenticode=$verified.Authenticode;Executed=$false;Readiness='NOT TESTED'};return}
if(!$DisposableVmConfirmed){throw 'Disposable Windows VM and isolated user confirmation required'}
if(!$PSCmdlet.ShouldProcess('new unique staging folder','Execute verified installer in stage-only mode')){return}
$null=Assert-ReviewFiles $dir $Commit $Version $InstallerSha256 $ManifestSha256
$verified=& (Join-Path $PSScriptRoot 'verify-installer.ps1') @verify
$lab=Join-Path $parent ('crownlab-stage-qa-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $lab
$target=Join-Path $lab 'installed'
$log=Join-Path $lab 'install.log'
$proc=Start-Process -FilePath $installer -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/CROWNLABSTAGE=1',('/DIR="'+$target+'"'),('/LOG="'+$log+'"')) -PassThru
if(!$proc.WaitForExit(1200000)){throw 'Installer timed out; leave lab intact and revert disposable VM snapshot before retry'}
$proc.Refresh()
if($proc.ExitCode -ne 0){throw 'Installer returned nonzero; preserve private lab logs'}
$report=& (Join-Path $PSScriptRoot 'get-install-report.ps1') -InstallRoot $target | ConvertFrom-Json
if($report.Activation -ne 'Root' -or $report.Package.Commit -cne $Commit -or $report.Package.Version -cne $Version -or $report.Manifest.Commit -cne $Commit -or $report.Manifest.Version -cne $Version -or !$report.LauncherPresent -or !$report.RuntimePresent -or !$report.WebPresent){throw 'Staged identity or required file inventory mismatch'}
$manifest=Get-DeploymentItem (Join-Path $target 'BUILD-MANIFEST.json')
if((Get-FileHash -LiteralPath $manifest.FullName -Algorithm SHA256).Hash -ne $ManifestSha256){throw 'Installed manifest hash differs'}
# Do not call this acceptance: Agent 03 must independently verify every installed file.
[pscustomobject]@{Mode='StageInstall';Commit=$Commit;Version=$Version;ExitCode=$proc.ExitCode;ManifestHashMatches=$true;Inventory='PRESENT';StageDirectory=$target;FullTreeIntegrity='NOT TESTED';ActualLaunch='NOT TESTED';ReleaseReadiness='BLOCKED'}
