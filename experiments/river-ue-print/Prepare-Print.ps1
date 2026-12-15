# Copy only required content from an already prepared RiverCombat checkout.
[CmdletBinding()]
param([string]$UEPath=$env:NEON_UE_ROOT, [switch]$VerifyOnly)
$ErrorActionPreference='Stop'
if (!$UEPath) { $UEPath='C:\Program Files\Epic Games\UE_5.8' }
$src=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\river-ue-combat'))
$dst=Join-Path $PSScriptRoot 'Content'
$base=Join-Path $src 'Content'
$project=Join-Path $PSScriptRoot 'RiverPrint.uproject'
$level='RiverAstra\L_RiverVillage_Astra.umap'
$expected='5FFDAA0E5786151038F5134013D4422E75129AAD70177E04D0DB541E709F99EC'
if ((Get-FileHash -LiteralPath (Join-Path $base $level)).Hash -ne $expected) {throw 'Base map has changed. Review source before copying.'}
$count=0
foreach ($dir in 'Characters','LocalRoster','RiverArt','RiverAstra','RiverConcept','RiverFX','RiverNative','Weapons') {
    $folder=Join-Path $base $dir
    if (!(Test-Path -LiteralPath $folder)) {throw "Missing prepared content: $dir"}
    foreach ($item in Get-ChildItem -LiteralPath $folder -Recurse -File) {
        $relative=$item.FullName.Substring($base.Length+1)
        $target=Join-Path $dst $relative
        if (!(Test-Path -LiteralPath $target)) {
            if ($VerifyOnly) {throw "Missing $relative"}
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
            [IO.File]::Copy($item.FullName,$target,$false)
        }
        if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $item.FullName).Hash) { throw "Preserving changed asset: $relative" }
        ++$count
    }
}
Write-Output "Verified $count shared files. Layout $expected"
if ($VerifyOnly) {return}
& "$UEPath\Engine\Build\BatchFiles\Build.bat" RiverPrintEditor Win64 Development "-Project=$project" -WaitMutex -NoHotReloadFromIDE -NoUBA -MaxParallelActions=5
if ($LASTEXITCODE) { throw 'Editor build failed' }
$log=Join-Path $PSScriptRoot 'Saved\RiverPrintMaterial.log'
$argsUE=@(('"'+$project+'"'),'-run=pythonscript',('-script="'+$PSScriptRoot+'\BuildPrint.py"'),'-nop4','-unattended','-nullrhi','-nosplash','-nosound','-NoLiveCoding',('-abslog="'+$log+'"'))
$proc=Start-Process -FilePath "$UEPath\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" -WindowStyle Hidden -PassThru -ArgumentList $argsUE
$null=$proc.Handle
$proc.WaitForExit()
$sha=(Get-FileHash -LiteralPath "$PSScriptRoot\Woodcut.ush").Hash.ToLowerInvariant()
if ($proc.ExitCode -ne 0 -or !(Select-String -Path $log -Quiet -SimpleMatch "RiverPrint material ready $sha")) {throw "Inspect $log"}
Write-Output "RiverPrint prepared. Material $sha"
