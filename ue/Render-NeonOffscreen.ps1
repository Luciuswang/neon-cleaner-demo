param(
    [ValidateSet('Default','Side','Rear','Hands','HandsRight','Establishing','Bridge','RiverArt','RiverVillage','RiverConcept','RiverAstra','RiverCombat','LinXia')]
    [string]$View = 'Side',
    [ValidateSet('Build','Verify','Compare','Motion','Play')][string]$RiverPass = 'Build',
    [ValidateSet('Off','Baseline','Check','Sequence','Roster')][string]$CombatFX = 'Off',
    [switch]$RiverTouchPreview,
    [switch]$RiverMobilePreview,
    [switch]$RiverSurfaceOnly,
    [switch]$RiverStudy,
    [ValidateSet('Combat','Print','Original','Switch')][string]$RiverEdition='Combat',
    [string]$RiverPrintExe='',
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [string]$CaptureId = 'neon-offscreen',
    [ValidateRange(1,1800)][int]$Frames = 360,
    [switch]$RealtimeProfile,
    [switch]$ShowEditor,
    [switch]$ReferenceArtPass,
    [string]$FfmpegPath = '',
    [string]$UEPath = $env:NEON_UE_ROOT
)
$ErrorActionPreference = 'Stop'
if ($RiverMobilePreview -and (!$RiverTouchPreview -or $RiverPrintExe -or $RiverEdition -eq 'Combat')) { throw 'Mobile preview needs the Print editor and the touch flag' }
if ($RiverTouchPreview -and ($View -ne 'RiverCombat' -or $CombatFX -ne 'Roster')) { throw 'RiverTouchPreview requires the RiverCombat roster pass.' }
if ($View -ne 'RiverCombat' -and $CombatFX -ne 'Off') { throw 'CombatFX requires -View RiverCombat.' }
if (-not $UEPath) { $UEPath = 'C:\Program Files\Epic Games\UE_5.8' }
if ($View -notin 'RiverConcept','RiverAstra','RiverCombat' -and (Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue)) { throw 'UE work is serialized; finish the existing UE process first.' }
$OutputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $OutputDirectory) { throw 'A fresh evidence directory is required; existing evidence is never overwritten.' }
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
if ($View -eq 'LinXia') {
    $base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    $uproject=Join-Path $base '.local/lx-actor/Studio/LinXia.uproject'
    $script=Join-Path $base 'tools/lx_actor/stage.py'
    $engine=Join-Path $UEPath 'Engine/Binaries/Win64/UnrealEditor.exe'
    $log=Join-Path $OutputDirectory 'editor.log'
    if (!(Test-Path -LiteralPath $uproject)) {throw 'Set up the private Lin Xia editor project first.'}
    $env:LX_OUT=$OutputDirectory
    $argsUE=@(('"'+$uproject+'"'),'/Engine/Maps/Entry','-RenderOffscreen','-NoSplash','-unattended','-NoSound','-NoP4','-NoLiveCoding','-NoRestoreOpenAssetTabs','-NoAutoSave','-NoSteam','-NoCrashDialog','-ResX=960','-ResY=720',('-abslog="'+$log+'"'),('-ExecCmds="py '+$script.Replace('\','/')+'"'))
    $p=Start-Process -FilePath $engine -ArgumentList $argsUE -WindowStyle Hidden -PassThru
    $null=$p.Handle
    if (!$p.WaitForExit(3600000)) {throw "Lin Xia editor timeout, inspect $log"}
    if ($p.ExitCode -ne 0 -or !(Test-Path (Join-Path $OutputDirectory 'complete.json'))) {throw "Incomplete portrait stage, inspect $log"}
    return
}
if ($View -eq 'RiverCombat') {
    $root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    $primary=Join-Path $root 'experiments\river-ue-art\RiverArt.uproject'
    $game=Join-Path $root 'experiments\river-ue-combat\RiverCombat.uproject'
    if ($CombatFX -eq 'Baseline') { $game=Join-Path $root '.local\river-fx-1214\baseline\RiverCombat.uproject' }
    $engine=Join-Path $UEPath 'Engine\Binaries\Win64\UnrealEditor.exe'
    if ($RiverEdition -ne 'Combat') {
        if ($CombatFX -ne 'Roster') { throw 'Print edition requires the roster test' }
        $game=Join-Path $root 'experiments\river-ue-print\RiverPrint.uproject'
    }
    if ($RiverPrintExe -and ($RiverEdition -eq 'Combat' -or [IO.Path]::GetFileName($RiverPrintExe) -ne 'RiverPrint.exe')) {throw 'Use a RiverPrint development executable for Print tests only'}
    $mutex=[Threading.Mutex]::new($false,'Local\NeonRiverConcept1211')
    if (!$mutex.WaitOne(0)) {throw 'An isolated UE render is already active'}
    try {
        foreach ($proc in Get-CimInstance Win32_Process -Filter "Name LIKE 'UnrealEditor%'") {
            if ("$($proc.CommandLine)".Replace('/','\') -notlike "*`"$primary`"*") {
                throw "Unknown or active test process $($proc.ProcessId). Finish that game before rendering."
            }
        }
        $argv=@("`"$game`"",'/Game/RiverAstra/L_RiverVillage_Astra','-game','-RenderOffscreen','-ResX=1600','-ResY=900','-ForceRes',
            '-nosound','-nosplash','-nop4','-unattended','-NoLiveCoding','-RiverCheck','-RiverReady','-UseFixedTimeStep','-FPS=30','-seconds=38',
            "-RiverFrames=`"$OutputDirectory`"","-abslog=`"$(Join-Path $OutputDirectory 'runtime.log')`"")
        if ($CombatFX -eq 'Roster') {
            $argv+='-RiverWardrobe'
            if ($RiverTouchPreview) { $argv+='-RiverTouch' }
        }
        elseif ($CombatFX -ne 'Off') {
            $argv=@($argv | Where-Object {$_ -ne '-RiverReady'}) + @('-RiverFeedback')
            if ($CombatFX -eq 'Sequence') { $argv+='-FeedbackSequence' }
        }
        if ($RiverMobilePreview) { $argv+=@('-FeatureLevelES31','-MobilePreview','-RiverTapCheck') }
        if ($RiverEdition -eq 'Original') { $argv += '-RiverOriginal' }
        if ($RiverEdition -in 'Print','Switch') { $argv += '-RiverInk' }
        if ($RiverEdition -eq 'Switch') { $argv += '-RiverToggleCheck' }
        if ($RiverStudy) {
            if ($RiverPrintExe -or $RiverEdition -eq 'Combat') {throw 'The print study level is editor-only'}
            $argv[1]='/Game/RiverStudies/L_RiverVillage_Print'
        }
        if ($RiverSurfaceOnly) {
            if ($RiverEdition -notin 'Switch','Print') {throw 'Surface isolation requires Print or Switch'}
            $argv += '-RiverSurfaceOnly'
        }
        if ($RiverPrintExe) {
            $engine=(Resolve-Path -LiteralPath $RiverPrintExe).Path
            $argv=$argv[1..($argv.Count-1)]
        }
        $p=Start-Process -FilePath $engine -ArgumentList $argv -WindowStyle Hidden -PassThru
        $null=$p.Handle
        if (!$p.WaitForExit(900000)) {throw "Native combat timeout, inspect process $($p.Id)"}
        $log=Get-Content -LiteralPath (Join-Path $OutputDirectory 'runtime.log') -Raw
        if ($CombatFX -eq 'Roster') {
            $gate=[regex]::Match($log,'WARDROBE passed=1 choices=([1-8]) previews=\1 litShadowMeshes=8')
            if ($p.ExitCode -ne 0 -or !$gate.Success -or $log -match 'Fatal error:|Assertion failed:|Ensure condition failed|Failed to compile Material|TravelFailure' -or
                @(Get-ChildItem -LiteralPath $OutputDirectory -Filter 'avatar-*.png').Count -ne [int]$gate.Groups[1].Value -or
                ([int]$gate.Groups[1].Value -ge 3 -and !(Test-Path -LiteralPath (Join-Path $OutputDirectory 'sunlight-staged.png'))) -or
                ([int]$gate.Groups[1].Value -ge 3 -and @(Get-ChildItem -LiteralPath $OutputDirectory -Filter 'sleeve-staged-*.png').Count -ne [int]$gate.Groups[1].Value) -or
                !(Test-Path -LiteralPath (Join-Path $OutputDirectory 'first-person.png'))) {throw "Check roster evidence in $OutputDirectory"}
            if ($RiverEdition -in 'Print','Switch' -and $log -notmatch 'PRINT active=1') {throw 'Print shader disabled'}
            if ($RiverEdition -eq 'Original' -and $log -notmatch 'PRINT active=0') {throw 'Original not selected'}
            if ($RiverSurfaceOnly -and ($log -notmatch 'PRINT active=1 .*grade=0 meshes=[1-9]\d* .*mappingError=0' -or $log -match 'grade=1')) {throw 'Cannot prove surface-only rendering'}
            if ($RiverEdition -eq 'Switch' -and ($log -notmatch 'PRINT active=0 parts=[1-9]\d* localChange=1' -or $log -notmatch 'PRINT active=1 parts=[1-9]\d* localChange=1' -or $log -notmatch 'PRINT SWITCH VERIFIED')) {throw 'Style hotkey regression'}
            if ($RiverMobilePreview -and $RiverEdition -eq 'Switch' -and $log -notmatch 'PRINT TOUCH VERIFIED') {throw 'Touch input regression'}
            Write-Output $gate.Value
            return
        }
        if ($CombatFX -ne 'Off') {
            $sequence=$CombatFX -eq 'Sequence'
            $n=if ($sequence) {420} else {42}
            if ($p.ExitCode -ne 0 -or $log -match 'Fatal error:|Assertion failed:|Ensure condition failed|Failed to compile Material|TravelFailure|LogRiverFeedbackCheck: Error' -or
                $log -notmatch "LogRiverFeedbackCheck:.*COMPLETE frames=$n shots=\d+ eliminated=1" -or
                @(Get-ChildItem -LiteralPath $OutputDirectory -Filter '*.png').Count -ne $n) {throw "Check feedback test in $OutputDirectory"}
            $pose=[regex]::Match($log,'stage=NPC step=114 shots=\d+ npcHP=0 head=([-\d.]+) pelvis=([-\d.]+) distance=([-\d.]+)')
            if (!$pose.Success) {throw 'Missing final NPC pose'}
            $head=[double]$pose.Groups[1].Value
            $hip=[double]$pose.Groups[2].Value
            if ($CombatFX -ne 'Baseline') {
                $contacts=@([regex]::Matches($log,'CONTACT surface=(\w+) render=1') | ForEach-Object {$_.Groups[1].Value})
                $marks=[regex]::Matches($log,'SCAR supported=[1-9]\d* marks=[1-9]\d* material=M_Chips placed=1').Count
                if (($contacts -join ',') -ne 'Brick,Wood,Stone,Soil,Water,Flesh' -or $marks -ne 4 -or
                    $log -notmatch 'RiverMuzzle owner=.*fp=1 socketValid=1' -or $log -notmatch 'visualMesh=AS_Wall_' -or
                    $log -notmatch 'impact type=Water .*material=AW_ShoalWater' -or $log -match 'RiverFX missing material') {
                    throw "Incomplete rendered contacts=$contacts marks=$marks in $OutputDirectory"
                }
            }
            if ($CombatFX -ne 'Baseline' -and ($head -lt -5 -or $head -gt 42 -or $hip -lt -5 -or $hip -gt 35 -or [double]$pose.Groups[3].Value -lt 30)) {
                throw "NPC did not settle on the test field, head=$head pelvis=$hip"
            }
            @{schema='offscreen-cinematic-v1';map=$argv[1];frames=$n;continuous=$sequence;resolution='1600x900';fixedStepHz=30
              staged=$true;test=$CombatFX;headZcm=$head;pelvisZcm=$hip} | ConvertTo-Json |
                Set-Content -Encoding utf8 -LiteralPath (Join-Path $OutputDirectory 'complete.json')
            return
        }
        if ($p.ExitCode -ne 0 -or $log -match 'Fatal error:|Assertion failed:|Ensure condition failed|Failed to compile Material|TravelFailure' -or
            $log -notmatch 'LogRiverCheck:.*END .*fired=1 .*loaded=1 .*mouse=1 frames=8' -or $log -notmatch 'count=8 mask=255 people=1 alive=8 meshes=8' -or
            @(Get-ChildItem -LiteralPath $OutputDirectory -Filter 'play-*.png').Count -ne 8) {throw "Check native combat evidence in $OutputDirectory"}
        @{schema='offscreen-cinematic-v1';map=$argv[1];frames=8;continuous=$false;resolution='1600x900';fixedStepHz=30} | ConvertTo-Json |
            Set-Content -Encoding utf8 -LiteralPath (Join-Path $OutputDirectory 'complete.json')
    } finally { $mutex.ReleaseMutex(); $mutex.Dispose() }
    return
}
if ($View -in 'RiverConcept','RiverAstra') {
    $root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    $scratch = Join-Path $root '.local\concept-1211-isolated\RiverArt.uproject'
    $primary = Join-Path $root 'experiments\river-ue-art\RiverArt.uproject'
    $boot = (Join-Path $root 'experiments\river-ue-art\native\concept\concept_boot.py').Replace('\','/')
    $engine = Join-Path $UEPath 'Engine/Binaries/Win64/UnrealEditor.exe'
    if ($View -eq 'RiverAstra') {
        $boot = (Join-Path $root 'experiments\river-ue-art\native\astra\astra_boot.py').Replace('\','/')
        $stage = Join-Path $OutputDirectory 'session'
        $scratch = Join-Path $stage 'RiverArt.uproject'
        $baseDir = Split-Path $primary
        New-Item -ItemType Directory -Path "$stage\Config","$stage\Content" | Out-Null
        Copy-Item -LiteralPath $primary -Destination $scratch
        Copy-Item -LiteralPath "$baseDir\Config\DefaultEngine.ini" -Destination "$stage\Config"
        $folders = @('RiverArt','RiverNative','RiverConcept')
        if ($RiverPass -in 'Verify','Motion','Play') { $folders += 'RiverAstra' }
        foreach ($dir in $folders) {
            Copy-Item -LiteralPath "$baseDir\Content\$dir" -Recurse -Destination "$stage\Content"
        }
        $env:ASTRA_PASS = $RiverPass
        if ($RiverPass -eq 'Build') {
            & node (Join-Path $baseDir 'native/layout.mjs') (Join-Path $OutputDirectory 'layout.json')
            if ($LASTEXITCODE -ne 0) { throw 'Could not read the protected web layout.' }
        }
        if ($RiverPass -eq 'Build' -and $env:ASTRA_CACHE) {
            if ($env:ASTRA_CACHE -notmatch '^[a-z0-9]+$') {throw 'Invalid asset cache name'}
            $library = Join-Path $root ".local\astra-$env:ASTRA_CACHE\session\Content\RiverAstra"
            foreach ($dir in 'AS_Stone','AF_Forest','Atmosphere') {
                $dst = "$stage\Content\RiverAstra\$dir"
                New-Item -ItemType Directory -Path $dst | Out-Null
                if ($dir -eq 'Atmosphere') {
                    Copy-Item -LiteralPath "$library\$dir\T_ValleyClouds.uasset" -Destination $dst
                } else {
                    Get-ChildItem -LiteralPath "$library\$dir" -Directory | Copy-Item -Destination $dst -Recurse
                }
            }
        }
        $env:ASTRA_FRAMES = "$Frames"
    }
    foreach ($file in $engine,$scratch,$boot) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing concept input: $file" }
    }
    $mutex = [Threading.Mutex]::new($false,'Local\NeonRiverConcept1211')
    if (-not $mutex.WaitOne(0)) { throw 'A concept render is running.' }
    try {
        foreach ($proc in Get-CimInstance Win32_Process -Filter "Name LIKE 'UnrealEditor%'") {
            $cl = "$($proc.CommandLine)".Replace('/','\')
            if ($cl -notlike "*`"$primary`"*") { throw "Unknown/scratch UE process $($proc.ProcessId); refusing to launch." }
        }
        $env:NATIVE_RIVER_QA = $OutputDirectory
        $argv = @("`"$scratch`"",'/Game/RiverNative/L_RiverVillage_Fieldstone','-RenderOffscreen','-ResX=640','-ResY=400',
            '-nosound','-nosplash','-nop4','-NoRestoreOpenAssetTabs','-SCCProvider=None','-unattended',
            "-abslog=`"$(Join-Path $OutputDirectory 'runtime.log')`"","-ExecCmds=`"py $boot`"")
        if ($View -eq 'RiverAstra') {
            $argv[1] = if ($RiverPass -in 'Verify','Motion','Play') { '/Game/RiverAstra/L_RiverVillage_Astra' } else { '/Game/RiverConcept/L_RiverVillage_Concept' }
            if ($RiverPass -eq 'Motion') { $argv += @('-UseFixedTimeStep','-FPS=24') }
            if ($RiverPass -eq 'Play') {
                # Standalone game uses no Python editor commands, simulated input or desktop capture.
                $argv = @($argv[0], $argv[1], '-game','-RenderOffscreen','-ResX=1600','-ResY=900','-ForceRes',
                    '-nosound','-nosplash','-nop4','-unattended','-seconds=18','-csvCaptureFrames=220','-csvGpuStats',
                    "-abslog=`"$(Join-Path $OutputDirectory 'runtime.log')`"",
                    '-ExecCmds="r.ScreenPercentage 100,r.DynamicRes.OperationMode 0,t.MaxFPS 0"')
            }
        }
        $p=Start-Process -FilePath $engine -ArgumentList $argv -WindowStyle Hidden -PassThru
        $null=$p.Handle
        if (-not $p.WaitForExit(900000)) { throw "Isolated editor timeout (PID $($p.Id)); inspect log." }
        if ($View -eq 'RiverAstra' -and $RiverPass -eq 'Play') {
            $gameLog = Get-Content -LiteralPath (Join-Path $OutputDirectory 'runtime.log') -Raw
            if ($p.ExitCode -ne 0 -or $gameLog -match 'Fatal error:|Assertion failed:|Failed to compile Material|TravelFailure' -or
                $gameLog -notmatch 'Bringing World /Game/RiverAstra/L_RiverVillage_Astra.*up for play' -or
                $gameLog -notmatch 'FEngineLoop::Tick.Benchmarking') { throw "Standalone game smoke did not complete. Inspect $OutputDirectory" }
            @{mode='Play';map=$argv[1];exitCode=$p.ExitCode;seconds=18;inputTested=$false} | ConvertTo-Json |
                Set-Content -LiteralPath (Join-Path $OutputDirectory 'complete.json') -Encoding utf8
        }
        if ($p.ExitCode -ne 0 -or !(Test-Path -LiteralPath (Join-Path $OutputDirectory 'complete.json'))) { throw "No successful concept capture: $OutputDirectory" }
    } finally { $mutex.ReleaseMutex(); $mutex.Dispose() }
    return
}
if ($View -eq 'RiverVillage') {
    $river = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../experiments/river-ue-art'))
    $engine = Join-Path $UEPath 'Engine/Binaries/Win64/UnrealEditor.exe'
    $env:NATIVE_RIVER_QA = $OutputDirectory
    $env:RIVER_LAYOUT = Join-Path $OutputDirectory 'layout.json'
    $env:RIVER_ASSETS = [IO.Path]::GetFullPath((Join-Path $river '../sunbreak-river-v4/assets'))
    $env:RIVER_DRESS_SCRIPT = Join-Path $river 'native/dress_village.py'
    $env:RIVER_REFERENCE_PASS = if ($ReferenceArtPass) { '1' } else { '0' }
    & node (Join-Path $river 'native/layout.mjs') $env:RIVER_LAYOUT
    if ($LASTEXITCODE -ne 0) { throw 'Failed to export canonical layout' }
    & node (Join-Path $river 'native/prepare-trees.mjs') $env:RIVER_ASSETS (Join-Path $OutputDirectory 'unpacked-trees')
    if ($LASTEXITCODE -ne 0) { throw 'Failed to prepare native tree imports' }
    if ($ReferenceArtPass) {
        foreach ($item in @('house','landforms','meadow','tropical')) {
            & node (Join-Path $river "native/prepare-$item.mjs") (Join-Path $OutputDirectory $item)
            if ($LASTEXITCODE -ne 0) { throw "Failed to prepare $item" }
        }
    }
    if ((Test-Path (Join-Path $river 'native/build_village.py')) -and (Test-Path $env:RIVER_DRESS_SCRIPT)) {
        New-Item -ItemType File -Path (Join-Path $OutputDirectory 'ready.flag') | Out-Null
    }
    $boot = (Join-Path $river 'native/editor_boot.py').Replace('\','/')
    $argsVillage = @(('"'+(Join-Path $river 'RiverArt.uproject')+'"'),'-nosplash','-nop4','-nosound','-NoRestoreOpenAssetTabs','-NoLoadStartupPackages',('-abslog="'+(Join-Path $OutputDirectory 'runtime.log')+'"'),('-ExecCmds="py '+$boot+'"'))
    $style = 'Hidden'
    if ($ShowEditor) {$style = 'Normal'} else {$argsVillage += '-RenderOffscreen'}
    $p = Start-Process -FilePath $engine -ArgumentList $argsVillage -WindowStyle $style -PassThru
    Write-Output "Native Riverfall editor PID $($p.Id); render-target evidence directory $OutputDirectory."
    return
}
if ($View -eq 'RiverArt') {
    if ($Frames -ne 1 -or $RealtimeProfile) { throw 'RiverArt is one illustrative frame; pass -Frames 1 without -RealtimeProfile.' }
    $riverRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\experiments\river-ue-art'))
    $riverProject = Join-Path $riverRoot 'RiverArt.uproject'
    $riverScript = Join-Path $riverRoot 'river_native_capture.py'
    $riverExe = Join-Path $UEPath 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
    foreach ($required in @($riverProject, $riverScript, $riverExe)) {
        if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "RiverArt prerequisite missing: $required" }
    }
    $log = Join-Path $OutputDirectory 'runtime.log'
    $argsRiver = @(('"'+$riverProject+'"'), '-run=pythonscript', ('-script="'+$riverScript+'"'),
        '-AllowCommandletRendering', '-RenderOffscreen', '-unattended', '-nosplash', '-nosound', '-nop4',
        ('-abslog="'+$log+'"'))
    $previousCaptureDir = $env:RIVER_CAPTURE_DIR
    try {
        $env:RIVER_CAPTURE_DIR = $OutputDirectory
        $p = Start-Process -FilePath $riverExe -ArgumentList $argsRiver -WindowStyle Hidden -PassThru
        $null = $p.Handle
        if (-not $p.WaitForExit(180000)) { Stop-Process -Id $p.Id -Force; throw 'RiverArt capture exceeded 180 second limit.' }
    } finally {
        $env:RIVER_CAPTURE_DIR = $previousCaptureDir
    }
    if ($p.ExitCode -ne 0) { throw "UE exited $($p.ExitCode); inspect $log" }
    if (-not (Test-Path -LiteralPath $log) -or (Select-String -LiteralPath $log -Pattern 'Fatal error:|Assertion failed:|LogPython: Error' -Quiet)) { throw 'Missing log or UE reported a runtime error' }
    if (-not (Select-String -LiteralPath $log -SimpleMatch 'RIVER_NATIVE_CAPTURE_OK' -Quiet)) { throw 'RiverArt capture did not complete' }
    if (-not (Test-Path -LiteralPath (Join-Path $OutputDirectory 'river_native_sameview_illustrative.png') -PathType Leaf)) { throw 'Missing RiverArt PNG' }
    Write-Output "RiverArt native capture (illustrative): $OutputDirectory. Simplified context; not a cinematic or performance gate."
    return
}
$project = Join-Path $PSScriptRoot 'NeonCleanerUE/NeonCleanerUE.uproject'
$log = Join-Path $OutputDirectory 'runtime.log'
$argsUE = @(('"'+$project+'"'), '/Game/LinxiaChase/LVL_Linxia_MotorcycleChase', '-game', '-RenderOffscreen',
    '-unattended', '-nosplash', '-nosound', '-nop4', '-ResX=1920', '-ResY=1080', '-ForceRes',
    '-ddc=NoZenLocalFallback', '-DDC-ForceMemoryCache', ('-abslog="'+$log+'"'),
    '-ExecCmds="r.ScreenPercentage 100,r.DynamicRes.OperationMode 0,t.MaxFPS 60"')
if ($RealtimeProfile) {
    $argsUE += @('-NeonChaseSmoke=Clean','-NeonChaseSmokeSpeed=1','-NeonSkipFilms',('-NeonRealtimeProfile="'+$OutputDirectory+'"'))
} else {
    $argsUE += @(('-NeonOffscreenVideo="'+$OutputDirectory+'"'), "-NeonCaptureId=$CaptureId",
        "-NeonOffscreenFrames=$Frames", "-LinxiaMotorcycleCaptureView=$View")
}
$p = Start-Process -FilePath (Join-Path $UEPath 'Engine/Binaries/Win64/UnrealEditor.exe') -ArgumentList $argsUE -WindowStyle Hidden -PassThru
if (-not $p.WaitForExit(900000)) { Stop-Process -Id $p.Id -Force; throw 'Offscreen UE exceeded 15 minute limit.' }
if ($p.ExitCode -ne 0) { throw "UE exited $($p.ExitCode); inspect $log" }
if (-not (Test-Path -LiteralPath $log)) { throw 'Missing runtime log' }
if (Select-String -LiteralPath $log -Pattern 'Fatal error:|Assertion failed:|LogPython: Error' -Quiet) { throw 'UE reported a runtime error' }
if ($RealtimeProfile) {
    if (-not (Select-String -LiteralPath $log -SimpleMatch '[NeonPerformance] Completed saved=1' -Quiet)) { throw 'No completed performance data' }
    Write-Output "Real-time profile: $OutputDirectory"
    return
}
if (-not (Select-String -LiteralPath $log -SimpleMatch "[NeonOffscreenCapture] Completed frames=$Frames" -Quiet)) { throw 'Incomplete render-target sequence' }
$actual = @(Get-ChildItem -LiteralPath $OutputDirectory -Filter 'frame-*.png')
if ($actual.Count -ne $Frames) { throw 'Render-target file count mismatch' }
if ($FfmpegPath) {
    & $FfmpegPath -hide_banner -loglevel warning -framerate 30 -start_number 0 -i (Join-Path $OutputDirectory 'frame-%05d.png') -frames:v $Frames -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart (Join-Path $OutputDirectory 'render.mp4')
    if ($LASTEXITCODE -ne 0) { throw 'Video encoding failed; render-target files preserved.' }
}
Write-Output "Engine render-target evidence: $OutputDirectory. Independent visual review required; fixed-step output is not a performance benchmark."
