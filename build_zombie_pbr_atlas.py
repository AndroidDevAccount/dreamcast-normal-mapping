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

def paste_atlas(size, suffix, fill, ao_mix=False):
    canvas = Image.new('RGB', (size, size), fill)
    for key, cell in layout['cells'].items():
        k = int(key)
        cx, cy = k % cols, k // cols
        x0 = round((cx + margin) * size / cols)
        x1 = round((cx + 1 - margin) * size / cols)
        y0 = round((1 - (cy + 1 - margin) / rows) * size)
        y1 = round((1 - (cy + margin) / rows) * size)
        albedo_path = Path(cell['source'])
        tex_path = albedo_path.with_name(albedo_path.name.replace('_Albedo', suffix))
        if not tex_path.exists():
            raise FileNotFoundError(f'Missing {tex_path}')
        tile = Image.open(tex_path).convert('RGB').resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
        if ao_mix:
            ao_path = albedo_path.with_name(albedo_path.name.replace('_Albedo', '_Occlusion'))
            if ao_path.exists():
                ao = Image.open(ao_path).convert('L').resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
                ao = ao.point(lambda v: 115 + (v * 140) // 255)
                tile = ImageChops.multiply(tile, Image.merge('RGB', (ao, ao, ao)))
        canvas.paste(tile, (x0, y0))
    return canvas

norm_2k = paste_atlas(2048, '_Normal', (128, 128, 255), ao_mix=False)
norm_2k.save(OUT / 'source-normal-atlas-2k.png')
albedo_512 = paste_atlas(512, '_Albedo', (32, 32, 32), ao_mix=True)
albedo_512.save(OUT / 'albedo-ao-512.png')
print('Built aligned 2K PBR normal atlas and AO-enriched 512x512 albedo for zombie!')
