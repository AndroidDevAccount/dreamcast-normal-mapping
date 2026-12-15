"""Reproduce the supplied model conversions from project-local import copies."""
from pathlib import Path
import subprocess,json,re,argparse
from PIL import Image
ROOT=Path(__file__).resolve().parent
OLD=Path('C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9')
p=argparse.ArgumentParser();p.add_argument('--source-root',type=Path,default=OLD/'assets/imports');p.add_argument('--blender',type=Path,default=OLD/'tools/blender-4.3.2-windows-x64/blender.exe');a=p.parse_args()
B=a.blender;SOURCE=a.source_root
jobs=[
 ('helmet','assets/imports/DamagedHelmet.glb','6000,12000,15452'),
 ('hollow','assets/imports/user/Hollowmourn__the_Silent_Blade/Hollowmourn, the Silent Blade.glb','6000,12000,24000'),
 ('sun','assets/imports/user/sun knight/SunKnightWarrior.fbx','6000,12000,24000'),
 ('gargoyle','assets/imports/user/gargoyle/SAMPLE.obj','6000,12000,24000'),
 ('iron','assets/imports/user/iron stalker/Iron-Stalker-FBX-v004/Iron-Stalker.fbx','6000,12000,24000'),
 ('zombie','assets/imports/user/Zombie_Monster_package/Zombie Monster package/Animation FBX/Base mesh.fbx','6000,12000,23279'),
 ('lythos-repaired','assets/imports/user/lythos robot/Lythos.fbx','12000,18000,24000')]
# Preassemble UDIM sources with explicit bounds; avoids missing-tile reader differences
# between Blender versions while retaining each source tile's UV placement.
tiles={}
for f in (SOURCE/'user/lythos robot').rglob('*.png'):
    m=re.match(r'Lythos_(.+)_(BaseColor|Normal|Roughness|Metallic|Emissive)\.(\d+)\.png$',f.name)
    if m:tiles.setdefault(m[1]+'_'+m[2],[]).append((int(m[3]),f))
udim=ROOT/'build/udim_sources';udim.mkdir(exist_ok=True);manifest={}
for key,files in tiles.items():
    us=[(n-1001)%10 for n,f in files];vs=[(n-1001)//10 for n,f in files]
    u,v=min(us),min(vs);cols=max(us)-u+1;rows=max(vs)-v+1;path=udim/(key+'.png')
    if not path.exists():
        atlas=Image.new('RGB',(cols*512,rows*512),(128,128,255) if key.endswith('Normal') else (0,0,0))
        for n,f in files:
            with Image.open(f) as im:atlas.paste(im.convert('RGB').resize((512,512),Image.Resampling.LANCZOS),(((n-1001)%10-u)*512,(rows-1-((n-1001)//10-v))*512))
        atlas.save(path)
    manifest[key]={'file':str(path),'u':u,'v':v,'cols':cols,'rows':rows}
(udim/'manifest.json').write_text(json.dumps(manifest,indent=2))
for name,rel,targets in jobs:
    out=ROOT/'build'/name
    # Skip completed selected-to-active bakes, not the earlier direct-map prototype.
    report=out/'assessment.json'
    if report.exists() and json.loads(report.read_text()).get('pipeline_version',0)>=2:
        print('Already baked '+name,flush=True);continue
    print('Baking '+name,flush=True)
    with (ROOT/'build'/f'{name}-convert.log').open('w') as log:
        extra=['--solid-remesh','0.012'] if name=='lythos-repaired' else []
        subprocess.run([str(B),'--background','--threads','8','--python-exit-code','1','--python',str(ROOT/'blender_pipeline.py'),'--',str(SOURCE/Path(rel).relative_to('assets/imports')),str(out),'--targets',targets,*extra],stdout=log,stderr=subprocess.STDOUT,check=True)
    if not report.exists() or 'lods' not in json.loads(report.read_text()):raise RuntimeError('Conversion failed: '+name)
    print('Finished '+name,flush=True)
