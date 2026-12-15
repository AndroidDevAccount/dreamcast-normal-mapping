param([ValidateSet('r5','r5-small-pores','r5-basalt','r5-colored','r5-face','r5-controls')][string]$Edition='r5-controls')
$ErrorActionPreference='Stop'
$labEmulator=Join-Path $PSScriptRoot 'tools/flycast-r5/flycast.exe'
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
    $labSettings=[regex]::Replace($labSettings,'(?m)^Dynarec.Enabled\s*=.*$','Dynarec.Enabled=yes')
    [IO.File]::WriteAllText($labConfig,$labSettings,(New-Object Text.UTF8Encoding($false)))
}
New-Item -ItemType Directory -Path $labState -Force | Out-Null
$labPlayer=Start-Process -FilePath $labEmulator -ArgumentList ('"'+$labDisc+'"') -WorkingDirectory $labState -WindowStyle Normal -PassThru
Set-Content -LiteralPath (Join-Path $labState 'process-id.txt') -Value $labPlayer.Id -Encoding ascii
Set-Content -LiteralPath (Join-Path $labState 'active-elf.txt') -Value (Join-Path $PSScriptRoot "dist/hardware-lab-$Edition/sector9-hardware-lab.elf") -Encoding ascii
