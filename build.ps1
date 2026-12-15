param([switch]$Convert,[switch]$Test,
    [string]$SdkRoot='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/dreamcast',
    [string]$Blender='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/tools/blender-4.3.2-windows-x64/blender.exe')
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
New-Item -ItemType Directory -Path build,dist -Force | Out-Null
if ($Convert) {
    & $Blender --background --threads 8 --python-exit-code 1 --python export_zombie_animation.py
    if ($LASTEXITCODE) { throw 'Animation conversion failed' }
}
# Preserve the unchanged inspection assets; never rebuild from broken Lythos.
python metal_assets.py
if ($LASTEXITCODE) { throw 'Material conversion failed' }
python prepare_new_assets.py
if ($LASTEXITCODE) { throw 'New asset compilation failed' }
python write_assessment.py
if ($LASTEXITCODE) { throw 'Assessment generation failed' }
python write_new_assessment.py
if ($LASTEXITCODE) { throw 'New asset assessment failed' }
$projectMount="type=bind,source=$PSScriptRoot,target=/project/sector9"
$sdkMount="type=bind,source=$SdkRoot,target=/toolchain,readonly"
docker run --rm --mount $projectMount --mount $sdkMount -w /project/sector9 tlh-dreamcast-sdk:local /bin/bash build-in-container.sh release
if ($LASTEXITCODE) { throw 'Native build failed' }
python verify_disc.py
if ($LASTEXITCODE) { throw 'Disc verification failed' }
& 'C:/Windows/SysWOW64/WindowsPowerShell/v1.0/powershell.exe' -NoProfile -ExecutionPolicy Bypass -File ./verify_cdi_burner.ps1
if ($LASTEXITCODE) { throw 'CDI burning-plugin verification failed' }
if ($Test) {
    python test_flycast.py --show
    if ($LASTEXITCODE) { throw 'Graphics comparison failed' }
    python test_flycast.py --tour --show --timeout 900
    if ($LASTEXITCODE) { throw 'Model tour failed' }
    python test_flycast.py --encounter
    if ($LASTEXITCODE) { throw 'Encounter test failed' }
    python test_flycast.py --world --timeout 360
    if ($LASTEXITCODE) { throw 'Connected area test failed' }
    python test_flycast.py --release --show
    if ($LASTEXITCODE) { throw 'Release boot failed' }
    python write_results.py
    if ($LASTEXITCODE) { throw 'Verification report generation failed' }
}
} finally { Pop-Location }
