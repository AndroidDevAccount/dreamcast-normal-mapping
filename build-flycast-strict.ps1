param(
    [switch]$Clean
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$srcDir = Join-Path $root 'tools\flycast-src'
$buildDir = Join-Path $root 'build\flycast-strict'
$outDir = Join-Path $root 'tools\flycast-strict'

if (-not (Test-Path (Join-Path $srcDir 'CMakeLists.txt'))) {
    throw "Flycast source not found at $srcDir"
}

$vsRoots = @(
    'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools',
    'C:\Program Files\Microsoft Visual Studio\2022\Community',
    'C:\Program Files\Microsoft Visual Studio\2022\Professional',
    'C:\Program Files\Microsoft Visual Studio\2022\Enterprise'
)
$msvcRoot = $null
foreach ($vs in $vsRoots) {
    $candidate = Join-Path $vs 'VC\Tools\MSVC'
    if (Test-Path $candidate) {
        $ver = Get-ChildItem $candidate -Directory | Sort-Object Name -Descending | Select-Object -First 1
        if ($ver) {
            $msvcRoot = $ver.FullName
            break
        }
    }
}
if (-not $msvcRoot) {
    throw 'Could not locate MSVC toolchain under Visual Studio 2022.'
}

$kitsRoot = 'C:\Program Files (x86)\Windows Kits\10'
$sdkVer = (Get-ChildItem (Join-Path $kitsRoot 'Include') -Directory | Sort-Object Name -Descending | Select-Object -First 1).Name
if (-not $sdkVer) {
    throw 'Could not locate Windows 10/11 SDK.'
}

$msvcBin = Join-Path $msvcRoot 'bin\Hostx64\x64'
$sdkBin = Join-Path $kitsRoot "bin\$sdkVer\x64"
$cmakeBin = 'C:\Program Files\CMake\bin'
$ninjaPkg = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Directory -Filter 'Ninja-build.Ninja*' -ErrorAction SilentlyContinue | Select-Object -First 1
$ninjaBin = if ($ninjaPkg) { $ninjaPkg.FullName } else { '' }

$extraPaths = @($msvcBin, $sdkBin, $cmakeBin)
if ($ninjaBin) { $extraPaths += $ninjaBin }
$env:PATH = (($extraPaths | Where-Object { $_ -and (Test-Path $_) }) -join ';') + ';' + $env:PATH

$env:INCLUDE = (@(
    (Join-Path $msvcRoot 'include'),
    (Join-Path $kitsRoot "Include\$sdkVer\ucrt"),
    (Join-Path $kitsRoot "Include\$sdkVer\shared"),
    (Join-Path $kitsRoot "Include\$sdkVer\um"),
    (Join-Path $kitsRoot "Include\$sdkVer\winrt"),
    (Join-Path $kitsRoot "Include\$sdkVer\cppwinrt")
) -join ';')

$env:LIB = (@(
    (Join-Path $msvcRoot 'lib\x64'),
    (Join-Path $kitsRoot "Lib\$sdkVer\ucrt\x64"),
    (Join-Path $kitsRoot "Lib\$sdkVer\um\x64")
) -join ';')

if ($Clean -and (Test-Path $buildDir)) {
    Remove-Item -Recurse -Force $buildDir
}

$luaArgs = @()
$luaSrc = Join-Path $root 'tools\lua-5.4.7\src'
if (Test-Path (Join-Path $luaSrc 'lua.h')) {
    $luaBuild = Join-Path $buildDir 'lua54'
    $luaLib = Join-Path $luaBuild 'lua54.lib'
    if (-not (Test-Path $luaLib)) {
        New-Item -ItemType Directory -Force -Path $luaBuild | Out-Null
        $luaCFiles = Get-ChildItem $luaSrc -Filter '*.c' | Where-Object { $_.Name -notin @('lua.c', 'luac.c', 'onelua.c') }
        Write-Host "Building static Lua 5.4 library ($($luaCFiles.Count) files)..."
        Push-Location $luaBuild
        try {
            & cl.exe /nologo /c /O2 /MD /W0 ($luaCFiles | ForEach-Object { $_.FullName })
            if ($LASTEXITCODE -ne 0) { throw "Lua compilation failed ($LASTEXITCODE)" }
            & lib.exe /nologo /out:$luaLib *.obj
            if ($LASTEXITCODE -ne 0) { throw "Lua library archiving failed ($LASTEXITCODE)" }
        } finally {
            Pop-Location
        }
    }
    $luaArgs = @(
        "-DLUA_INCLUDE_DIR=$($luaSrc -replace '\\','/')",
        "-DLUA_LIBRARY=$($luaLib -replace '\\','/')"
    )
}

Write-Host "Using MSVC: $msvcRoot"
Write-Host "Using SDK:  $sdkVer"

& cmake -S $srcDir -B $buildDir -G Ninja `
    -DCMAKE_BUILD_TYPE=Release `
    -DCMAKE_POLICY_DEFAULT_CMP0141=NEW `
    -DCMAKE_MSVC_DEBUG_INFORMATION_FORMAT=Embedded `
    -DUSE_HOST_SDL=OFF `
    -DUSE_HOST_LIBZIP=OFF `
    -DUSE_VULKAN=OFF `
    -DUSE_DX9=OFF `
    -DUSE_DX11=ON `
    -DUSE_OPENGL=ON `
    -DUSE_BREAKPAD=OFF `
    -DUSE_LUA=ON `
    -DUSE_DISCORD=OFF `
    -DENABLE_GDB_SERVER=OFF `
    @luaArgs
if ($LASTEXITCODE -ne 0) {
    throw "CMake configure failed with exit code $LASTEXITCODE"
}

& cmake --build $buildDir --parallel
if ($LASTEXITCODE -ne 0) {
    throw "CMake build failed with exit code $LASTEXITCODE"
}

New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$exePath = Join-Path $buildDir 'flycast.exe'
if (-not (Test-Path $exePath)) {
    $found = Get-ChildItem $buildDir -Recurse -Filter 'flycast.exe' | Select-Object -First 1
    if (-not $found) { throw "flycast.exe not found under $buildDir" }
    $exePath = $found.FullName
}
Copy-Item $exePath (Join-Path $outDir 'flycast.exe') -Force
Get-ChildItem (Split-Path -Parent $exePath) -Filter '*.dll' -ErrorAction SilentlyContinue | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $outDir $_.Name) -Force
}

Write-Host "Built strict Flycast: $(Join-Path $outDir 'flycast.exe')"
