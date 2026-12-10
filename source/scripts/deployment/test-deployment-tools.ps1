# Windows-only isolated fixture tests; no installed Crownlab, no account data, no network.
[CmdletBinding()]param()
$ErrorActionPreference='Stop'
$root=Join-Path ([IO.Path]::GetTempPath()) ('crownlab-deployment-test-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $root
$me=[Security.Principal.WindowsIdentity]::GetCurrent().User
$acl=Get-Acl -LiteralPath $root
$acl.SetAccessRuleProtection($true,$false)
foreach($sid in @($me,([Security.Principal.SecurityIdentifier]'S-1-5-18'),([Security.Principal.SecurityIdentifier]'S-1-5-32-544'))){
    $rule=New-Object Security.AccessControl.FileSystemAccessRule($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow')
    $acl.AddAccessRule($rule)
}
Set-Acl -LiteralPath $root -AclObject $acl
$pass=0;$fail=0
function Assert($Condition,[string]$Message){if(!$Condition){throw $Message}}
function Reject([scriptblock]$Action,[string]$Expected){
    $rejected=$false
    try{& $Action | Out-Null}catch{
        if($_.Exception.Message -notmatch $Expected){throw ('Wrong rejection: '+$_.Exception.Message)}
        $rejected=$true
    }
    Assert $rejected 'Expected rejection'
}
function Case([string]$Name,[scriptblock]$Test){
    try{& $Test; $script:pass++;Write-Host "PASS $Name"}
    catch{$script:fail++;Write-Host "FAIL $Name : $($_.Exception.Message)"}
}
function ScriptPath($Name){Join-Path $PSScriptRoot $Name}
try{
    $envTool=ScriptPath 'check-windows-environment.ps1'
    $verify=ScriptPath 'verify-installer.ps1'
    $report=ScriptPath 'get-install-report.ps1'
    $backup=ScriptPath 'backup-selected-settings.ps1'
    $data=Join-Path $root 'data'
    $null=New-Item -ItemType Directory -Path (Join-Path $data 'settings') -Force
    Set-Content -LiteralPath (Join-Path $data 'app_settings.json') -Value '{"accounts":["fixture"]}' -Encoding UTF8
    Set-Content -LiteralPath (Join-Path $data 'settings\fixture.json') -Value '{"placeholder":"synthetic"}' -Encoding UTF8
    Set-Content -LiteralPath (Join-Path $data 'royale_decks.json') -Value '{"decks":[]}' -Encoding UTF8
    $dest=Join-Path $root 'backup'
    $install=Join-Path $root 'install'
    $null=New-Item -ItemType Directory -Path $install
    $id='0123456789abcdef0123456789abcdef01234567'
    $metadata='{"version":"8.1.0","commit":"'+$id+'"}'
    Set-Content -LiteralPath (Join-Path $install 'PACKAGE.json') -Value $metadata -Encoding UTF8
    $pe=Join-Path $root 'unsigned.exe'
    $src=Join-Path $root 'fixture.cs'
    Set-Content -LiteralPath $src -Value 'public class Fixture { public static void Main() {} }' -Encoding ASCII
    $csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    if(!(Test-Path -LiteralPath $csc)){throw 'Windows .NET Framework compiler missing'}
    & $csc /nologo /target:exe "/out:$pe" $src
    if($LASTEXITCODE -ne 0){throw 'Fixture compiler failed'}
    $hash=(Get-FileHash -LiteralPath $pe -Algorithm SHA256).Hash
    Case 'parse all scripts' {
        foreach($file in @($envTool,$verify,$report,$backup)){
            $tokens=$null;$errors=$null
            $null=[Management.Automation.Language.Parser]::ParseFile($file,[ref]$tokens,[ref]$errors)
            Assert ($errors.Count -eq 0) ('Parser error: '+($errors -join '; '))
        }
    }
    if($fail){throw 'Parser gate failed; subsequent tests would be misleading'}
    Case 'environment valid JSON and explicit unknown' {
        $exe=(Get-Process -Id $PID).Path
        $result=& $exe -NoProfile -NonInteractive -File $envTool -Json -TargetDrive '?:'
        $code=$LASTEXITCODE
        $rows=@(($result -join [Environment]::NewLine)|ConvertFrom-Json)
        Assert ($code -in @(1,2)) 'Must not report complete readiness'
        Assert (@($rows|Where-Object {$_.Check -eq 'Disk' -and $_.Status -eq 'UNKNOWN'}).Count -eq 1) 'Invalid disk must be unknown'
        Assert (@($rows|Where-Object {$_.Status -eq 'UNKNOWN'}).Count -gt 0) 'Unknown missing'
    }
    Case 'hash rejects wrong digest' {Reject {& $verify -Installer $pe -ExpectedSha256 ('0'*64) -ReviewUnsigned} 'SHA-256 mismatch'}
    Case 'unsigned production rejected' {Reject {& $verify -Installer $pe -ExpectedSha256 $hash} 'Authenticode verification failed: NotSigned'}
    Case 'unsigned review is not signed approval' {
        $v=& $verify -Installer $pe -ExpectedSha256 $hash -ReviewUnsigned
        Assert ($v.SHA256 -eq $hash -and !$v.AuthenticodeAndHashVerified -and !$v.Executed) 'Invalid review result'
    }
    Case 'directory rejected as installer' {Reject {& $verify -Installer $install -ExpectedSha256 $hash -ReviewUnsigned} 'Expected regular installer file'}
    Case 'report root identity' {
        $j=& $report -InstallRoot $install | ConvertFrom-Json
        Assert ($j.Activation -eq 'Root' -and $j.Package.Commit -eq $id -and $j.Package.FullCommit) 'Wrong root identity'
    }
    Case 'report malformed metadata redacts values' {
        Set-Content -LiteralPath (Join-Path $install 'PACKAGE.json') -Value '{SYNTHETIC_SECRET_MARKER' -Encoding UTF8
        $raw=& $report -InstallRoot $install
        $j=$raw | ConvertFrom-Json
        Assert ($j.Package.Status -eq 'Malformed' -and $raw -notmatch 'SYNTHETIC_SECRET_MARKER') 'Metadata leaked or wrong status'
    }
    Case 'report selects active version' {
        $name='v8.1.0-0123456789abcdef'
        $next=Join-Path (Join-Path $install 'versions') $name
        $null=New-Item -ItemType Directory -Path $next -Force
        Set-Content -LiteralPath (Join-Path $next 'PACKAGE.json') -Value $metadata -Encoding UTF8
        Set-Content -LiteralPath (Join-Path $install 'crownlab-current.txt') -Value $name -Encoding ASCII
        $j=& $report -InstallRoot $install|ConvertFrom-Json
        Assert ($j.Activation -eq 'Activated' -and $j.Package.Commit -eq $id) 'Wrong active identity'
    }
    Case 'report refuses traversal pointer' {
        Set-Content -LiteralPath (Join-Path $install 'crownlab-current.txt') -Value '..\data' -Encoding ASCII
        $j=& $report -InstallRoot $install|ConvertFrom-Json
        Assert ($j.Activation -eq 'InvalidPointer' -and $j.Package.Status -eq 'InvalidPointer' -and !$j.LauncherPresent) 'Unsafe fallback'
    }
    Case 'backup preview writes nothing' {
        $b=& $backup -DataRoot $data -RelativeFile @('app_settings.json','settings/fixture.json','royale_decks.json') -Destination $dest
        Assert ($b.Files -eq 3 -and !$b.Written -and !(Test-Path -LiteralPath $dest)) 'Preview wrote data'
    }
    Case 'backup rejects traversal' {Reject {& $backup -DataRoot $data -RelativeFile '../app_settings.json' -Destination $dest} 'Only selected'}
    Case 'backup rejects duplicate' {Reject {& $backup -DataRoot $data -RelativeFile @('settings/fixture.json','settings\fixture.json') -Destination $dest} 'Duplicate selection'}
    Case 'backup WhatIf writes nothing' {
        & $backup -DataRoot $data -RelativeFile 'app_settings.json' -Destination $dest -Execute -WhatIf
        Assert (!(Test-Path -LiteralPath $dest)) 'WhatIf wrote data'
    }
    Case 'backup explicit copy preserves global, account and deck bytes' {
        $b=& $backup -DataRoot $data -RelativeFile @('app_settings.json','settings/fixture.json','royale_decks.json') -Destination $dest -Execute -Confirm:$false
        Assert ($b.HashVerified -and $b.Files -eq 3) 'Backup not verified'
        foreach($rel in @('app_settings.json','settings\fixture.json','royale_decks.json')){
            Assert ((Get-FileHash -LiteralPath (Join-Path $data $rel)).Hash -eq (Get-FileHash -LiteralPath (Join-Path $dest $rel)).Hash) 'Copied bytes differ'
        }
    }
    Case 'backup refuses overwrite' {Reject {& $backup -DataRoot $data -RelativeFile 'app_settings.json' -Destination $dest -Execute -Confirm:$false} 'Destination exists'}
    Case 'backup refuses shared destination ACL' {
        $shared=Join-Path $root 'shared'
        $null=New-Item -ItemType Directory -Path $shared
        $a=Get-Acl -LiteralPath $shared
        $everyone=[Security.Principal.SecurityIdentifier]'S-1-1-0'
        $a.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($everyone,'ReadAndExecute','ContainerInherit,ObjectInherit','None','Allow')))
        Set-Acl -LiteralPath $shared -AclObject $a
        $unsafe=Join-Path $shared 'copy'
        Reject {& $backup -DataRoot $data -RelativeFile 'app_settings.json' -Destination $unsafe -Execute -Confirm:$false} 'Destination ACL grants access'
        Assert (!(Test-Path -LiteralPath $unsafe)) 'Shared backup written'
    }
    Write-Host "RESULT: $pass passed, $fail failed; PowerShell $($PSVersionTable.PSVersion)"
    if($fail){exit 1}
}finally{
    # Remove only the uniquely created synthetic fixture tree.
    Remove-Item -LiteralPath $root -Recurse -Force
}

# GitHub's shell wrapper propagates LASTEXITCODE; expected negative probes must not fail the suite.
exit 0
