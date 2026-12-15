param([switch]$Test,[switch]$Interpreter,[string]$SdkRoot='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/dreamcast')
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    # Existing converted assets are inputs; original downloads are never modified.
    python prepare_lab.py
    if ($LASTEXITCODE) { throw 'Asset checksum preparation failed' }
    $pm="type=bind,source=$PSScriptRoot,target=/project/sector9"
    $sm="type=bind,source=$SdkRoot,target=/toolchain,readonly"
    docker run --rm --mount $pm --mount $sm -w /project/sector9 tlh-dreamcast-sdk:local /bin/bash build-hardware-lab.sh
    if ($LASTEXITCODE) { throw 'Hardware test compilation or packaging failed' }
    python verify_disc.py --disc dist/hardware-lab-r4/sector9-hardware-lab-r4.cdi --elf dist/hardware-lab-r4/sector9-hardware-lab.elf
    if ($LASTEXITCODE) { throw 'Diagnostic image verification failed' }
    & 'C:/Windows/SysWOW64/WindowsPowerShell/v1.0/powershell.exe' -NoProfile -ExecutionPolicy Bypass -File ./verify_cdi_burner.ps1 -ImageFile dist/hardware-lab-r4/sector9-hardware-lab-r4.cdi
    if ($LASTEXITCODE) { throw 'Burning-plugin verification failed' }
    if ($Test) {
        python test_flycast.py --lab --timeout 360
        if ($LASTEXITCODE) { throw 'Diagnostic test suite failed' }
        if ($Interpreter) {
            python test_flycast.py --lab --interpreter --timeout 600
            if ($LASTEXITCODE) { throw 'SH-4 interpreter test failed' }
        }
        python test_flycast.py --lab --release --timeout 60
        if ($LASTEXITCODE) { throw 'Interactive test-disc boot failed' }
    }
    Copy-Item -LiteralPath HARDWARE-TESTS.txt -Destination dist/hardware-lab-r4/HARDWARE-TESTS.txt
} finally { Pop-Location }
