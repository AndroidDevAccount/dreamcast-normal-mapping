$ErrorActionPreference='Stop'
$projectRoot=$PSScriptRoot
$desktopRoot=[Environment]::GetFolderPath('Desktop')
$shortcutShell=New-Object -ComObject WScript.Shell
$backupRoot=Join-Path $projectRoot 'snapshots/previous-shortcuts'
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
foreach ($name in @('Play Sector 9 Dreamcast.lnk','Burn Sector 9 Dreamcast.lnk','Sector 9 Disc Files.lnk')) {
    $existing=Join-Path $desktopRoot $name
    if ((Test-Path -LiteralPath $existing) -and -not (Test-Path -LiteralPath (Join-Path $backupRoot $name))) {
        Copy-Item -LiteralPath $existing -Destination (Join-Path $backupRoot $name)
    }
}
$oldPlay=Join-Path $backupRoot 'Play Sector 9 Dreamcast.lnk'
$savedPlay=Join-Path $desktopRoot 'Play Sector 9 Original Showcase.lnk'
if ((Test-Path -LiteralPath $oldPlay) -and -not (Test-Path -LiteralPath $savedPlay)) { Copy-Item -LiteralPath $oldPlay -Destination $savedPlay }
foreach ($name in @('Play Sector 9 Dreamcast.lnk','Play Sector 9 Encounter.lnk')) {
    $shortcut=$shortcutShell.CreateShortcut((Join-Path $desktopRoot $name))
    $shortcut.TargetPath=Join-Path $env:WINDIR 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $shortcut.Arguments='-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "'+(Join-Path $projectRoot 'play.ps1')+'"'
    $shortcut.WorkingDirectory=$projectRoot
    $shortcut.IconLocation=(Join-Path $projectRoot 'tools/flycast.exe')+',0'
    $shortcut.Description='Sector 9: connected native Dreamcast areas, encounters and model inspection'
    $shortcut.Save()
}
$shortcut=$shortcutShell.CreateShortcut((Join-Path $desktopRoot 'Sector 9 Disc Files.lnk'))
$shortcut.TargetPath=Join-Path $env:WINDIR 'explorer.exe'
$shortcut.Arguments='/select,"'+(Join-Path $projectRoot 'dist/sector9-salvage.cdi')+'"'
$shortcut.WorkingDirectory=Join-Path $projectRoot 'dist'
$shortcut.Save()
$shortcut=$shortcutShell.CreateShortcut((Join-Path $desktopRoot 'Burn Sector 9 Dreamcast.lnk'))
$shortcut.TargetPath=Join-Path $projectRoot 'tools/imgburn/ImgBurn.exe'
$shortcut.Arguments='/MODE WRITE /SRC "'+(Join-Path $projectRoot 'dist/sector9-salvage.cdi')+'" /DEST D: /SPEED 8x /VERIFY YES /PORTABLE /SETTINGS "'+(Join-Path $projectRoot 'tools/imgburn/ImgBurn.ini')+'" /LOG "'+(Join-Path $projectRoot 'dist/ImgBurn.log')+'"'
$shortcut.WorkingDirectory=Join-Path $projectRoot 'tools/imgburn'
$shortcut.IconLocation=$shortcut.TargetPath+',0'
$shortcut.Description='Prepare the verified Sector 9 CDI for CD-R writing; press Write in ImgBurn when ready'
$shortcut.Save()
Write-Output 'Updated Play, Encounter, Burn and Disc Files shortcuts; preserved the Original Showcase shortcut.'
