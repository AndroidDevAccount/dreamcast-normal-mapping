$ErrorActionPreference='Stop'
$labRoot=$PSScriptRoot
$labDesktop=[Environment]::GetFolderPath('Desktop')
$labShell=New-Object -ComObject WScript.Shell
$labShortcut=$labShell.CreateShortcut((Join-Path $labDesktop 'Play Sector 9 Hardware Tests.lnk'))
$labShortcut.TargetPath=Join-Path $env:WINDIR 'System32/WindowsPowerShell/v1.0/powershell.exe'
$labShortcut.Arguments='-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "'+(Join-Path $labRoot 'play-hardware-lab.ps1')+'"'
$labShortcut.WorkingDirectory=$labRoot
$labShortcut.IconLocation=(Join-Path $labRoot 'tools/flycast-r4/flycast.exe')+',0'
$labShortcut.Save()
$labShortcut=$labShell.CreateShortcut((Join-Path $labDesktop 'Burn Sector 9 Hardware Tests.lnk'))
$labShortcut.TargetPath=Join-Path $labRoot 'tools/imgburn/ImgBurn.exe'
$labShortcut.Arguments='/MODE WRITE /SRC "'+(Join-Path $labRoot 'dist/hardware-lab-r4/sector9-hardware-lab-r4.cdi')+'" /DEST D: /SPEED 8x /VERIFY YES /PORTABLE /SETTINGS "'+(Join-Path $labRoot 'tools/imgburn/ImgBurn.ini')+'" /LOG "'+(Join-Path $labRoot 'dist/hardware-lab-r4/ImgBurn.log')+'"'
$labShortcut.WorkingDirectory=Join-Path $labRoot 'tools/imgburn'
$labShortcut.Description='Prepare the separate R4 diagnostic CDI. Press Write when ready.'
$labShortcut.Save()
$labShortcut=$labShell.CreateShortcut((Join-Path $labDesktop 'Sector 9 Hardware Test Files.lnk'))
$labShortcut.TargetPath=Join-Path $env:WINDIR 'explorer.exe'
$labShortcut.Arguments='"'+(Join-Path $labRoot 'dist/hardware-lab-r4')+'"'
$labShortcut.Save()
Write-Output 'Created separate Play, Burn and Files shortcuts for the hardware tests.'
