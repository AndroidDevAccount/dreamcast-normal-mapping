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

# Install clean UV-matched lod0 meshes + lod0 albedo + lod0 normal (+ lod0 cutout) for rooms, NPCs, and props.
# (The Doom 3 animated zombie stays freshly rebuilt from assets/rig/zombie-base.fbx + 4K PBR maps!)
# Tuple: (name, cdroot_folder, source_dir, color_size, normal_size)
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
    ('gargoyle',     'npc/gargoyle',       'build/r5-assets/gargoyle',      256, 256),
    ('iron',         'npc/iron',           'build/iron',                    256, 256),
    ('helmet',       'npc/helmet',         'build/helmet',                  256, 256),
    ('lythos',       'npc/lythos',         'build/lythos-repaired',         256, 256),
    ('zombie2',      'npc/zombie2',        'build/new-assets/zombie2',      256, 256),
    ('flashlight2',  'npc/flashlight2',    'build/new-assets/flashlight2',  256, 256),
]

def find_file(src_dir: Path, names) -> Path:
    for name in names:
        p = src_dir / name
        if p.exists():
            return p
    raise FileNotFoundError(f'None of {names} found in {src_dir}')

# Install matched zombie albedo (with AO) and 512x512 Doom 3 normal map into m3/
z_albedo = DOOM3 / 'zombie' / 'albedo-ao-512.png'
if z_albedo.exists():
    texture(Image.open(z_albedo).convert('RGB'), CD / 'm3' / 'c0.rgb', 512)
    print('Installed AO-enriched 512x512 zombie albedo -> build/cdroot/m3/c0.rgb')
z_norm = DOOM3 / 'zombie' / 'normal-doom3.png'
if z_norm.exists():
    texture(Image.open(z_norm).convert('RGB'), CD / 'm3' / 'n0.sr', 512, 'bump')
    print('Installed matched 512x512 Doom 3 normal map -> build/cdroot/m3/n0.sr')

for name, cd_rel, src_rel, c_size, n_size in INSTALL:
    src_dir = ROOT / src_rel
    mesh_src = src_dir / 'lod0.s9m'
    if not mesh_src.exists():
        print(f'Skipping {name} (missing {mesh_src})')
        continue
    dst = CD / cd_rel
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(mesh_src, dst / 'mesh.bin')
    albedo = find_file(src_dir, ('direct-albedo-lod0.png', 'diffuse-lod0.png', 'diffuse.png'))
    normal = find_file(src_dir, ('normal-lod0.png', 'normal.png'))
    texture(Image.open(albedo).convert('RGB'), dst / 'c.rgb', c_size)
    texture(Image.open(normal).convert('RGB'), dst / 'n.sr', n_size, 'bump')
    texture(Image.new('RGB', (128, 128), (125, 125, 125)), dst / 's.rgb', 128)
    # Preserve matched lod0 alpha cutout if present (e.g. Emily/Daven hair & lashes)
    cutout_path = dst / 'a.argb'
    if (src_dir / 'direct-albedo-lod0.png').exists():
        report_path = src_dir / 'assessment.json'
        if report_path.exists() and json.loads(report_path.read_text()).get('native_cutout'):
            texture(Image.open(src_dir / 'direct-albedo-lod0.png').convert('RGBA'), cutout_path, c_size, 'cutout')
        elif cutout_path.exists():
            cutout_path.unlink()
    elif cutout_path.exists():
        cutout_path.unlink()
    import struct
    _, nv, nf, _ = struct.unpack_from('<4sIII', mesh_src.read_bytes(), 0)
    print(f"Installed matched lod0 {name:12s} -> {cd_rel:18s} ({nf} tris, {nv} verts, C={c_size} N={n_size})")

# Also regenerate industrial wall/font/glow textures if needed
industrial()
print('DOOM3_COMPILE_COMPLETE')
