# Headless game logic probe. Use Render-NeonOffscreen.ps1 for visual checks.
param(
    [ValidateSet('Round','Match','Network')][string]$Mode='Match',
    [string]$Stage,
    [string]$UEPath=$env:NEON_UE_ROOT,
    [ValidateRange(1024,65535)][int]$Port=17964
)
$ErrorActionPreference='Stop'
if (!$UEPath) { $UEPath='C:\Program Files\Epic Games\UE_5.8' }
$engine=Join-Path $UEPath 'Engine\Binaries\Win64\UnrealEditor.exe'
$project=Join-Path $PSScriptRoot 'RiverPrint.uproject'
if ($Stage) {
    $engine=Join-Path $Stage 'RiverPrint\Binaries\Win64\RiverPrint.exe'
    if (!(Test-Path -LiteralPath $engine -PathType Leaf)) { throw "Missing development executable $engine" }
}
$root=Join-Path $PSScriptRoot ('Saved\RiverChecks\'+$Mode+'-'+(Get-Date -Format yyyyMMdd-HHmmss-fff))
New-Item -ItemType Directory -Path $root | Out-Null
$map='/Game/RiverAstra/L_RiverVillage_Astra'
function Start-RiverProbe([string]$name,[string]$url,[string[]]$flags) {
    $log=Join-Path $root "$name.log"
    $argv=@(('"'+$project+'"'),$url,'-game','-nullrhi','-nosound','-nop4','-nosplash','-unattended','-RiverCheck','-RiverReady',
        '-NoCrashDialog','-NoRestoreOpenAssetTabs','-NoLiveCoding',('-abslog="'+$log+'"'))+$flags
    if ($Stage) { $argv=$argv[1..($argv.Count-1)] }
    $p=Start-Process -FilePath $engine -WorkingDirectory (Split-Path -Parent $engine) -ArgumentList $argv -WindowStyle Hidden -PassThru
    $null=$p.Handle
    Write-Host "$name PID $($p.Id) $log"
    return $p
}
function Confirm-RiverProbe($process,[string]$name) {
    $log=Join-Path $root "$name.log"
    if (!$process.WaitForExit(480000)) { throw "UE check timed out. Inspect $log" }
    $data=Get-Content -LiteralPath $log -Raw
    $data -split '\r?\n' | Where-Object {$_ -match 'LogRiverCheck:.*(BEGIN |END |OPENING )|LogRiverMatch:.*phase=|Fatal error:|Error: .*River'} | Select-Object -Last 16 | Write-Host
    if($process.ExitCode -ne 0 -or $data -match 'Fatal error:|Assertion failed:|Ensure condition failed|TravelFailure|LogRiverMatch: Error:' -or $data -notmatch 'LogRiverCheck:.*END .*count=8 mask=255 .*mouse=1' -or $data -notmatch 'STATE .*phase=4 ') {throw "Incomplete UE game check at $log"}
    return $data
}
if($Mode -eq 'Network') {
    $net=@('-RiverNetworkTest','-MULTIHOME=127.0.0.1','-ExecCmds="t.MaxFPS 60"','-seconds=125')
    $hostProc=Start-RiverProbe 'listen' ($map+'?listen') ($net+@("-port=$Port"))
    $ready=$false
    for($i=0;$i -lt 600 -and !$hostProc.HasExited;$i++) {
        if((Test-Path "$root\listen.log") -and (Select-String -LiteralPath "$root\listen.log" -Pattern 'GameNetDriver.*listening on port|LogRiverCheck:.*BEGIN' -Quiet)) { $ready=$true;break }
        Start-Sleep -Milliseconds 250
    }
    if (!$ready) {throw "Listen start failed. Inspect $root"}
    $peer=Start-RiverProbe 'client' ("127.0.0.1:"+$Port) $net
    $client=Confirm-RiverProbe $peer 'client'
    $server=Confirm-RiverProbe $hostProc 'listen'
    if ((Test-Path -LiteralPath "$PSScriptRoot\Content\LocalRoster\SK_R02.uasset") -and
       ($client -notmatch 'ROSTER_NET synced=1 host=1 peer=0' -or $server -notmatch 'ROSTER_NET synced=1 host=1 peer=0')) {
        throw 'Lobby appearance choice not replicated to both peers'
    }
    if($server -notmatch 'phase=4 .*count=2 mask=3 people=2' -or $server -notmatch 'phase=0 .*count=8 mask=255 people=2' -or
       $server -notmatch 'peer=1 refill=1' -or $client -notmatch 'END seat=1 .*people=2 .*fired=1 .*loaded=1 .*peer=1') {throw 'Join, controls or refill missing'}
} else {
    $flags=@('-benchmark','-UseFixedTimeStep','-FPS=60','-seconds=860')
    if ($Mode -eq 'Match') {$flags+='-RiverFull'}
    $solo=Start-RiverProbe 'solo' $map $flags
    $data=Confirm-RiverProbe $solo 'solo'
    if(([regex]::Matches($data,'blocked=0 floor=1')).Count -ne 8 -or $data -notmatch 'OPENING clear=0 pairs=16' -or
       $data -notmatch 'phase=4 .*count=1 mask=1 people=1' -or $data -notmatch 'people=1 .*fired=1 .*reloading=1 loaded=1' -or
       $data -notmatch 'Elimination seat=') {throw 'Spawn, input or elimination regression'}
    if($Mode -eq 'Match' -and ($data -notmatch 'restart=1' -or $data -notmatch 'phase=\w+ .*?(west=5|east=5)')) {throw 'Match did not finish and restart'}
}
Write-Host "PASS $Mode $root"
