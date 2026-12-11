param([int]$AfterDemoEditorId = 0)
$ErrorActionPreference = 'Stop'
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
if ($AfterDemoEditorId -gt 0) {
    $prior = Get-CimInstance Win32_Process -Filter "ProcessId=$AfterDemoEditorId"
    if ($prior) {
        $project = Join-Path $PSScriptRoot 'RiverArt.uproject'
        if ($prior.Name -ne 'UnrealEditor.exe' -or !$prior.CommandLine.Contains($project) -or !$prior.CommandLine.Contains('editor_boot.py')) {
            throw 'The given process is not the native RiverArt demo. Nothing was changed.'
        }
        # Bounded handoff. Never dismiss Save Content, switch focus, or kill an editor.
        $owned = Get-Process -Id $AfterDemoEditorId
        if (!$owned.WaitForExit(1800000)) { return }
    }
}
$qa = Join-Path $repo ('.local/river-native-village-1211/reference-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
& (Join-Path $repo 'ue/Render-NeonOffscreen.ps1') -View RiverVillage -ReferenceArtPass -ShowEditor -OutputDirectory $qa
