$ErrorActionPreference='Stop'
$labEmulator=Join-Path $PSScriptRoot 'tools/flycast-r4/flycast.exe'
$labDisc=Join-Path $PSScriptRoot 'dist/hardware-lab-r4/sector9-hardware-lab-r4.cdi'
$labState=Join-Path $PSScriptRoot 'lab-r4-play-state'
$labConfig=Join-Path $PSScriptRoot 'tools/flycast-r4/emu.cfg'
if(Test-Path -LiteralPath $labConfig){
    # GPU readback is required by screenshot tests, not by interactive play.
    $labSettings=Get-Content -LiteralPath $labConfig -Raw
    $labSettings=[regex]::Replace($labSettings,'(?m)^rend\.EmulateFramebuffer\s*=.*$','rend.EmulateFramebuffer=no')
    $labSettings=[regex]::Replace($labSettings,'(?m)^Dynarec.Enabled\s*=.*$','Dynarec.Enabled=yes')
    [IO.File]::WriteAllText($labConfig,$labSettings,(New-Object Text.UTF8Encoding($false)))
}
New-Item -ItemType Directory -Path $labState -Force | Out-Null
$labPlayer=Start-Process -FilePath $labEmulator -ArgumentList ('"'+$labDisc+'"') -WorkingDirectory $labState -WindowStyle Normal -PassThru
Set-Content -LiteralPath (Join-Path $labState 'process-id.txt') -Value $labPlayer.Id -Encoding ascii
Set-Content -LiteralPath (Join-Path $labState 'active-elf.txt') -Value (Join-Path $PSScriptRoot 'dist/hardware-lab-r4/sector9-hardware-lab.elf') -Encoding ascii
