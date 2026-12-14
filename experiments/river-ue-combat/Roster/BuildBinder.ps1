param(
    [string]$Engine = 'C:\Program Files\Epic Games\UE_5.8\Engine',
    [string]$VcVars = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
)
$ErrorActionPreference = 'Stop'
$outDir = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\..\.local\river-sc\binder'))
$sdk = Join-Path $Engine 'Source\ThirdParty\FBX\2020.2'
$dll = Join-Path $Engine 'Binaries\ThirdParty\FBX\2020.2\Win64\libfbxsdk.dll'
$lib = Join-Path $sdk 'lib\vs2017\x64\release\libfbxsdk.lib'
$src = Join-Path $PSScriptRoot 'BindFbx.cpp'
foreach ($file in @($VcVars, $dll, $lib, $src)) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $file" }
}
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
Push-Location -LiteralPath $outDir
try {
    $build = 'call "{0}" >nul && cl /nologo /std:c++17 /EHsc /MD /O2 /DFBXSDK_SHARED /I"{1}\include" "{2}" "{3}" /Fe:binder.exe' -f $VcVars, $sdk, $src, $lib
    & cmd.exe /d /c $build
    if ($LASTEXITCODE) { throw "Binder compilation failed ($LASTEXITCODE)" }
    Copy-Item -LiteralPath $dll -Destination $outDir -Force
    Write-Output (Join-Path $outDir 'binder.exe')
} finally {
    Pop-Location
}
