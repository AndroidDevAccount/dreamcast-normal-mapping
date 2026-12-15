param([switch]$Convert,[switch]$Test,[string]$SdkRoot='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/dreamcast')
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if($Convert){ & ./convert_gargoyle_lava.ps1 -Variant r5-small-pores -PoreFrequency 1.5 -VariedPores }
    python prepare_lab.py
    if($LASTEXITCODE){throw 'Asset checksums failed'}
    docker run --rm --mount "type=bind,source=$PSScriptRoot,target=/project/sector9" --mount "type=bind,source=$SdkRoot,target=/toolchain,readonly" -w /project/sector9 tlh-dreamcast-sdk:local /bin/bash build-gargoyle-small-pores.sh
    if($LASTEXITCODE){throw 'Material variant packaging failed'}
    python verify_disc.py --disc dist/hardware-lab-r5-small-pores/sector9-hardware-lab-r5-small-pores.cdi --elf dist/hardware-lab-r5-small-pores/sector9-hardware-lab.elf
    if($LASTEXITCODE){throw 'Material variant disc verification failed'}
    & 'C:/Windows/SysWOW64/WindowsPowerShell/v1.0/powershell.exe' -NoProfile -ExecutionPolicy Bypass -File ./verify_cdi_burner.ps1 -ImageFile dist/hardware-lab-r5-small-pores/sector9-hardware-lab-r5-small-pores.cdi
    if($LASTEXITCODE){throw 'CDI reader verification failed'}
    if($Test){
        python test_flycast.py --lava --edition r5-small-pores --timeout 150
        if($LASTEXITCODE){throw 'Material comparison checks failed'}
        python test_flycast.py --lab --revision r5 --edition r5-small-pores --release --timeout 60
        if($LASTEXITCODE){throw 'Interactive material variant boot failed'}
    }
} finally {Pop-Location}
