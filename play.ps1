$ErrorActionPreference='Stop'
$sectorRoot=$PSScriptRoot
$emulator=Join-Path $sectorRoot 'tools/flycast.exe'
$discImage=Join-Path $sectorRoot 'dist/sector9-salvage.cdi'
$configFile=Join-Path $sectorRoot 'tools/emu.cfg'
$config=Get-Content -LiteralPath $configFile -Raw
# Capture readback is needed only by automated screenshot tests.
$config=[regex]::Replace($config,'(?m)^rend\.EmulateFramebuffer\s*=.*$','rend.EmulateFramebuffer=no')
if ($config -match '(?m)^FastGDRomLoad\s*=') { $config=[regex]::Replace($config,'(?m)^FastGDRomLoad\s*=.*$','FastGDRomLoad=yes') }
else { $config=$config.Replace('[config]',"[config]`nFastGDRomLoad=yes") }
[IO.File]::WriteAllText($configFile,$config,(New-Object Text.UTF8Encoding($false)))
$playState=Join-Path $sectorRoot 'play-state'
New-Item -ItemType Directory -Path $playState -Force | Out-Null
$player=Start-Process -FilePath $emulator -ArgumentList ('"'+$discImage+'"') -WorkingDirectory $playState -WindowStyle Normal -PassThru
Set-Content -LiteralPath (Join-Path $playState 'process-id.txt') -Value $player.Id -Encoding ascii
Set-Content -LiteralPath (Join-Path $playState 'active-elf.txt') -Value (Join-Path $sectorRoot 'build/sector9.elf') -Encoding ascii
