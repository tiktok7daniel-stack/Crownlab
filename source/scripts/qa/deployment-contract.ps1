# Windows PowerShell 5.1+; independent parser and synthetic fixture tests.
# Never executes an installer, launches the app, changes real settings, or invokes ADB.
[CmdletBinding()]
param([string]$DeploymentRoot)
if(!$DeploymentRoot){$DeploymentRoot=Join-Path $PSScriptRoot '..\deployment'}
$ErrorActionPreference='Stop'
if($env:OS -ne 'Windows_NT'){throw 'Windows required'}
$names=@('check-windows-environment.ps1','verify-installer.ps1','get-install-report.ps1','backup-selected-settings.ps1')
$valid=@{}
$failures=0
foreach($name in $names){
    $path=Join-Path $DeploymentRoot $name
    if(!(Test-Path -LiteralPath $path -PathType Leaf)){Write-Output "FAIL missing $name";$failures++;continue}
    $tokens=$null;$errors=$null
    $null=[System.Management.Automation.Language.Parser]::ParseFile($path,[ref]$tokens,[ref]$errors)
    if(@($errors).Count){
        Write-Output "FAIL parser $name ($(@($errors).Count) errors)"
        foreach($e in $errors){Write-Output ("line "+$e.Extent.StartLineNumber+": "+$e.ErrorId)}
        $failures++
    }else{$valid[$name]=$path;Write-Output "PASS parser $name"}
}
foreach($name in @('measure-windows-runtime.ps1')){
    $tokens=$null;$errors=$null
    $path=Join-Path $PSScriptRoot $name
    $null=[System.Management.Automation.Language.Parser]::ParseFile($path,[ref]$tokens,[ref]$errors)
    if(@($errors).Count){Write-Output "FAIL parser $name";$failures++}else{Write-Output "PASS parser $name"}
}
function Check([string]$Name,[scriptblock]$Body){
    try{& $Body;Write-Output "PASS $Name"}
    catch{$script:failures++;Write-Output "FAIL $Name ($($_.Exception.GetType().Name))"}
}
$tmp=Join-Path ([IO.Path]::GetTempPath()) ('crownlab-qa-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $tmp -ErrorAction Stop
try{
    if($valid.ContainsKey('verify-installer.ps1')){
        Check 'wrong installer hash fails before any execution' {
            $p=Join-Path $tmp 'fixture.exe'
            [IO.File]::WriteAllText($p,'synthetic non-executable fixture')
            $rejected=$false
            try{& $valid['verify-installer.ps1'] -Installer $p -ExpectedSha256 ('0'*64) -ReviewUnsigned}
            catch{if($_.Exception.Message -like '*SHA-256 mismatch*'){$rejected=$true}else{throw}}
            if(!$rejected){throw 'Wrong hash accepted'}
        }
    }
    if($valid.ContainsKey('get-install-report.ps1')){
        Check 'malformed activation pointer never falls back to root' {
            $root=Join-Path $tmp 'install'
            $null=New-Item -ItemType Directory -Path $root
            [IO.File]::WriteAllText((Join-Path $root 'PACKAGE.json'),'{"version":"8.1.0","commit":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}')
            [IO.File]::WriteAllText((Join-Path $root 'crownlab-current.txt'),'invalid')
            $report=& $valid['get-install-report.ps1'] -InstallRoot $root | ConvertFrom-Json
            if($report.Activation -ne 'InvalidPointer' -or $report.Package.Status -ne 'InvalidPointer' -or $report.LauncherPresent){throw 'Unsafe fallback'}
        }
    }
    if($valid.ContainsKey('backup-selected-settings.ps1')){
        Check 'backup preview does not create destination' {
            $root=Join-Path $tmp 'data'
            $null=New-Item -ItemType Directory -Path $root
            [IO.File]::WriteAllText((Join-Path $root 'app_settings.json'),'{"fixture":true}')
            $dest=Join-Path $tmp 'backup'
            $report=& $valid['backup-selected-settings.ps1'] -DataRoot $root -Destination $dest -RelativeFile 'app_settings.json'
            if($report.Written -ne $false -or (Test-Path -LiteralPath $dest)){throw 'Preview wrote data'}
        }
        Check 'backup rejects unapproved file selection' {
            $rejected=$false
            try{& $valid['backup-selected-settings.ps1'] -DataRoot (Join-Path $tmp 'data') -Destination (Join-Path $tmp 'backup2') -RelativeFile 'unapproved.txt'}
            catch{if($_.Exception.Message -like '*Only selected*'){$rejected=$true}else{throw}}
            if(!$rejected){throw 'Unexpected selection accepted'}
        }
    }
}finally{Remove-Item -LiteralPath $tmp -Recurse -Force}
if($failures){exit 1}
exit 0
