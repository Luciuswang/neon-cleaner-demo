# Eight concurrent packaged Win64 Development instances. No editor or build step.
[CmdletBinding()]
param(
    [Parameter(Position=0)][Alias('GameExe','PackagedExe')][string]$Exe,
    [ValidateRange(1024,65535)][int]$Port=17966,
    [ValidateRange(30,180)][int]$TimeoutSeconds=120
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if (!$Exe) { $Exe=Join-Path $PSScriptRoot 'Saved\StagedBuilds\Windows' }
$item=Get-Item -LiteralPath $Exe
if (!$item.PSIsContainer -and $item.Name -ne 'RiverPrint.exe') { throw 'Expected a Win64 Development RiverPrint.exe.' }
$stage=if ($item.PSIsContainer) { $item.FullName } else { $item.DirectoryName }
# Launch the game binary directly, never its bootstrapper or a development tree.
$binary=$null
foreach ($relative in 'RiverPrint\Binaries\Win64\RiverPrint.exe','Binaries\Win64\RiverPrint.exe','RiverPrint.exe') {
    $candidate=Join-Path $stage $relative
    if (!(Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
    $file=Get-Item -LiteralPath $candidate
    if ($file.Directory.Name -eq 'Win64' -and $file.Directory.Parent.Name -eq 'Binaries' -and
        (Test-Path -LiteralPath (Join-Path $file.Directory.Parent.Parent.FullName 'Content\Paks') -PathType Container)) {
        $binary=$file.FullName
        break
    }
}
if (!$binary) { throw 'Supply a packaged Windows Development stage or its RiverPrint.exe.' }
# Keep eight simultaneous forced-flush logs off the potentially slow source drive.
$root=Join-Path ([IO.Path]::GetTempPath()) ('RiverPrintChecks\FullRoom-'+(Get-Date -Format yyyyMMdd-HHmmss-fff)+'-'+$PID)
New-Item -ItemType Directory -Path $root | Out-Null
$sync=Join-Path $root 'crowd'
$running=@{}
$bad='CROWD FAIL|Fatal error:|Assertion failed:|Ensure condition failed|LogRiver(?:RoomCheck|Match): Error:|TravelFailure:|NetworkFailure:'
$timer=[Diagnostics.Stopwatch]::StartNew()
Write-Host "Full room on 127.0.0.1:$Port. Logs in $root"

function Start-RiverCrowdMember([string]$name) {
    $log=Join-Path $root "$name.log"
    $flags=@('-nullrhi','-NoSound','-NoAudio','-NoSplash','-NoCrashDialog','-unattended','-nop4',
        '-MULTIHOME=127.0.0.1','-ExecCmds="t.MaxFPS 20"','-NoLogTimes','-FORCELOGFLUSH',
        ('-abslog="'+$log+'"'),('-RiverCrowdSync="'+$sync+'"'))
    if ($name -eq 'host') { $flags+=@('-RiverCrowdHost',"-port=$Port") }
    else { $flags+=@('-RiverCrowdGuest',"-RiverRoomPort=$Port") }
    $proc=Start-Process -FilePath $binary -WorkingDirectory (Split-Path -Parent $binary) -ArgumentList $flags -WindowStyle Hidden -PassThru
    $running[$name]=$proc
    $null=$proc.Handle
    Write-Host "$name PID $($proc.Id)"
}

function Read-RiverCrowdLog([string]$name) {
    $file=Join-Path $root "$name.log"
    if (!(Test-Path -LiteralPath $file)) { return '' }
    $data=[string](Get-Content -LiteralPath $file -Raw)
    if ($data -match $bad) { throw "$name reported $($Matches[0]). Inspect $file" }
    return $data
}

function Wait-RiverCrowdStage([string]$phase) {
    # One shared timeout for the entire run, including startup and shutdown.
    while ($timer.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        $complete=$true
        $mask=0
        foreach ($name in $running.Keys) {
            $isHost=$name -eq 'host'
            $role=if ($isHost) { 'host' } else { 'guest' }
            $proc=$running[$name]
            $ended=$proc.HasExited
            # On first creation an empty log can stream no pipeline item yet.
            [string]$data=Read-RiverCrowdLog $name
            if ($null -eq $data) { $data='' }
            $mayExit=$phase -eq 'hostExit' -or ($phase -eq 'guestExit' -and !$isHost)
            if ($ended -and (!$mayExit -or $proc.ExitCode -ne 0)) {
                throw "$name exited unexpectedly during $phase ($($proc.ExitCode)). Inspect $root"
            }
            if ($phase -eq 'ready') {
                if (!$data.Contains('CROWD host READY seat=0')) { $complete=$false }
                continue
            }
            if ($data -notmatch "CROWD $role WAITING seat=([0-7]) mask=255 humans=8 bots=0") {
                if ($ended) { throw "$name missing waiting snapshot" }
                $complete=$false
                continue
            }
            $seat=[int]$Matches[1]
            $bit=1 -shl $seat
            if (($seat -eq 0) -ne $isHost -or ($mask -band $bit)) { throw "Duplicate or invalid seat $seat for $name" }
            $mask=$mask -bor $bit
            if ($phase -eq 'waiting') { continue }
            if (!$data.Contains("CROWD $role PASS LIVE seat=$seat mask=255 humans=8 bots=0")) {
                if ($ended) { throw "$name missing Live verification" }
                $complete=$false
                continue
            }
            if ($isHost -and ($data -notmatch 'CROWD host START stableMs=(\d+)' -or [int]$Matches[1] -lt 2000)) {
                throw 'Host started without two stable seconds'
            }
            if ($mayExit -and !$ended) { $complete=$false }
        }
        if ($complete -and ($phase -eq 'ready' -or $mask -eq 255)) { return }
        Start-Sleep -Milliseconds 250
    }
    throw "Full room timed out during $phase. Inspect $root"
}

try {
    Start-RiverCrowdMember 'host'
    Wait-RiverCrowdStage 'ready'
    foreach ($i in 1..7) {
        Start-RiverCrowdMember "guest$i"
        Start-Sleep -Milliseconds 200
    }
    Wait-RiverCrowdStage 'waiting'
    New-Item -ItemType File -Path "$sync.start" | Out-Null
    Wait-RiverCrowdStage 'live'
    New-Item -ItemType File -Path "$sync.guests" | Out-Null
    Wait-RiverCrowdStage 'guestExit'
    New-Item -ItemType File -Path "$sync.host" | Out-Null
    Wait-RiverCrowdStage 'hostExit'
    Write-Host "PASS FullRoom | 8 unique human seats in waiting and Live | stable >=2s | host start | 0 bots | 8 clean exits | $root"
} finally {
    # Failure only. Limit cleanup to the exact process handles launched here.
    foreach ($proc in $running.Values) {
        try {
            if (!$proc.HasExited) { $proc.Kill() }
        } catch { Write-Warning "Full room cleanup failed for PID $($proc.Id): $_" }
    }
    foreach ($proc in $running.Values) {
        try {
            if (!$proc.WaitForExit(5000)) { Write-Warning "Still closing PID $($proc.Id)" }
        } finally { $proc.Dispose() }
    }
}
