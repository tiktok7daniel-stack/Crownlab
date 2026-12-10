# Read-only diagnostic report. No repair, log contents, raw settings, tokens, paths or account IDs in output.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$InstallRoot,
      [string]$DataRoot=(Join-Path ([Environment]::GetFolderPath('UserProfile')) '.CoC_Bot'),
      [ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedCommit,
      [ValidatePattern('^\d{1,6}\.\d{1,6}\.\d{1,6}$')][string]$ExpectedVersion,
      [string]$StartupStatus,
      [ValidateSet('Unknown','Connected','Disconnected')][string]$ObservedEmulator='Unknown',
      [ValidateSet('Unknown','Visible','Blank')][string]$ObservedUI='Unknown')
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'deployment-common.ps1')
$rows=New-Object 'System.Collections.Generic.List[object]'
function Row($Check,$Status,$Action){$rows.Add([pscustomobject]@{Check=$Check;Status=$Status;Action=$Action})}
function HasFile($Path){try{$null=Get-DeploymentItem $Path;return $true}catch{return $false}}
function JsonState($Path,$Limit=1048576){
    if(!(Test-Path -LiteralPath $Path)){return 'MISSING'}
    try{$null=Read-DeploymentJson $Path $Limit;return 'PRESENT'}catch{return 'INVALID'}
}
$active=$null;$root=$null
try{
    $root=(Get-DeploymentItem $InstallRoot $true).FullName
    $active=$root
    $pointer=Join-Path $root 'crownlab-current.txt'
    if(Test-Path -LiteralPath $pointer){
        $active=$null
        $f=Get-DeploymentItem $pointer
        if($f.Length -lt 1 -or $f.Length -gt 128){throw 'Pointer size'}
        $name=[IO.File]::ReadAllText($f.FullName).Trim()
        if($name -cnotmatch '^v(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})-[0-9a-f]{16}$'){throw 'Pointer format'}
        $active=(Get-DeploymentItem (Join-Path (Join-Path $root 'versions') $name) $true).FullName
    }
    Row 'Activation' 'PRESENT' 'Verify active payload with trusted manifest.'
}catch{
    $active=$null
    Row 'Activation' 'FAIL' 'Installation root or activation pointer invalid; preserve directories and journal, request supported recovery.'
}
if($active){
    $complete=(HasFile (Join-Path $active 'Crownlab.exe')) -and (HasFile (Join-Path $active 'runtime\python\python.exe')) -and (HasFile (Join-Path $active 'runtime\python\pythonw.exe')) -and (HasFile (Join-Path $active 'app\src\main.py'))
    Row 'Runtime' $(if($complete){'PRESENT'}else{'FAIL'}) 'Inventory only; missing runtime requires verified reinstall in a new directory.'
    $web=(HasFile (Join-Path $active 'app\web\dist\index.html')) -and (HasFile (Join-Path $active 'runtime\python\Lib\site-packages\PySide6\QtWebEngineCore.pyd'))
    Row 'WebPayload' $(if($web){'PRESENT'}else{'FAIL'}) 'Verify manifest and Qt WebEngine imports; do not disable GPU or security automatically.'
    $meta=$null;$manifest=$null
    try{$meta=Read-DeploymentJson (Join-Path $active 'PACKAGE.json')}catch{}
    try{$manifest=Read-DeploymentJson (Join-Path $active 'BUILD-MANIFEST.json') 64MB}catch{}
    if(!$meta -or !$manifest){Row 'VersionIdentity' 'FAIL' 'Missing/invalid identity metadata; do not activate or overwrite.'}
    elseif($meta.commit -isnot [string] -or $meta.commit -cnotmatch '^[0-9a-f]{40}$' -or $meta.version -isnot [string] -or $meta.version -cnotmatch '^\d{1,6}\.\d{1,6}\.\d{1,6}$' -or $manifest.commit -cne $meta.commit -or $manifest.version -cne $meta.version -or $manifest.schema -ne 1){
        Row 'VersionIdentity' 'FAIL' 'Package and manifest identities disagree; preserve candidate.'
    }elseif(($ExpectedCommit -and $meta.commit -cne $ExpectedCommit) -or ($ExpectedVersion -and $meta.version -cne $ExpectedVersion)){
        Row 'VersionIdentity' 'FAIL' 'Installed version or commit differs from approved target.'
    }elseif($ExpectedCommit -and $ExpectedVersion){Row 'VersionIdentity' 'MATCH' 'Metadata match only; verify file hashes independently.'}
    else{Row 'VersionIdentity' 'UNKNOWN' 'Supply independently expected commit and version.'}
}else{
    foreach($c in @('Runtime','WebPayload','VersionIdentity')){Row $c 'BLOCKED' 'No safe active installation.'}
}
# Inventory process identity by full executable path; never export PIDs or command lines.
# A console Python process is only a candidate, not confirmed supervisor role.
$processRows=@()
$processRead=$false
if($active){
    try{
        $processRows=@(Get-CimInstance Win32_Process -Filter "Name='Crownlab.exe' OR Name='python.exe' OR Name='pythonw.exe'" -ErrorAction Stop)
        $processRead=$true
        $launcherPaths=@((Join-Path $root 'Crownlab.exe'),(Join-Path $active 'Crownlab.exe'))
        $pyPaths=@((Join-Path $root 'runtime\python\python.exe'),(Join-Path $active 'runtime\python\python.exe'),(Join-Path $active 'runtime\python\pythonw.exe'))
        $visible=@($processRows|Where-Object {$_.ExecutablePath -and $_.ExecutablePath -in ($launcherPaths+$pyPaths)})
        $unknown=@($processRows|Where-Object {!$_.ExecutablePath})
        if($visible.Count){Row 'SupervisorProcess' 'OBSERVED' 'Matching executable exists; role and readiness not proved.'}
        elseif($unknown.Count){Row 'SupervisorProcess' 'UNKNOWN' 'Some process paths inaccessible; inspect locally.'}
        else{Row 'SupervisorProcess' 'NOT OBSERVED' 'If app should be running, inspect startup and supervisor logs locally; do not kill processes.'}
    }catch{Row 'SupervisorProcess' 'UNKNOWN' 'Process query unavailable.'}
}else{Row 'SupervisorProcess' 'BLOCKED' 'No safe active installation.'}
if($StartupStatus -and $root){
    try{
        $s=Get-DeploymentItem $StartupStatus
        $base=$root.TrimEnd('\')+'\'
        if(!$s.FullName.StartsWith($base,[StringComparison]::OrdinalIgnoreCase) -or $s.Name -cnotmatch '^crownlab-health-[0-9a-f]{64}\.json$'){throw 'Unapproved status path'}
        $j=Read-DeploymentJson $s.FullName 65536
        if($j.error){Row 'Startup' 'FAIL' 'Child reported failure; inspect local logs without sharing raw content.'}
        elseif($j.ready -is [bool] -and $j.ready -and ($j.pid -is [int] -or $j.pid -is [long]) -and $j.pid -gt 0 -and $processRead -and $active -and @($processRows|Where-Object {$_.ProcessId -eq $j.pid -and $_.ExecutablePath -in $pyPaths}).Count -eq 1){Row 'Startup' 'OBSERVED' 'Marker and process match; actual GUI still requires visual confirmation.'}
        else{Row 'Startup' 'UNKNOWN' 'Marker does not establish current readiness.'}
    }catch{Row 'Startup' 'UNKNOWN' 'Startup marker unavailable or unsafe.'}
}else{Row 'Startup' 'UNKNOWN' 'Transient startup marker not supplied; absence is not a failure.'}
Row 'UI' $(switch($ObservedUI){'Blank'{'FAIL'}'Visible'{'OBSERVED'}default{'UNKNOWN'}}) 'Operator observation only; verify web payload and local console logs.'
Row 'Emulator' $(switch($ObservedEmulator){'Disconnected'{'FAIL'}'Connected'{'OBSERVED'}default{'UNKNOWN'}}) 'Check authorized MuMu Setup/ADB manually; no emulator or game command executed.'
try{
    $data=(Get-DeploymentItem $DataRoot $true).FullName
    foreach($pair in @(@('GlobalSettings','app_settings.json'),@('DeckSettings','royale_decks.json'),@('WindowSettings','crownlab_window.json'))){
        $status=JsonState (Join-Path $data $pair[1])
        Row $pair[0] $status 'JSON object shape only; preserve invalid original and use approved backup, no reset.'
    }
    $accountDir=Join-Path $data 'settings'
    if(Test-Path -LiteralPath $accountDir){
        $d=Get-DeploymentItem $accountDir $true
        $accountFiles=@(Get-ChildItem -LiteralPath $d.FullName -Filter '*.json' -File -Force | Select-Object -First 101)
        $bad=0
        foreach($file in ($accountFiles|Select-Object -First 100)){if((JsonState $file.FullName) -ne 'PRESENT'){$bad++}}
        Row 'AccountSettings' $(if($bad){'INVALID'}elseif($accountFiles.Count -gt 100){'UNKNOWN'}elseif($accountFiles.Count){'PRESENT'}else{'MISSING'}) 'Bounded shape check; no account names or contents exported.'
    }else{Row 'AccountSettings' 'MISSING' 'May be first launch; do not create settings automatically.'}
}catch{Row 'SettingsRoot' 'UNKNOWN' 'User-data root absent, inaccessible or unsafe; preserve it.'}
if($root){
    $jp=Join-Path $root 'crownlab-update-journal.json'
    if(Test-Path -LiteralPath $jp){
        try{
            $j=Read-DeploymentJson $jp 4096
            if($j.phase -cnotin @('staging','health','committed','rolled_back')){throw 'Unknown journal phase'}
            if($j.candidate -isnot [string] -or $j.candidate -cnotmatch '^v\d{1,6}\.\d{1,6}\.\d{1,6}-[0-9a-f]{16}$'){throw 'Invalid candidate'}
            if($null -ne $j.previous -and ($j.previous -isnot [string] -or $j.previous -cnotmatch '^v\d{1,6}\.\d{1,6}\.\d{1,6}-[0-9a-f]{16}$')){throw 'Invalid previous'}
            $previous=$root
            if($j.previous){$previous=(Get-DeploymentItem (Join-Path (Join-Path $root 'versions') $j.previous) $true).FullName}
            $prevOk=(HasFile (Join-Path $previous 'PACKAGE.json')) -and (HasFile (Join-Path $previous 'Crownlab.exe'))
            Row 'RollbackInventory' $(if($prevOk){'PRESENT'}else{'FAIL'}) 'Previous payload presence only; verify trusted hash before supported rollback.'
            $expectedActive=if($j.phase -eq 'committed'){$j.candidate}else{$j.previous}
            $expectedPath=if($expectedActive){Join-Path (Join-Path $root 'versions') $expectedActive}else{$root}
            if($j.phase -in @('staging','health')){Row 'UpdateJournal' 'REVIEW' 'Interrupted transaction possible; preserve both versions and obtain Agent 01 recovery guidance.'}
            elseif(!$active -or $active -ne $expectedPath){Row 'UpdateJournal' 'FAIL' 'Journal and active pointer differ; do not edit the pointer manually.'}
            else{Row 'UpdateJournal' 'PRESENT' 'Journal phase and pointer agree; actual update/rollback success not established.'}
        }catch{Row 'UpdateJournal' 'FAIL' 'Invalid journal or previous package unavailable; preserve files for review.'}
    }else{Row 'UpdateJournal' 'UNKNOWN' 'No journal observed; no update result inferred.'}
    foreach($name in @('crownlab-update.log','crownlab-supervisor-console.log','crownlab-child-console.log','crownlab-start.log')){
        Row ('Log:'+ $name) $(if(HasFile (Join-Path $root $name)){'PRESENT'}else{'MISSING'}) 'Existence only; review local contents yourself.'
    }
}
[pscustomobject]@{Schema=1;Checks=@($rows.ToArray());AutomaticRepair=$false;Readiness='NOT VERIFIED';ExportContainsRawLogs=$false} | ConvertTo-Json -Depth 5
