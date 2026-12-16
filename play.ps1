param([switch]$Stock)
$ErrorActionPreference='Stop'
$sectorRoot=$PSScriptRoot
$strictEmulator=Join-Path $sectorRoot 'tools/flycast-strict/flycast.exe'
$useStrict=(-not $Stock) -and (Test-Path -LiteralPath $strictEmulator)
$emulator=if($useStrict){ $strictEmulator } else { Join-Path $sectorRoot 'tools/flycast.exe' }
$discImage=Join-Path $sectorRoot 'dist/sector9-salvage.cdi'
$configFile=Join-Path (Split-Path -Parent $emulator) 'emu.cfg'
$strictVal=if($useStrict){ 'yes' } else { 'no' }
if (Test-Path -LiteralPath $configFile) {
    $config=Get-Content -LiteralPath $configFile -Raw
    $config=[regex]::Replace($config,'(?m)^rend\.EmulateFramebuffer\s*=.*$','rend.EmulateFramebuffer=no')
    foreach ($kv in @(@('FastGDRomLoad','yes'),@('pvr.StrictTAValidation',$strictVal),@('pvr.StrictTiming',$strictVal))) {
        $k=[regex]::Escape($kv[0]); $v=$kv[1]
        if ($config -match "(?m)^$k\s*=") { $config=[regex]::Replace($config,"(?m)^$k\s*=.*$","$($kv[0])=$v") }
        else { $config=$config.Replace('[config]',"[config]`n$($kv[0])=$v") }
    }
    if ($useStrict) {
        if ($config -match '(?m)^\[input\]') {
            if ($config -match '(?m)^MouseToStick\s*=') { $config=[regex]::Replace($config,'(?m)^MouseToStick\s*=.*$','MouseToStick=yes') }
            else { $config=$config.Replace('[input]',"[input]`nMouseToStick=yes") }
        } else {
            $config += "`n[input]`nMouseToStick=yes`nMouseSensitivity=100`n"
        }
    }
} else {
    $config="[config]`nUseReios=yes`nDreamcast.Region=1`nDreamcast.Language=1`nDynarec.Enabled=yes`nFastGDRomLoad=yes`nDreamcast.RamMod32MB=no`nrend.EmulateFramebuffer=no`npvr.StrictTAValidation=$strictVal`npvr.StrictTiming=$strictVal`nrend.NativeDepthInterpolation=yes`nrend.Resolution=480`nrend.PerPixelLayers=64`npvr.rend=6`nDiscordPresence=no`n[input]`nMouseToStick=$strictVal`nMouseSensitivity=100`n"
}
[IO.File]::WriteAllText($configFile,$config,(New-Object Text.UTF8Encoding($false)))
$playState=Join-Path $sectorRoot 'play-state'
New-Item -ItemType Directory -Path $playState -Force | Out-Null
$player=Start-Process -FilePath $emulator -ArgumentList ('"'+$discImage+'"') -WorkingDirectory $playState -WindowStyle Normal -PassThru
Set-Content -LiteralPath (Join-Path $playState 'process-id.txt') -Value $player.Id -Encoding ascii
Set-Content -LiteralPath (Join-Path $playState 'active-elf.txt') -Value (Join-Path $sectorRoot 'build/sector9.elf') -Encoding ascii
