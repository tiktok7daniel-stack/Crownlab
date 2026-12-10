# Owner-approved private draft delivery; does not create tags, publish, overwrite or execute.
[CmdletBinding(SupportsShouldProcess=$true,ConfirmImpact='High')]
param(
    [ValidateSet('Plan','Upload','Download')][string]$Mode='Plan',
    [Parameter(Mandatory)][string]$Tag,
    [Parameter(Mandatory)][string]$Commit,
    [Parameter(Mandatory)][string]$Version,
    [Parameter(Mandatory)][string]$Directory,
    [Parameter(Mandatory)][string]$InstallerSha256,
    [Parameter(Mandatory)][string]$ManifestSha256,
    [string]$GhExe,
    [switch]$OwnerApproved
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'deployment-common.ps1')
$repo='tiktok7daniel-stack/Crownlab'
Assert-ReviewIdentity $Tag $Commit $Version
if($Mode -ne 'Download'){$local=Assert-ReviewFiles $Directory $Commit $Version $InstallerSha256 $ManifestSha256}
if($Mode -eq 'Plan'){
    [pscustomobject]@{Mode='Plan';Commit=$Commit;Tag=$Tag;HashesVerified=$local.HashesVerified;RemoteVerified=$false;Published=$false;Executed=$false}
    return
}
if(!$OwnerApproved){throw 'Explicit owner approval required for remote delivery'}
if(!$GhExe){$GhExe=(Get-Command gh.exe -CommandType Application -ErrorAction Stop).Source}
$gh=(Get-DeploymentItem $GhExe).FullName
function Invoke-Gh([string[]]$Arguments){
    # Never echo authentication headers, tokens, or remote error bodies.
    $out=& $gh @Arguments 2>$null
    if($LASTEXITCODE -ne 0){throw 'GitHub operation failed; inspect approved local CLI status and repository authorization. No automatic retry or cleanup.'}
    return ($out -join [Environment]::NewLine)
}
function Verify-RemoteTag{
    $r=Invoke-Gh @('api','--hostname','github.com',('repos/'+$repo)) | ConvertFrom-Json
    if($r.private -ne $true -or $r.full_name -cne $repo){throw 'Expected exact private repository'}
    $ref=Invoke-Gh @('api','--hostname','github.com',('repos/'+$repo+'/git/ref/tags/'+$Tag)) | ConvertFrom-Json
    if($ref.ref -cne ('refs/tags/'+$Tag) -or $ref.object.type -cne 'commit' -or $ref.object.sha -cne $Commit){throw 'Remote lightweight review tag does not match approved commit'}
}
function Verify-Draft{
    $draft=Invoke-Gh @('release','view',$Tag,'--repo',('github.com/'+$repo),'--json','tagName,isDraft,isPrerelease,assets') | ConvertFrom-Json
    if($draft.tagName -cne $Tag -or $draft.isDraft -ne $true -or $draft.isPrerelease -ne $true){throw 'Expected private draft prerelease'}
    foreach($name in @('Crownlab-Setup.exe','BUILD-MANIFEST.json')){
        if(@($draft.assets|Where-Object {$_.name -ceq $name}).Count -ne 1){throw 'Expected exactly one asset of each required name'}
    }
    return $draft
}
Verify-RemoteTag
if($Mode -eq 'Upload'){
    if(!$PSCmdlet.ShouldProcess($Tag,'Create new private draft prerelease and upload two reviewed assets')){return}
    $existing=Invoke-Gh @('api','--hostname','github.com','--paginate',('repos/'+$repo+'/releases'),'--jq','.[] | .tag_name')
    if(@($existing -split '\r?\n' | Where-Object {$_ -ceq $Tag}).Count){throw 'Release already exists; preserve it and use a separately approved unique tag'}
    $dir=(Get-DeploymentItem $Directory $true).FullName
    # Revalidate after confirmation. No --clobber, no edit, no publish.
    $null=Assert-ReviewFiles $dir $Commit $Version $InstallerSha256 $ManifestSha256
    $null=Invoke-Gh @('release','create',$Tag,(Join-Path $dir 'Crownlab-Setup.exe'),(Join-Path $dir 'BUILD-MANIFEST.json'),'--repo',('github.com/'+$repo),'--verify-tag','--draft','--prerelease','--title',('Private review '+$Version),'--notes',('Review only. Commit '+$Commit+'. Not production approval.'))
    Verify-RemoteTag
    $null=Verify-Draft
    [pscustomobject]@{Mode='Upload';Commit=$Commit;Tag=$Tag;DraftVerified=$true;Published=$false;DownloadVerified=$false}
}else{
    $null=Verify-Draft
    if(Test-Path -LiteralPath $Directory){throw 'Download directory must not exist'}
    $parent=Get-DeploymentItem (Split-Path -Parent ([IO.Path]::GetFullPath($Directory))) $true
    if(!$PSCmdlet.ShouldProcess($Tag,'Download draft assets to new private local directory')){return}
    $null=New-Item -ItemType Directory -Path $Directory -ErrorAction Stop
    $dir=(Get-DeploymentItem $Directory $true).FullName
    $null=Invoke-Gh @('release','download',$Tag,'--repo',('github.com/'+$repo),'--pattern','Crownlab-Setup.exe','--pattern','BUILD-MANIFEST.json','--dir',$dir)
    $null=Assert-ReviewFiles $dir $Commit $Version $InstallerSha256 $ManifestSha256
    Verify-RemoteTag
    $null=Verify-Draft
    [pscustomobject]@{Mode='Download';Commit=$Commit;Tag=$Tag;HashesVerified=$true;Published=$false;Executed=$false;Authenticity='NOT TESTED'}
}
