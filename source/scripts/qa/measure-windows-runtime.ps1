# Observe an explicitly launched, verified review executable in a disposable Windows VM.
# No process is forcibly terminated; close the UI normally during/after sampling.
[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][string]$Executable,
 [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$ExpectedSha256,
 [Parameter(Mandatory=$true)][string]$Report,
 [ValidateRange(5,600)][int]$Seconds=60,
 [switch]$DisposableVmConfirmed
)
$ErrorActionPreference='Stop'
if(!$DisposableVmConfirmed -or $env:OS -ne 'Windows_NT'){throw 'Use only a disposable Windows VM with synthetic profile data.'}
$exe=(Resolve-Path -LiteralPath $Executable).Path
if((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ne $ExpectedSha256){throw 'Executable hash mismatch'}
if(Test-Path -LiteralPath $Report){throw 'Report already exists'}
if(Get-Process -Name 'Crownlab' -ErrorAction SilentlyContinue){throw 'Close existing Crownlab processes first'}
$timer=[Diagnostics.Stopwatch]::StartNew()
$proc=Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe) -PassThru
$known=@{}; $known[[int]$proc.Id]=$proc.StartTime.ToUniversalTime().Ticks
$samples=@(); $firstWindow=$null; $previous=@{}; $last=0.0
for($i=0;$i -lt $Seconds;$i++){
  $elapsed=$timer.Elapsed.TotalSeconds
  $all=@(Get-CimInstance Win32_Process)
  $changed=$true
  while($changed){
    $changed=$false
    foreach($row in $all){
      $id=[int]$row.ProcessId
      if(!$known.ContainsKey($id) -and $known.ContainsKey([int]$row.ParentProcessId)){
        $p=Get-Process -Id $id -ErrorAction SilentlyContinue
        if($p){try{if($p.StartTime.ToUniversalTime().Ticks -ge $known[[int]$row.ParentProcessId]){$known[$id]=$p.StartTime.ToUniversalTime().Ticks;$changed=$true}}catch{}}
      }
    }
  }
  $rss=0L;$cpuDelta=0.0;$count=0;$next=@{}
  foreach($id in @($known.Keys)){
    $p=Get-Process -Id $id -ErrorAction SilentlyContinue
    if(!$p){continue}
    try{
      if($p.StartTime.ToUniversalTime().Ticks -ne $known[$id]){continue}
      $count++;$rss+=$p.WorkingSet64;$next[$id]=[double]$p.CPU
      if($previous.ContainsKey($id)){$cpuDelta+=[Math]::Max(0,$next[$id]-$previous[$id])}
      if($null -eq $firstWindow -and $p.MainWindowHandle -ne 0){$firstWindow=[Math]::Round($elapsed,3)}
    }catch{}
  }
  $cpu=$null
  if($i -gt 0 -and $elapsed -gt $last){$cpu=[Math]::Round(100*$cpuDelta/($elapsed-$last)/[Environment]::ProcessorCount,2)}
  $samples+=@{seconds=[Math]::Round($elapsed,3);processes=$count;rss_mib=[Math]::Round($rss/1MB,2);cpu_host_percent=$cpu}
  $previous=$next;$last=$elapsed
  if($count -eq 0){break}
  Start-Sleep -Seconds 1
}
$result=@{scope='observational launch; first window is NOT supervisor readiness';exe_sha256=$ExpectedSha256.ToLowerInvariant();os_build=[Environment]::OSVersion.Version.ToString();logical_cpus=[Environment]::ProcessorCount;first_window_seconds=$firstWindow;samples=$samples;release_readiness='BLOCKED';notes='CPU estimates omit newly observed processes on their first sample. Verify supervisor readiness and normal close separately.'}
$json=$result | ConvertTo-Json -Depth 6
$stream=[IO.File]::Open($Report,[IO.FileMode]::CreateNew)
try{$writer=[IO.StreamWriter]::new($stream);try{$writer.WriteLine($json)}finally{$writer.Dispose()}}finally{$stream.Dispose()}
Write-Output 'Observation recorded. Close Crownlab normally if still running.'
