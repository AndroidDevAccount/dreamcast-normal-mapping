param([string]$Source='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/assets/imports/user/gargoyle/SAMPLE.obj',[string]$Blender='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/tools/blender-4.3.2-windows-x64/blender.exe')
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
 & $Blender --background --threads 6 --python-exit-code 1 --python basalt_colored_material.py -- $Source build/r5-colored/gargoyle-source.blend
 if($LASTEXITCODE){throw 'Basalt source generation failed'}
 & $Blender --background --threads 6 --python-exit-code 1 --python blender_pipeline.py -- build/r5-colored/gargoyle-source.blend build/r5-colored/gargoyle --targets 6000,12000,24000 --reunwrap --bake-size 1024 --bake-cage 0.025 --bake-distance 0.12
 if($LASTEXITCODE){throw 'Basalt bake failed'}
 python compile_gargoyle_lava.py --source build/r5-colored/gargoyle
 if($LASTEXITCODE){throw 'Basalt texture conversion failed'}
 python museum_assets.py --model 4
 if($LASTEXITCODE){throw 'Museum mesh conversion failed'}
} finally {Pop-Location}
