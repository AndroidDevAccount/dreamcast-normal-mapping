param(
    [switch]$Test,
    [switch]$Interpreter,
    [switch]$ConvertGargoyle,
    [string]$SdkRoot='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/dreamcast',
    [ValidateSet('r5','r5-controls')][string]$Edition='r5-controls'
)
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if($ConvertGargoyle){
        if($Edition -eq 'r5-controls'){ & ./convert_gargoyle_face.ps1 }
        else { & ./convert_gargoyle_lava.ps1 }
    }
    # Existing converted assets are inputs; original downloads are never modified.
    python prepare_lab.py
    if ($LASTEXITCODE) { throw 'Asset checksum preparation failed' }
    $pm="type=bind,source=$PSScriptRoot,target=/project/sector9"
    $sm="type=bind,source=$SdkRoot,target=/toolchain,readonly"
    docker run --rm --mount $pm --mount $sm -w /project/sector9 tlh-dreamcast-sdk:local /bin/bash build-hardware-lab-r5.sh $Edition
    if ($LASTEXITCODE) { throw 'Hardware test compilation or packaging failed' }
    $out="dist/hardware-lab-$Edition"
    $disc="$out/sector9-hardware-lab-$Edition.cdi"
    python verify_disc.py --disc $disc --elf "$out/sector9-hardware-lab.elf"
    if ($LASTEXITCODE) { throw 'Diagnostic image verification failed' }
    & 'C:/Windows/SysWOW64/WindowsPowerShell/v1.0/powershell.exe' -NoProfile -ExecutionPolicy Bypass -File ./verify_cdi_burner.ps1 -ImageFile $disc
    if ($LASTEXITCODE) { throw 'Burning-plugin verification failed' }
    if ($Test) {
        $suiteArgs=@('--lab','--revision','r5')
        if($Edition -eq 'r5-controls'){ $suiteArgs+=@('--edition',$Edition) }
        python test_flycast.py @suiteArgs --timeout 360
        if ($LASTEXITCODE) { throw 'Diagnostic test suite failed' }
        if ($Interpreter) {
            python test_flycast.py @suiteArgs --interpreter --timeout 600
            if ($LASTEXITCODE) { throw 'SH-4 interpreter test failed' }
        }
        if($Edition -eq 'r5-controls'){
            python test_flycast.py --controls $disc --timeout 240
        } else {
            python test_flycast.py @suiteArgs --release --timeout 60
        }
        if ($LASTEXITCODE) { throw 'Interactive test-disc verification failed' }
    }
    Copy-Item -LiteralPath HARDWARE-TESTS-R5.txt -Destination "$out/HARDWARE-TESTS.txt"
} finally { Pop-Location }
