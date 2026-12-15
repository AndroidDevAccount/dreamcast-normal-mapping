param(
    [string]$Source='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/assets/imports/user/gargoyle/SAMPLE.obj',
    [string]$Blender='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/tools/blender-4.3.2-windows-x64/blender.exe',
    [string]$Variant='r5-assets',
    [double]$PoreFrequency=1,
    [switch]$VariedPores
)
$ErrorActionPreference='Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $materialArgs=@($Source,"build/$Variant/gargoyle-source.blend",'--pore-frequency',$PoreFrequency.ToString([Globalization.CultureInfo]::InvariantCulture))
    if($VariedPores){$materialArgs+='--varied-pores'}
    & $Blender --background --threads 6 --python-exit-code 1 --python gargoyle_lava_material.py -- @materialArgs
    if($LASTEXITCODE){throw 'Volcanic material authoring failed'}
    & $Blender --background --threads 6 --python-exit-code 1 --python blender_pipeline.py -- "build/$Variant/gargoyle-source.blend" "build/$Variant/gargoyle" --targets 6000,12000,24000 --reunwrap --bake-size 1024 --bake-cage 0.025 --bake-distance 0.12
    if($LASTEXITCODE){throw 'High-to-low volcanic material baking failed'}
    python compile_gargoyle_lava.py --source "build/$Variant/gargoyle"
    if($LASTEXITCODE){throw 'Native volcanic texture conversion failed'}
    python museum_assets.py --model 4
    if($LASTEXITCODE){throw 'Gargoyle museum distance mesh failed'}
} finally {Pop-Location}
