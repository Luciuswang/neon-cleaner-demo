# Make a disposable, short-path cook project from a fully prepared editor checkout.
[CmdletBinding()]
param([string]$UEPath=$env:NEON_UE_ROOT)
$ErrorActionPreference='Stop'
if (!$UEPath) { $UEPath='C:\Program Files\Epic Games\UE_5.8' }
$tool=Join-Path $UEPath 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
if (!(Test-Path -LiteralPath $tool -PathType Leaf)) {throw 'UE editor commandlet missing'}
$report=Get-Content -LiteralPath "$PSScriptRoot\Saved\PrintAudit.json" -Raw | ConvertFrom-Json
if ($report.materials -ne 101 -or $report.scene_slots -ne 1403) {throw 'Run Prepare-Print.ps1 and inspect audit'}
$base=Join-Path $env:LOCALAPPDATA ('Riverfall\Cook-'+(Get-Date -Format 'yyMMdd-HHmmss-fff'))
$dest=Join-Path $base 'RiverPrint'
if (Test-Path -LiteralPath $base) {throw 'Use a fresh directory'}
New-Item -ItemType Directory -Path "$dest\Content","$dest\Saved","$dest\Binaries\Win64" | Out-Null
foreach ($part in 'Source','Config','RiverPrint.uproject','PrepareWindowsCook.py','VerifyDelivery.py','Playtest.zh-CN.md',
         'Package-Riverfall.ps1','Run-Checks.ps1','Test-FullRoom.ps1','Test-Rooms.ps1') {
    Copy-Item -LiteralPath "$PSScriptRoot\$part" -Destination $dest -Recurse
}
foreach ($file in 'UnrealEditor-RiverCombat.dll','UnrealEditor.modules','RiverPrintEditor.target') {
    Copy-Item -LiteralPath "$PSScriptRoot\Binaries\Win64\$file" -Destination "$dest\Binaries\Win64"
}
foreach ($folder in 'Characters','LocalRoster','RiverArt','RiverAstra','RiverConcept','RiverFX','RiverNative','Weapons','RiverPrint') {
    Copy-Item -LiteralPath "$PSScriptRoot\Content\$folder" -Destination "$dest\Content" -Recurse
}
if ((Get-FileHash -LiteralPath "$dest\Content\RiverAstra\L_RiverVillage_Astra.umap").Hash -ne '5FFDAA0E5786151038F5134013D4422E75129AAD70177E04D0DB541E709F99EC') {
    throw 'Unexpected base map in isolated cook project'
}
New-Item -ItemType File -Path "$dest\Saved\IsolatedPrintCook.flag" | Out-Null
$log=Join-Path $dest 'Saved\VerifyCanopy.log'
$arguments=@(('"'+$dest+'\RiverPrint.uproject"'),'-run=pythonscript',('-script="'+$dest+'\PrepareWindowsCook.py"'),
             '-nop4','-unattended','-nullrhi','-nosplash','-nosound','-NoLiveCoding',('-abslog="'+$log+'"'))
$job=Start-Process -FilePath $tool -ArgumentList $arguments -WorkingDirectory $dest -WindowStyle Hidden -PassThru
$null=$job.Handle
$job.WaitForExit()
if ($job.ExitCode -ne 0 -or @(Select-String -LiteralPath $log -SimpleMatch 'NANITE VERIFIED /Game/').Count -ne 2) {throw "Inspect $log"}
Write-Output $dest
