# Private development build. Never place staged games or mobile archives under Content.
[CmdletBinding()]
param(
    [ValidateSet('Win64','Android','IOS')][string]$Platform='Win64',
    [string]$UEPath=$env:NEON_UE_ROOT,
    [string]$OutputDirectory,
    [switch]$SkipEditorBuild,
    [switch]$ReuseCook
)
$ErrorActionPreference='Stop'
if (!$UEPath) { $UEPath='C:\Program Files\Epic Games\UE_5.8' }
$engine=Join-Path $UEPath 'Engine'
$uat=Join-Path $engine 'Build\BatchFiles\RunUAT.bat'
$project=Join-Path $PSScriptRoot 'RiverCombat.uproject'
if (!$OutputDirectory) {
    $OutputDirectory=Join-Path $PSScriptRoot ("Saved\PrivateBuilds\{0}-{1}" -f $Platform,(Get-Date -Format yyyyMMdd-HHmmss))
}
$archive=[IO.Path]::GetFullPath($OutputDirectory)
foreach($file in @($uat,$project,(Join-Path $PSScriptRoot 'Content\RiverAstra\L_RiverVillage_Astra.umap'))) {
    if(!(Test-Path -LiteralPath $file -PathType Leaf)) {throw "Missing $file"}
}
if ((Test-Path -LiteralPath $archive) -and (Get-ChildItem -Force -LiteralPath $archive | Select-Object -First 1)) {
    throw 'Use a fresh private archive directory. Existing builds are never replaced.'
}
if (!$SkipEditorBuild) {
    & (Join-Path $engine 'Build\BatchFiles\Build.bat') RiverCombatEditor Win64 Development "-Project=$project" -WaitMutex -NoHotReloadFromIDE -NoUBA -MaxParallelActions=5
    if ($LASTEXITCODE) { throw "Editor build failed ($LASTEXITCODE)" }
}
$flags=@('BuildCookRun',"-project=$project",'-nop4','-unattended','-nocompileuat','-skipbuildeditor','-utf8output',
    "-platform=$Platform",'-clientconfig=Development','-build','-map=/Game/RiverAstra/L_RiverVillage_Astra',
    '-stage','-pak','-iostore','-compressed','-nodebuginfo','-package','-archive',"-archivedirectory=$archive",'-UbtArgs=-NoUBA -MaxParallelActions=5')
if ($ReuseCook) { $flags+='-skipcook' } else { $flags+='-cook' }
if ($Platform -eq 'Android') { $flags+='-cookflavor=ASTC' }
if ($Platform -eq 'IOS') { Write-Host 'Requires a configured remote Mac with Xcode, signing identities and matching provisioning profile.' }
& $uat @flags
if ($LASTEXITCODE) {throw "BuildCookRun $Platform failed ($LASTEXITCODE)"}
$pattern=@{Win64='RiverCombat.exe';Android='*.apk';IOS='*.ipa'}[$Platform]
$found=@(Get-ChildItem -LiteralPath $archive -Filter $pattern -Recurse -File)
if (!$found.Count) { throw "No $pattern in $archive" }
$found | Select-Object FullName,Length
