param([ValidateSet('r5','r5-small-pores','r5-basalt','r5-colored','r5-face','r5-controls')][string]$Edition='r5-controls', [switch]$Stock)
$ErrorActionPreference='Stop'
$strictEmulator=Join-Path $PSScriptRoot 'tools/flycast-strict/flycast.exe'
$useStrict=(-not $Stock) -and (Test-Path -LiteralPath $strictEmulator)
$labEmulator=Join-Path $PSScriptRoot 'tools/flycast-r5/flycast.exe'
$srcEmulator=if($useStrict){ $strictEmulator } else { Join-Path $PSScriptRoot 'tools/flycast.exe' }
if(Test-Path -LiteralPath $srcEmulator){
    New-Item -ItemType Directory -Path (Split-Path -Parent $labEmulator) -Force | Out-Null
    $needCopy=(-not (Test-Path -LiteralPath $labEmulator)) -or ((Get-Item $labEmulator).Length -ne (Get-Item $srcEmulator).Length) -or ((Get-Item $labEmulator).LastWriteTimeUtc -lt (Get-Item $srcEmulator).LastWriteTimeUtc)
    if($needCopy){ Copy-Item -LiteralPath $srcEmulator -Destination $labEmulator -Force }
}
$labDisc=Join-Path $PSScriptRoot "dist/hardware-lab-$Edition/sector9-hardware-lab-$Edition.cdi"
$labState=Join-Path $PSScriptRoot "lab-$Edition-play-state"
$labConfig=Join-Path $PSScriptRoot 'tools/flycast-r5/emu.cfg'
if(Test-Path -LiteralPath $labConfig){
    # The lab menu is drawn by the CPU into video RAM, so Flycast must
    # emulate the framebuffer for it to be visible during interactive play.
    $labSettings=Get-Content -LiteralPath $labConfig -Raw
    if($labSettings -match '(?m)^rend\.EmulateFramebuffer\s*='){
        $labSettings=[regex]::Replace($labSettings,'(?m)^rend\.EmulateFramebuffer\s*=.*$','rend.EmulateFramebuffer=yes')
    } else {
        $labSettings=[regex]::Replace($labSettings,'(?m)^\[config\]\s*$',"[config]`r`nrend.EmulateFramebuffer=yes",1)
    }
    $strictVal=if($useStrict){ 'yes' } else { 'no' }
    if($labSettings -match '(?m)^pvr\.StrictTAValidation\s*='){
        $labSettings=[regex]::Replace($labSettings,'(?m)^pvr\.StrictTAValidation\s*=.*$',"pvr.StrictTAValidation=$strictVal")
    } else {
        $labSettings=[regex]::Replace($labSettings,'(?m)^\[config\]\s*$',"[config]`r`npvr.StrictTAValidation=$strictVal",1)
    }
    $labSettings=[regex]::Replace($labSettings,'(?m)^Dynarec.Enabled\s*=.*$','Dynarec.Enabled=yes')
    [IO.File]::WriteAllText($labConfig,$labSettings,(New-Object Text.UTF8Encoding($false)))
}
New-Item -ItemType Directory -Path $labState -Force | Out-Null
$labPlayer=Start-Process -FilePath $labEmulator -ArgumentList ('"'+$labDisc+'"') -WorkingDirectory $labState -WindowStyle Normal -PassThru
Set-Content -LiteralPath (Join-Path $labState 'process-id.txt') -Value $labPlayer.Id -Encoding ascii
Set-Content -LiteralPath (Join-Path $labState 'active-elf.txt') -Value (Join-Path $PSScriptRoot "dist/hardware-lab-$Edition/sector9-hardware-lab.elf") -Encoding ascii
