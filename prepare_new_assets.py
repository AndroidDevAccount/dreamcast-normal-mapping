from pathlib import Path
import json,shutil
from PIL import Image
from prepare import compile_model,texture
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'build/cdroot'
catalog=json.loads((ROOT/'build/catalog.json').read_text())[:7]
def asset_source(name):
    repaired=ROOT/'build/r4-assets'/name
    if (repaired/'assessment.json').exists() and 'lods' in json.loads((repaired/'assessment.json').read_text()):return repaired
    revised=ROOT/'build/revised-assets'/name
    return revised if (revised/'assessment.json').exists() and 'lods' in json.loads((revised/'assessment.json').read_text()) else ROOT/'build/new-assets'/name
jobs=[('daven','DAVEN'),('emily','EMILY'),('sage','GREEN SAGE'),('zombie2','ZOMBIE - NEW'),('handgun','SCI-FI HANDGUN'),('flamethrower','FLAMETHROWER'),('sword','SLOTH SWORD'),('flashlight','SCI-FI FLASHLIGHT'),('flashlight2','CLASSIC FLASHLIGHT')]
for name,label in jobs:catalog.append(compile_model(asset_source(name),len(catalog),label))
(ROOT/'build/catalog.json').write_text(json.dumps(catalog,indent=2))
(OUT/'models.txt').write_text(str(len(catalog))+'\n'+''.join(f"{m['directory']} {len(m['lods'])} {m['name']}\n" for m in catalog))
def make_asset(name,folder,color_size,normal_size,source=None):
    src=source or asset_source(name);dst=OUT/folder;dst.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src/'lod0.s9m',dst/'mesh.bin')
    def image(role):
        choices=[src/f'direct-albedo-lod0.png'] if role=='diffuse' else []
        choices+=[src/f'{role}-lod0.png',src/f'{role}.png']
        return Image.open(next(p for p in choices if p.exists())).convert('RGB')
    texture(image('diffuse'),dst/'c.rgb',color_size);texture(image('normal'),dst/'n.sr',normal_size,'bump')
    texture(Image.new('RGB',(128,128),(125,125,125)),dst/'s.rgb',128)
    report=json.loads((src/'assessment.json').read_text())
    if report.get('native_cutout'):texture(Image.open(src/'direct-albedo-lod0.png').convert('RGBA'),dst/'a.argb',color_size,'cutout')
for name in ('handgun','flamethrower','sword'):make_asset(name,'props/'+name,256,256)
make_asset('flashlight','props/flashlight',128,128)
for name in ('daven','emily','zombie2'):make_asset(name,'npc/'+name,256,256)
make_asset('sage','npc/sage',128,128)
for name in ('sun','hollow'):make_asset(name,'npc/'+name,256,128,ROOT/'build'/name)
make_asset('corridor','rooms/corridor',512,256)
make_asset('dungeon','rooms/dungeon',256,256)
bounds=json.loads((ROOT/'build/corridor-bounds.json').read_text())
(OUT/'rooms/meta.txt').write_text(f"{bounds['length']:.6f} {bounds['height']:.6f}\n")
(ROOT/'build/new-assets-native.json').write_text(json.dumps({'catalog':catalog[7:],'corridor':bounds,'environment_texture_bytes':512*512*2+256*256*2,'npc_texture_bytes':256*256*4+128*128*2,'weapon_texture_bytes':256*256*4},indent=2))
print('Prepared nine new exhibits, two rooms, three weapons, flashlight and NPC assets.')
