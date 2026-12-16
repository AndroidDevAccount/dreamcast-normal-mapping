"""Install Doom 3 welded low-poly meshes + freshly baked high-to-low normal maps
into build/cdroot/ for the Dreamcast connected-corridors build.
"""
from pathlib import Path
import json, shutil
from PIL import Image
from prepare import texture, industrial

ROOT = Path(__file__).resolve().parent
DOOM3 = ROOT / 'build' / 'doom3-assets'
CD = ROOT / 'build' / 'cdroot'

# Map doom3 asset -> (cdroot_folder, color_source_dir, color_size, normal_size)
INSTALL = [
    ('emily',        'npc/emily',          'build/r4-assets/emily',         256, 256),
    ('daven',        'npc/daven',          'build/revised-assets/daven',    256, 256),
    ('sun',          'npc/sun',            'build/sun',                     256, 256),
    ('hollow',       'npc/hollow',         'build/hollow',                  256, 256),
    ('sage',         'npc/sage',           'build/revised-assets/sage',     128, 128),
    ('corridor',     'rooms/corridor',     'build/new-assets/corridor',     512, 256),
    ('dungeon',      'rooms/dungeon',      'build/new-assets/dungeon',      256, 256),
    ('handgun',      'props/handgun',      'build/new-assets/handgun',      256, 256),
    ('flamethrower', 'props/flamethrower', 'build/new-assets/flamethrower', 256, 256),
    ('sword',        'props/sword',        'build/new-assets/sword',        256, 256),
    ('flashlight',   'props/flashlight',   'build/new-assets/flashlight',   128, 128),
]

def find_albedo(src_dir: Path) -> Path:
    for name in ('direct-albedo-lod0.png', 'diffuse-lod0.png', 'diffuse.png'):
        p = src_dir / name
        if p.exists():
            return p
    raise FileNotFoundError(f'No albedo found in {src_dir}')

# Install matched zombie albedo (with AO) and 512x512 Doom 3 normal map into m3/
z_albedo = DOOM3 / 'zombie' / 'albedo-ao-512.png'
if z_albedo.exists():
    texture(Image.open(z_albedo).convert('RGB'), CD / 'm3' / 'c0.rgb', 512)
    print('Installed AO-enriched 512x512 zombie albedo -> build/cdroot/m3/c0.rgb')
z_norm = DOOM3 / 'zombie' / 'normal-doom3.png'
if z_norm.exists():
    texture(Image.open(z_norm).convert('RGB'), CD / 'm3' / 'n0.sr', 512, 'bump')
    print('Installed matched 512x512 Doom 3 normal map -> build/cdroot/m3/n0.sr')

for name, cd_rel, color_rel, c_size, n_size in INSTALL:
    d = DOOM3 / name
    if not (d / 'mesh.bin').exists():
        print(f'Skipping {name} (not baked yet)')
        continue
    dst = CD / cd_rel
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(d / 'mesh.bin', dst / 'mesh.bin')
    src_color = ROOT / color_rel
    albedo = find_albedo(src_color)
    texture(Image.open(albedo).convert('RGB'), dst / 'c.rgb', c_size)
    texture(Image.open(d / 'normal-doom3.png').convert('RGB'), dst / 'n.sr', n_size, 'bump')
    texture(Image.new('RGB', (128, 128), (125, 125, 125)), dst / 's.rgb', 128)
    # Preserve alpha cutout if present (e.g. Emily's hair/lashes)
    if (src_color / 'direct-albedo-lod0.png').exists():
        report_path = src_color / 'assessment.json'
        if report_path.exists() and json.loads(report_path.read_text()).get('native_cutout'):
            texture(Image.open(src_color / 'direct-albedo-lod0.png').convert('RGBA'), dst / 'a.argb', c_size, 'cutout')
    meta = json.loads((d / 'doom3-meta.json').read_text())
    print(f"Installed {name:12s} -> {cd_rel:18s} ({meta['baked_tris']} tris, {meta['baked_verts']} verts, C={c_size} N={n_size})")

# Also regenerate industrial wall/font/glow textures if needed
industrial()
print('DOOM3_COMPILE_COMPLETE')
