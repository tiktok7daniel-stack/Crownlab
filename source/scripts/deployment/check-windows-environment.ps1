# Windows PowerShell 5.1+; read-only. No emulator/game commands.
[CmdletBinding()]
param([string]$InstallRoot,[string]$MuMuExe,[string]$AdbExe,[string]$TargetDrive=$env:SystemDrive,[switch]$Json)
$ErrorActionPreference='Stop'
$rows=New-Object 'System.Collections.Generic.List[object]'
function Add-Result($Name,$Status,$Detail,$Action) {
    $rows.Add([pscustomobject]@{Check=$Name;Status=$Status;Detail=$Detail;Action=$Action})
}
function Probe($Name,[scriptblock]$Body) {
    try { & $Body } catch { Add-Result $Name 'UNKNOWN' 'Probe unavailable' 'Review manually; do not assume compatibility.' }
}
function ExistsFile($Path) { if (!$Path) { return $false }; $f=Get-Item -LiteralPath $Path -ErrorAction SilentlyContinue; return ($null -ne $f -and $f.PSProvider.Name -eq 'FileSystem' -and !$f.PSIsContainer -and !($f.Attributes -band [IO.FileAttributes]::ReparsePoint)) }
if ($env:OS -ne 'Windows_NT') { throw 'Windows required' }
Probe 'OS' {
    $o=Get-CimInstance Win32_OperatingSystem
    $s=if ([int]$o.BuildNumber -ge 22000 -and $o.ProductType -eq 1) {'PASS'} else {'REVIEW'}
    Add-Result 'OS' $s ("Windows build "+$o.BuildNumber) 'Windows 11 x64 is proposed review target; older Windows requires separate acceptance.'
}
Probe 'Architecture' {
    $a=[Environment]::GetEnvironmentVariable('PROCESSOR_ARCHITEW6432')
    if (!$a) { $a=$env:PROCESSOR_ARCHITECTURE }
    Add-Result 'Architecture' $(if($a -eq 'AMD64'){'PASS'}else{'REVIEW'}) $a 'Use x64 candidate; ARM64 not validated.'
}
Probe 'Memory' {
    $m=[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)
    Add-Result 'Memory' $(if($m -ge 8){'PASS'}elseif($m -ge 4){'REVIEW'}else{'FAIL'}) "$m GiB; 8 GiB proposed review floor" '16 GiB recommended for combined workload; actual app requirements not benchmarked.'
}
Probe 'CPU/VT' {
    $p=@(Get-CimInstance Win32_Processor)
    $cores=($p | Measure-Object NumberOfCores -Sum).Sum
    $vt=@($p | Where-Object {$_.VirtualizationFirmwareEnabled -eq $true}).Count
    $hyper=(Get-CimInstance Win32_ComputerSystem).HypervisorPresent
    Add-Result 'CPU cores' $(if($cores -ge 4){'PASS'}else{'FAIL'}) "$cores physical cores" 'Vendor minimum: four cores; CPU model and GPU need manual review.'
    Add-Result 'Virtualization' $(if($vt -gt 0){'PASS'}else{'REVIEW'}) "Firmware VT reported on $vt CPU(s); hypervisor present: $hyper" 'Check Task Manager and vendor guidance; CIM may not expose VT under a hypervisor.'
    Add-Result 'Hyper-V compatibility' 'REVIEW' "Hypervisor present: $hyper" 'Validate installed MuMu version; do not disable Windows security features.'
}
Probe 'Disk' {
    if($TargetDrive -notmatch '^[A-Za-z]:$'){throw 'Expected drive letter, e.g. C:'}
    $d=Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$TargetDrive'"
    if(!$d -or $null -eq $d.FreeSpace){throw 'Drive unavailable'}
    $g=[math]::Round($d.FreeSpace/1GB,1)
    Add-Result 'Target disk' $(if($g -ge 20){'PASS'}else{'REVIEW'}) "$g GiB free; provisional 20 GiB planning threshold" 'Use actual signed package + expanded stage + rollback + emulator space before approval.'
    $system=Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($env:SystemDrive)'"
    if(!$system -or $null -eq $system.FreeSpace){throw 'System drive unavailable'}
    Add-Result 'System disk' $(if($system.FreeSpace -ge 1.5GB){'PASS'}else{'FAIL'}) 'Vendor system disk threshold: 1.5 GiB' 'Free space safely; preserve rollback.'
}
Probe 'VC++' {
    $v=Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction Stop
    Add-Result 'VC++ x64' $(if($v.Installed -eq 1){'PASS'}else{'REVIEW'}) ('Registered version: '+$v.Version) 'Compare with compiler requirement; use Microsoft official redistributable.'
}
Probe 'Privileges' {
    $id=[Security.Principal.WindowsIdentity]::GetCurrent()
    $p=New-Object Security.Principal.WindowsPrincipal($id)
    Add-Result 'Privileges' 'INFO' ('Elevated: '+$p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) 'Run normally; elevate only an approved installer if required.'
}
Probe 'MuMu' {
    Add-Result 'MuMu executable' $(if(ExistsFile $MuMuExe){'PASS'}else{'UNKNOWN'}) 'Explicit executable existence only' 'Locate official installation; supply -MuMuExe.'
    Add-Result 'Android 12/15' 'UNKNOWN' 'No emulator or ADB invoked' 'Agent 03 must verify supported versions in isolated Windows testing.'
}
Probe 'ADB' {
    $cmd=Get-Command adb.exe -CommandType Application -ErrorAction SilentlyContinue
    Add-Result 'ADB executable' $(if((ExistsFile $AdbExe) -or $cmd){'PASS'}else{'UNKNOWN'}) 'Executable discovery only' 'Supply -AdbExe or inspect vendor bundled ADB; actual connection not tested.'
}
Probe 'Runtime' {
    if(!$InstallRoot){Add-Result 'Python/Qt' 'UNKNOWN' 'InstallRoot not supplied' 'Check approved installer manifest after installation.'; return}
    $py=Join-Path $InstallRoot 'runtime\python\python.exe'
    $qt=Join-Path $InstallRoot 'runtime\python\Lib\site-packages\PySide6'
    Add-Result 'Bundled Python' $(if(ExistsFile $py){'PASS'}else{'FAIL'}) 'File existence only' 'Verify exact lock and installed manifest; no interpreter launched.'
    Add-Result 'Qt/QtWebEngine' $(if((Test-Path -LiteralPath $qt -PathType Container) -and (ExistsFile (Join-Path $qt 'QtWebEngineCore.pyd'))){'PASS'}else{'REVIEW'}) 'PySide6 and WebEngine module inventory' 'Actual imports, rendering and process startup must be tested separately.'
}
Add-Result 'Graphics' 'UNKNOWN' 'DirectX/OpenGL runtime not exercised' 'Check vendor graphics requirements and installed GUI test.'
Add-Result 'Network' 'UNKNOWN' 'No network requests sent' 'Verify authorized HTTPS access and private asset permissions separately.'
Add-Result 'External engines' 'UNKNOWN' 'Not inventoried or executed' 'Review package manifest; fresh-source candidate excludes historical external bundles.'
if($Json){ConvertTo-Json -InputObject @($rows.ToArray()) -Depth 4}else{$rows | Format-Table -Wrap -AutoSize}
if(@($rows | Where-Object Status -eq 'FAIL').Count){exit 2}
if(@($rows | Where-Object {$_.Status -in @('UNKNOWN','REVIEW')}).Count){exit 1}
exit 0
