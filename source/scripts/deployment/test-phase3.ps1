# Windows synthetic fixture suite; no network, release mutation or installer execution.
[CmdletBinding()]param()
$ErrorActionPreference='Stop'
$root=Join-Path ([IO.Path]::GetTempPath()) ('crownlab-deploy3-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $root
$pass=0;$fail=0
function Assert($Condition,[string]$Message){if(!$Condition){throw $Message}}
function Reject([scriptblock]$Action,[string]$Expected){
    $rejected=$false
    try{& $Action|Out-Null}catch{if($_.Exception.Message -notmatch $Expected){throw 'Unexpected rejection'};$rejected=$true}
    Assert $rejected 'Expected rejection'
}
function Case([string]$Name,[scriptblock]$Test){
    try{& $Test;$script:pass++;Write-Host "PASS $Name"}
    catch{$script:fail++;Write-Host "FAIL $Name ($($_.Exception.GetType().Name)): $($_.Exception.Message)"}
}
function ScriptPath($Name){Join-Path $PSScriptRoot $Name}
function WriteJson($Path,$Value){[IO.File]::WriteAllText($Path,($Value|ConvertTo-Json -Depth 6 -Compress))}
function MakeFile($Path){$null=New-Item -ItemType Directory -Path (Split-Path -Parent $Path) -Force;[IO.File]::WriteAllText($Path,'fixture')}
function Status($Report,$Check){@($Report.Checks|Where-Object {$_.Check -eq $Check})[0].Status}
try{
    $names=@('deployment-common.ps1','review-delivery.ps1','diagnose-crownlab.ps1','invoke-stage-acceptance.ps1','test-phase3.ps1')
    Case 'parse phase III scripts' {
        foreach($name in $names){
            $t=$null;$e=$null
            $null=[Management.Automation.Language.Parser]::ParseFile((ScriptPath $name),[ref]$t,[ref]$e)
            Assert (@($e).Count -eq 0) ('Parser error in '+$name+': '+($e -join '; '))
        }
    }
    if($fail){throw 'Parser gate failed'}
    $commit='0123456789abcdef0123456789abcdef01234567'
    $version='8.1.0'
    $tag='review-8.1.0-0123456789ab-fixture'
    $candidate=Join-Path $root 'candidate'
    $null=New-Item -ItemType Directory -Path $candidate
    $setup=Join-Path $candidate 'Crownlab-Setup.exe'
    $src=Join-Path $root 'fixture.cs'
    [IO.File]::WriteAllText($src,'public class Fixture { public static void Main() {} }')
    $csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    & $csc /nologo /target:exe "/out:$setup" $src
    if($LASTEXITCODE -ne 0){throw 'Fixture compiler failed'}
    $manifest=Join-Path $candidate 'BUILD-MANIFEST.json'
    WriteJson $manifest @{schema=1;commit=$commit;version=$version;files=@(@{path='fixture';size=1;sha256=('a'*64)})}
    $h=(Get-FileHash -LiteralPath $setup).Hash
    $mh=(Get-FileHash -LiteralPath $manifest).Hash
    $args=@{Tag=$tag;Commit=$commit;Version=$version;Directory=$candidate;InstallerSha256=$h;ManifestSha256=$mh}
    $delivery=ScriptPath 'review-delivery.ps1'
    $diagnose=ScriptPath 'diagnose-crownlab.ps1'
    $stage=ScriptPath 'invoke-stage-acceptance.ps1'
    Case 'delivery plan local only' {
        $v=& $delivery @args
        Assert ($v.HashesVerified -and !$v.RemoteVerified -and !$v.Published -and !$v.Executed) 'Plan false success'
    }
    Case 'review tag binds target commit' {
        $bad=$args.Clone();$bad.Tag='review-8.1.0-aaaaaaaaaaaa-fixture'
        Reject {& $delivery @bad} 'Review tag'
    }
    Case 'delivery wrong installer hash rejected' {
        $bad=$args.Clone();$bad.InstallerSha256='0'*64
        Reject {& $delivery @bad} 'Installer SHA-256 mismatch'
    }
    Case 'delivery wrong manifest hash rejected' {
        $bad=$args.Clone();$bad.ManifestSha256='0'*64
        Reject {& $delivery @bad} 'Manifest SHA-256 mismatch'
    }
    Case 'manifest identity mismatch rejected even with matching hash' {
        $bad=$args.Clone();$bad.Commit='a'*40;$bad.Tag='review-8.1.0-aaaaaaaaaaaa-fixture'
        Reject {& $delivery @bad} 'Manifest identity'
    }
    Case 'upload requires owner approval before network' {Reject {& $delivery @args -Mode Upload -Confirm:$false} 'Explicit owner approval'}
    Case 'download requires owner approval before network' {Reject {& $delivery @args -Mode Download -Confirm:$false} 'Explicit owner approval'}
    $stageArgs=@{CandidateDirectory=$candidate;LabParent=$root;Commit=$commit;Version=$version;InstallerSha256=$h;ManifestSha256=$mh;ReviewUnsigned=$true}
    Case 'stage plan verifies unsigned fixture but never launches' {
        $v=& $stage @stageArgs
        Assert (!$v.Executed -and $v.Authenticode -eq 'NotSigned' -and $v.Readiness -eq 'NOT TESTED') 'Stage plan false success'
    }
    Case 'stage execute refuses without VM confirmation' {Reject {& $stage @stageArgs -Execute -Confirm:$false} 'Disposable Windows VM'}
    Case 'stage WhatIf creates no directories' {
        $before=@(Get-ChildItem -LiteralPath $root -Directory).Count
        & $stage @stageArgs -Execute -DisposableVmConfirmed -WhatIf
        Assert (@(Get-ChildItem -LiteralPath $root -Directory).Count -eq $before) 'WhatIf changed filesystem'
    }
    $install=Join-Path $root 'install'
    $data=Join-Path $root 'private-data'
    $null=New-Item -ItemType Directory -Path $install,$data
    $meta=@{version=$version;commit=$commit}
    WriteJson (Join-Path $install 'PACKAGE.json') $meta
    WriteJson (Join-Path $install 'BUILD-MANIFEST.json') @{schema=1;commit=$commit;version=$version}
    WriteJson (Join-Path $data 'app_settings.json') @{token='SYNTHETIC_SECRET_MARKER'}
    $dargs=@{InstallRoot=$install;DataRoot=$data;ExpectedCommit=$commit;ExpectedVersion=$version}
    Case 'diagnostic identifies missing runtime and web payload' {
        $j=& $diagnose @dargs | ConvertFrom-Json
        Assert ((Status $j 'Runtime') -eq 'FAIL' -and (Status $j 'WebPayload') -eq 'FAIL' -and $j.Readiness -eq 'NOT VERIFIED') 'Missing payload not detected'
    }
    Case 'diagnostic redacts settings, paths and log body' {
        [IO.File]::WriteAllText((Join-Path $install 'crownlab-update.log'),'SYNTHETIC_SECRET_MARKER')
        $raw=& $diagnose @dargs
        $j=$raw|ConvertFrom-Json
        Assert ($raw -notmatch 'SYNTHETIC_SECRET_MARKER' -and !$raw.Contains('private-data') -and !$j.AutomaticRepair -and (Status $j 'GlobalSettings') -eq 'PRESENT') 'Privacy or read-only failure'
    }
    Case 'diagnostic malformed settings shape' {
        [IO.File]::WriteAllText((Join-Path $data 'app_settings.json'),'[]')
        $j=& $diagnose @dargs|ConvertFrom-Json
        Assert ((Status $j 'GlobalSettings') -eq 'INVALID') 'Corrupt settings accepted'
    }
    Case 'diagnostic mismatch and operator-reported blank UI and emulator failure' {
        $bad=$dargs.Clone();$bad.ExpectedCommit='b'*40
        $j=& $diagnose @bad -ObservedUI Blank -ObservedEmulator Disconnected|ConvertFrom-Json
        Assert ((Status $j 'VersionIdentity') -eq 'FAIL' -and (Status $j 'UI') -eq 'FAIL' -and (Status $j 'Emulator') -eq 'FAIL') 'Mismatch not reported'
    }
    Case 'diagnostic unsafe active pointer does not fallback' {
        [IO.File]::WriteAllText((Join-Path $install 'crownlab-current.txt'),'..\private-data')
        try{
            $j=& $diagnose @dargs|ConvertFrom-Json
            Assert ((Status $j 'Activation') -eq 'FAIL' -and (Status $j 'Runtime') -eq 'BLOCKED') 'Invalid pointer fallback'
        }finally{Remove-Item -LiteralPath (Join-Path $install 'crownlab-current.txt')}
    }
    Case 'diagnostic failed startup redacts error string' {
        $s=Join-Path $install ('crownlab-health-'+('a'*64)+'.json')
        WriteJson $s @{error='SYNTHETIC_SECRET_MARKER';pid=1}
        $raw=& $diagnose @dargs -StartupStatus $s
        $j=$raw|ConvertFrom-Json
        Assert ((Status $j 'Startup') -eq 'FAIL' -and $raw -notmatch 'SYNTHETIC_SECRET_MARKER') 'Startup failure or privacy'
    }
    Case 'diagnostic detects missing previous rollback package' {
        WriteJson (Join-Path $install 'crownlab-update-journal.json') @{phase='rolled_back';previous='v8.0.0-0123456789abcdef';candidate='v8.1.0-0123456789abcdef';target='v8.1.0'}
        $j=& $diagnose @dargs|ConvertFrom-Json
        Assert ((Status $j 'UpdateJournal') -eq 'FAIL') 'Missing previous package not flagged'
    }
    Write-Host "PHASE3 RESULT: $pass passed, $fail failed; PowerShell $($PSVersionTable.PSVersion)"
    if($fail){exit 1}
}finally{Remove-Item -LiteralPath $root -Recurse -Force}
exit 0
