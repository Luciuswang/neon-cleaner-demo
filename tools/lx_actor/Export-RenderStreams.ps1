param([Parameter(Mandatory=$true)][string]$Source, [Parameter(Mandatory=$true)][string]$Destination)
$ErrorActionPreference='Stop'
if (Test-Path -LiteralPath $Destination) {throw 'Choose a new destination for the review frames.'}
$report=Get-Content -Raw -LiteralPath (Join-Path $Source 'complete.json')|ConvertFrom-Json
$expected='Front.png','Full.png','Key.png','LeftEar.png','Portrait.png','Profile.png','Rear.png','Side.png'
if ($report.frames.Count -ne 8 -or (Compare-Object $expected $report.frames)) {throw 'Missing render targets'}
New-Item -ItemType Directory -Path $Destination |Out-Null
foreach ($file in $expected) {
    # UE may write excess buffer capacity after the PNG. Copy only the original
    # stream through the IEND CRC. Do not decode or alter any pixel/chunk data.
    $bytes=[IO.File]::ReadAllBytes((Join-Path $Source $file))
    if ([BitConverter]::ToString($bytes,0,8) -ne '89-50-4E-47-0D-0A-1A-0A') {throw "Bad header in $file"}
    $pos=8
    do {
        if ($pos+12 -gt $bytes.Length) {throw "Truncated $file"}
        $length=[Net.IPAddress]::NetworkToHostOrder([BitConverter]::ToInt32($bytes,$pos))
        if ($length -lt 0 -or $pos+12+$length -gt $bytes.Length) {throw "Invalid chunk in $file"}
        $chunk=[Text.Encoding]::ASCII.GetString($bytes,($pos+4),4)
        $pos += 12+$length
    } while ($chunk -ne 'IEND')
    if ($length -ne 0 -or [BitConverter]::ToString($bytes,($pos-4),4) -ne 'AE-42-60-82') {throw "Bad IEND in $file"}
    $dst=[IO.File]::Open((Join-Path $Destination $file),[IO.FileMode]::CreateNew)
    try { $dst.Write($bytes,0,$pos) } finally {$dst.Dispose()}
}
foreach ($name in 'complete.json','asset_check.json','assembly.json','reopened.json') {
    Copy-Item -LiteralPath (Join-Path $Source $name) -Destination $Destination
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'review.html') -Destination (Join-Path $Destination 'index.html')
