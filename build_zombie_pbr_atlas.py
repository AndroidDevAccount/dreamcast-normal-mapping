"""Assemble exact-aligned 2K PBR Normal Atlas and AO-enhanced Albedo for Zombie
directly from the original 4K Texture_*_Normal.tga / Albedo.tga / Occlusion.tga
using build/zombie/atlas-lod0.json coordinates.
"""
from pathlib import Path
import json
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'build' / 'doom3-assets' / 'zombie'
OUT.mkdir(parents=True, exist_ok=True)

layout = json.loads((ROOT / 'build' / 'zombie' / 'atlas-lod0.json').read_text())
cols, rows, margin = layout['cols'], layout['rows'], layout['margin']

# Must match rebuild_zombie_doom3.py HERO_BOX (Blender UV space: v=0 bottom, v=1 top)
HERO_BOX = {
    0: (0.00, 0.36, 0.56, 1.00),  # Body
    3: (0.56, 0.56, 1.00, 1.00),  # Mask
    2: (0.56, 0.24, 1.00, 0.56),  # Armor
    5: (0.00, 0.00, 0.44, 0.36),  # Legs
    4: (0.44, 0.00, 0.72, 0.24),  # Weapon
    1: (0.72, 0.00, 1.00, 0.24),  # Belt_Bolts
}
MARGIN = 0.008

def paste_atlas(size, suffix, fill, ao_mix=False):
    canvas = Image.new('RGB', (size, size), fill)
    for key, cell in layout['cells'].items():
        k = int(key)
        u0, v0, u1, v1 = HERO_BOX[k]
        # Bleed-padded full cell first, then exact margined region on top so bilinear filtering never bleeds black!
        fx0, fy0 = round(u0 * size), round((1.0 - v1) * size)
        fx1, fy1 = round(u1 * size), round((1.0 - v0) * size)
        x0, y0 = round((u0 + MARGIN) * size), round((1.0 - (v1 - MARGIN)) * size)
        x1, y1 = round((u1 - MARGIN) * size), round((1.0 - (v0 + MARGIN)) * size)
        albedo_path = Path(cell['source'])
        tex_path = albedo_path.with_name(albedo_path.name.replace('_Albedo', suffix))
        if not tex_path.exists():
            raise FileNotFoundError(f'Missing {tex_path}')
        src = Image.open(tex_path).convert('RGB')
        if ao_mix:
            # Lift dark skin albedo slightly so normal-mapped muscles & blood read clearly on CRT and emulator
            src = src.point(lambda v: min(255, int(v * 1.32)))
            ao_path = albedo_path.with_name(albedo_path.name.replace('_Albedo', '_Occlusion'))
            if ao_path.exists():
                ao = Image.open(ao_path).convert('L').resize(src.size, Image.Resampling.LANCZOS)
                ao = ao.point(lambda v: 145 + (v * 110) // 255)
                src = ImageChops.multiply(src, Image.merge('RGB', (ao, ao, ao)))
        canvas.paste(src.resize((fx1 - fx0, fy1 - fy0), Image.Resampling.LANCZOS), (fx0, fy0))
        canvas.paste(src.resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS), (x0, y0))
    return canvas

norm_2k = paste_atlas(2048, '_Normal', (128, 128, 255), ao_mix=False)
norm_2k.save(OUT / 'source-normal-atlas-2k.png')
albedo_512 = paste_atlas(512, '_Albedo', (32, 32, 32), ao_mix=True)
albedo_512.save(OUT / 'albedo-ao-512.png')
print('Built aligned 2K PBR normal atlas and AO-enriched 512x512 albedo for zombie!')
