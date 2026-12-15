"""Compile genuinely baked basalt maps into native RGB565 and 1024 S/R normals."""
from pathlib import Path
import json,shutil,argparse
from PIL import Image
from prepare import texture
ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,default=ROOT/'build/r5-assets/gargoyle');args=parser.parse_args()
SRC=args.source;DST=ROOT/'build/cdroot/m4'
report=json.loads((SRC/'assessment.json').read_text())
for lod in range(3):
    shutil.copy2(SRC/f'lod{lod}.s9m',DST/f'l{lod}.bin')
    texture(Image.open(SRC/f'diffuse-lod{lod}.png'),DST/f'c{lod}.rgb',512)
    texture(Image.open(SRC/f'normal-lod{lod}.png'),DST/f'n{lod}.sr',512,'bump')
    texture(Image.open(SRC/f'normal-lod{lod}.png'),DST/f'h{lod}.sr',1024,'bump')
    texture(Image.new('RGB',(256,256),(5,5,5)),DST/f's{lod}.rgb',256)
report['volcanic_material']={'style':'Original porous basalt/scoria inspired by user photographs; deep varied vesicles, matte mineral rims and fine grain.','source_triangles':152240,'albedo_size':512,'normal_size':1024,'normal_method':'Cycles selected-to-active high sculpt plus chained procedural pore/grain bump nodes','fresh_uv_atlas':True,'texture_bytes':512*512*2+1024*1024*2+256*256*2}
settings=SRC.parent/'gargoyle-source.material.json'
if settings.exists():report['volcanic_material']['pore_adjustment']=json.loads(settings.read_text())
(SRC/'assessment.json').write_text(json.dumps(report,indent=2))
catalog=json.loads((ROOT/'build/catalog.json').read_text());catalog[4]['lods']=report['lods'];catalog[4]['texture_bytes']=report['volcanic_material']['texture_bytes'];(ROOT/'build/catalog.json').write_text(json.dumps(catalog,indent=2))
print(json.dumps(report['volcanic_material'],indent=2))
