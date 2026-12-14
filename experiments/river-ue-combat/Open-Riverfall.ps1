# Local native UE entry. Defaults to a private solo session.
[CmdletBinding(DefaultParameterSetName='Solo')]
param(
    [Parameter(ParameterSetName='Listen')][switch]$Listen,
    [Parameter(ParameterSetName='Client',Mandatory=$true)][System.Net.IPAddress]$Connect,
    [Parameter(ParameterSetName='Editor')][switch]$Editor,
    [Parameter(ParameterSetName='Prepare')][switch]$BuildOnly,
    [ValidateRange(1024,65535)][int]$Port=7777,
    [string]$UEPath=$env:NEON_UE_ROOT
)
$ErrorActionPreference='Stop'
if (!$UEPath) {$UEPath='C:\Program Files\Epic Games\UE_5.8'}
$ue=Join-Path $UEPath 'Engine\Binaries\Win64\UnrealEditor.exe'
$project=Join-Path $PSScriptRoot 'RiverCombat.uproject'
$module=Join-Path $PSScriptRoot 'Binaries\Win64\UnrealEditor-RiverCombat.dll'
$map='/Game/RiverAstra/L_RiverVillage_Astra'
if(!(Test-Path -LiteralPath $ue)){throw 'UE 5.8 not found. Supply -UEPath.'}
if ($Connect -and $Connect.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) {throw 'Use the IPv4 address of your host.'}
$marker=Join-Path $PSScriptRoot 'Saved\RiverStaged.txt'
$level=Join-Path $PSScriptRoot 'Content\RiverAstra\L_RiverVillage_Astra.umap'
if ($BuildOnly -or !(Test-Path -LiteralPath $marker) -or !(Test-Path -LiteralPath $level) -or
    !(Test-Path -LiteralPath "$PSScriptRoot\Content\Characters\Mannequins\Meshes\SKM_Manny_Simple.uasset") -or
    !(Test-Path -LiteralPath "$PSScriptRoot\Content\Weapons\Rifle\Meshes\SKM_Rifle.uasset")) {
    & python (Join-Path $PSScriptRoot 'Prepare.py') $UEPath
    if($LASTEXITCODE -ne 0){throw 'Failed to stage assets. The source map was not edited.'}
}
$needsBuild=!(Test-Path -LiteralPath $module)
if (!$needsBuild) {
    $stamp=(Get-Item -LiteralPath $module).LastWriteTimeUtc
    $newer=@(Get-ChildItem -LiteralPath "$PSScriptRoot\Source" -Recurse -File | Where-Object {$_.LastWriteTimeUtc -gt $stamp})
    $needsBuild=($newer.Count -gt 0 -or (Get-Item -LiteralPath $project).LastWriteTimeUtc -gt $stamp)
}
if ($needsBuild -or $BuildOnly) {
    & (Join-Path $UEPath 'Engine\Build\BatchFiles\Build.bat') RiverCombatEditor Win64 Development "-Project=$project" -WaitMutex -NoHotReloadFromIDE -MaxParallelActions=6 -NoUBA
    if($LASTEXITCODE -ne 0){throw 'Compilation failed. Check the UE 5.8 compiler and SDK.'}
}
if ($BuildOnly){return}
$entry=$map
if ($Listen) {$entry+='?listen'}
if ($Connect) {$entry=$Connect.ToString()+':'+$Port}
$argv=@(('"'+$project+'"'),$entry,'-nop4','-nosplash','-NoRestoreOpenAssetTabs','-NoLiveCoding')
if (!$Editor) {
    $argv+=@('-game','-windowed','-ResX=1600','-ResY=900','-RiverReady')
    if ($Listen) { $argv+="-port=$Port" }
}
# Intentional interactive window. No focus change to the source art editor.
$p=Start-Process -FilePath $ue -ArgumentList $argv -WindowStyle Normal -PassThru
Write-Host "Riverfall process $($p.Id). Enter starts the round when ready."
