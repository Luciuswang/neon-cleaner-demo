# Run against a Development Windows stage (-Exe path\to\RiverCombat.exe)
# or the compiled editor module (-Editor [-UEPath ...]). No builds or UI.
# Add -Discover to require an exact Nearby() loopback match before Join.
[CmdletBinding(DefaultParameterSetName='Packaged')]
param(
    [Parameter(ParameterSetName='Packaged',Position=0)]
    [Alias('GameExe','PackagedExe')][string]$Exe,
    [Parameter(ParameterSetName='Editor',Mandatory)][switch]$Editor,
    [Parameter(ParameterSetName='Editor')][string]$UEPath=$env:NEON_UE_ROOT,
    [ValidateRange(1024,65535)][int]$Port=17965,
    [ValidateRange(30,900)][int]$TimeoutSeconds=240,
    [switch]$AllowNoRoster,
    [switch]$Discover
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest

$prefix=@()
if ($Editor) {
    if (!$UEPath) { $UEPath='C:\Program Files\Epic Games\UE_5.8' }
    $binary=Join-Path $UEPath 'Engine\Binaries\Win64\UnrealEditor.exe'
    $prefix=@(('"'+(Join-Path $PSScriptRoot 'RiverCombat.uproject')+'"'),'-game','-NoLiveCoding','-NoRestoreOpenAssetTabs')
} else {
    if (!$Exe) { $Exe=Join-Path $PSScriptRoot 'Saved\StagedBuilds\Windows' }
    $item=Get-Item -LiteralPath $Exe
    $stage=if ($item.PSIsContainer) { $item.FullName } else { $item.DirectoryName }
    # Bypass the bootstrapper. Process ownership, exit code and cleanup must
    # refer to the actual game, including when given the top-level shortcut.
    $inner=Join-Path $stage 'RiverCombat\Binaries\Win64\RiverCombat.exe'
    if (Test-Path -LiteralPath $inner -PathType Leaf) { $binary=$inner }
    elseif ($item.PSIsContainer) { $binary=Join-Path $stage 'Binaries\Win64\RiverCombat.exe' }
    elseif ($item.Directory.Name -eq 'Win64' -and $item.Name -eq 'RiverCombat.exe') { $binary=$item.FullName }
    else { throw 'Supply a Windows Development stage or its RiverCombat\Binaries\Win64\RiverCombat.exe.' }
}
if (!(Test-Path -LiteralPath $binary -PathType Leaf)) { throw "Missing executable $binary" }
$root=Join-Path $PSScriptRoot ('Saved\RiverChecks\Rooms-'+(Get-Date -Format yyyyMMdd-HHmmss-fff)+'-'+$PID)
New-Item -ItemType Directory -Path $root | Out-Null
Write-Host "Room check on loopback port $Port. Logs in $root"
$running=@{}
$logs=@{ host=(Join-Path $root 'host.log'); guest=(Join-Path $root 'guest.log') }
$bad='ROOM FAIL|Fatal error:|Assertion failed:|Ensure condition failed|LogRiver(?:RoomCheck|Match): Error:|TravelFailure:|NetworkFailure:'

function Start-RiverRoomProcess([string]$role) {
    $flags=$prefix+@('-nullrhi','-nosound','-nop4','-nosplash','-unattended','-NoCrashDialog',
        '-MULTIHOME=127.0.0.1','-ExecCmds="t.MaxFPS 60"','-FORCELOGFLUSH',('-abslog="'+$logs[$role]+'"'))
    if ($AllowNoRoster) { $flags+='-RiverRoomAllowNoRoster' }
    if ($role -eq 'host') { $flags+=@('-RiverRoomHost',"-port=$Port") }
    else {
        $flags+=@('-RiverRoomGuest',"-RiverRoomPort=$Port")
        if ($Discover) { $flags+='-RiverRoomDiscover' }
    }
    $proc=Start-Process -FilePath $binary -WorkingDirectory (Split-Path -Parent $binary) -ArgumentList $flags -WindowStyle Hidden -PassThru
    $running[$role]=$proc
    $null=$proc.Handle
    Write-Host "$role PID $($proc.Id)"
}

function Read-RiverRoomLog([string]$role) {
    $file=$logs[$role]
    if (!(Test-Path -LiteralPath $file)) { return '' }
    $data=[string](Get-Content -LiteralPath $file -Raw)
    if ($data -match $bad) { throw "$role reported $($Matches[0]). Inspect $file" }
    return $data
}

function Wait-RiverRoomProcesses([switch]$UntilReady) {
    $timer=[Diagnostics.Stopwatch]::StartNew()
    while ($timer.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        $complete=$true
        foreach ($role in $running.Keys) {
            $proc=$running[$role]
            $ended=$proc.HasExited
            [string]$data=Read-RiverRoomLog $role
            if ($null -eq $data) { $data='' }
            if ($ended) {
                if ($UntilReady -or $proc.ExitCode -ne 0 -or !$data.Contains("ROOM $role PASS")) {
                    throw "$role exited prematurely or failed ($($proc.ExitCode)). Inspect $($logs[$role])"
                }
            } else {
                $complete=$false
                if ($UntilReady -and $data.Contains('ROOM host READY waiting=1 people=1 bots=0')) { return }
            }
        }
        if ($complete) { return }
        Start-Sleep -Milliseconds 250
    }
    throw "Room check timed out. Inspect $root"
}

try {
    Start-RiverRoomProcess 'host'
    Wait-RiverRoomProcesses -UntilReady
    Start-RiverRoomProcess 'guest'
    Wait-RiverRoomProcesses
    $distinct=$true
    foreach ($role in 'host','guest') {
        $data=Read-RiverRoomLog $role
        $required=@('STANDALONE','JOINED waiting=1 people=2 bots=0','SWITCHED startDenied=1 hostSeat=0',
            'LIVE seats=8 people=2 bots=6','PASS')
        if ($role -eq 'host') { $required+=@('MANUAL_START','REFILL people=1 bots=7') }
        else { $required+=@('REQUEST_START_AS_VISITOR','SWITCH_BACK','RETURNED') }
        foreach ($event in $required) {
            if (!$data.Contains("ROOM $role $event")) { throw "Missing $role $event in $root" }
        }
        if ($Discover -and $role -eq 'guest') {
            $found=$data.IndexOf("ROOM guest DISCOVERY address=127.0.0.1:$Port matched=1",[StringComparison]::Ordinal)
            $joined=$data.IndexOf('ROOM guest STANDALONE Join',[StringComparison]::Ordinal)
            if ($found -lt 0 -or $joined -le $found) { throw "Missing exact Nearby match before Join in $root" }
        }
        if (!$data.Contains('ROOM LOOKS host=1 guest=0')) {
            if (!$AllowNoRoster -or !$data.Contains('ROOM LOOKS host=-1 guest=-1')) {
                throw "Appearance verification failed for $role in $root"
            }
            $distinct=$false
        }
    }
    $appearance=if ($distinct) { 'distinct replicated appearances' } else { 'SKIP appearances (no roster)' }
    $route=if ($Discover) { "Nearby 127.0.0.1:$Port before Join" } else { 'direct' }
    Write-Host "PASS Rooms | standalone Host/Join ($route) | waiting without bots | host seat 0 | visitor start denied and switched twice | $appearance | manual start 2+6 | Leave to lobby | refill 1+7 | $root"
} finally {
    # Only process handles returned by this run. Never enumerate processes by name.
    foreach ($proc in $running.Values) {
        try {
            if (!$proc.HasExited) {
                $proc.Kill()
                if (!$proc.WaitForExit(10000)) { Write-Warning "Timed out closing room probe $($proc.Id)" }
            }
        } catch { Write-Warning "Room probe cleanup: $_" }
        finally { $proc.Dispose() }
    }
}
