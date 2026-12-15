param([string]$SdkRoot='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/dreamcast')
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    New-Item -ItemType Directory -Path build,dist -Force | Out-Null
    $pm="type=bind,source=$PSScriptRoot,target=/project/sector9"
    $sm="type=bind,source=$SdkRoot,target=/toolchain,readonly"
    docker run --rm --mount $pm --mount $sm -w /project/sector9 tlh-dreamcast-sdk:local /bin/bash build-in-container.sh release
    if ($LASTEXITCODE) { throw 'Native compilation/packaging failed' }
    python verify_disc.py
    if ($LASTEXITCODE) { throw 'Disc verification failed' }
} finally { Pop-Location }
