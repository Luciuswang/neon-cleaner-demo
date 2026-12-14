# Open the native, already authored sibling. No map regeneration or saving.
param([string]$UEPath = $env:NEON_UE_ROOT, [switch]$Explore)
$ErrorActionPreference = 'Stop'
if (-not $UEPath) { $UEPath = 'C:\Program Files\Epic Games\UE_5.8' }
$editor = Join-Path $UEPath 'Engine\Binaries\Win64\UnrealEditor.exe'
$project = Join-Path $PSScriptRoot 'RiverArt.uproject'
$level = '/Game/RiverAstra/L_RiverVillage_Astra'
$file = Join-Path $PSScriptRoot 'Content\RiverAstra\L_RiverVillage_Astra.umap'
if (!(Test-Path -LiteralPath $editor)) { throw 'UE 5.8 required. Supply -UEPath.' }
if (!(Test-Path -LiteralPath $file) -or (Get-Item -LiteralPath $file).Length -lt 10000) {
    throw 'Missing native map. Run git lfs pull in the project first.'
}
$arguments = @($project,$level,'-NoRestoreOpenAssetTabs','-nosplash','-nop4')
if ($Explore) { $arguments += @('-game','-windowed','-ResX=1600','-ResY=900') }
& $editor @arguments
