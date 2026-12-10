# Shared read-only validation helpers. No network or process launch on import.
function Get-DeploymentItem([string]$Path,[bool]$Directory=$false){
    $item=Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    if($item.PSProvider.Name -ne 'FileSystem' -or [bool]$item.PSIsContainer -ne $Directory){throw 'Unexpected filesystem object'}
    for($i=$item;$null -ne $i;){
        if($i.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Reparse points are not allowed'}
        if($i -is [IO.FileInfo]){$i=$i.Directory}else{$i=$i.Parent}
    }
    return $item
}
function Read-DeploymentJson([string]$Path,[long]$Limit=1048576){
    $f=Get-DeploymentItem $Path
    if($f.Length -lt 2 -or $f.Length -gt $Limit){throw 'Metadata size invalid'}
    $text=[IO.File]::ReadAllText($f.FullName)
    if(!$text.TrimStart().StartsWith('{')){throw 'Expected JSON object'}
    $obj=ConvertFrom-Json -InputObject $text -ErrorAction Stop
    if($null -eq $obj -or $obj -isnot [pscustomobject]){throw 'Expected JSON object'}
    return $obj
}
function Assert-ReviewIdentity([string]$Tag,[string]$Commit,[string]$Version){
    if($Commit -cnotmatch '^[0-9a-f]{40}$' -or $Version -cnotmatch '^\d{1,6}\.\d{1,6}\.\d{1,6}$'){throw 'Full lowercase commit and numeric version required'}
    $prefix='review-'+$Version+'-'+$Commit.Substring(0,12)+'-'
    if(!$Tag.StartsWith($prefix,[StringComparison]::Ordinal) -or $Tag.Substring($prefix.Length) -cnotmatch '^[a-z0-9][a-z0-9-]{0,31}$'){throw 'Review tag must bind version and commit prefix'}
}
function Assert-ReviewFiles([string]$Directory,[string]$Commit,[string]$Version,[string]$InstallerSha256,[string]$ManifestSha256){
    $dir=Get-DeploymentItem $Directory $true
    foreach($hash in @($InstallerSha256,$ManifestSha256)){if($hash -notmatch '^[a-fA-F0-9]{64}$'){throw 'Independent SHA-256 required'}}
    $setup=Get-DeploymentItem (Join-Path $dir.FullName 'Crownlab-Setup.exe')
    $manifest=Get-DeploymentItem (Join-Path $dir.FullName 'BUILD-MANIFEST.json')
    if($setup.Length -lt 2 -or $setup.Length -ge 2GB){throw 'Installer outside release asset size limit'}
    if((Get-FileHash -LiteralPath $setup.FullName -Algorithm SHA256).Hash -ne $InstallerSha256){throw 'Installer SHA-256 mismatch'}
    if((Get-FileHash -LiteralPath $manifest.FullName -Algorithm SHA256).Hash -ne $ManifestSha256){throw 'Manifest SHA-256 mismatch'}
    $m=Read-DeploymentJson $manifest.FullName 64MB
    if($m.schema -ne 1 -or $m.commit -cne $Commit -or $m.version -cne $Version -or $m.files -isnot [array] -or $m.files.Count -lt 1){throw 'Manifest identity or inventory invalid'}
    # Do not authenticate a binary simply because its digest matches.
    $stream=[IO.File]::OpenRead($setup.FullName)
    try{if($stream.ReadByte() -ne 77 -or $stream.ReadByte() -ne 90){throw 'Installer lacks PE signature prefix'}}finally{$stream.Dispose()}
    [pscustomobject]@{InstallerBytes=$setup.Length;Commit=$Commit;Version=$Version;HashesVerified=$true;Authenticity='NOT TESTED'}
}
