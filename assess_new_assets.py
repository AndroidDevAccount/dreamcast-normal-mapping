from pathlib import Path
import subprocess,json,hashlib
from PIL import Image
ROOT=Path(__file__).resolve().parent
B=Path('C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/tools/blender-4.3.2-windows-x64/blender.exe')
inv=json.loads((ROOT/'build/new-assets-inventory.json').read_text());results={}
for family,item in inv['families'].items():
    textures=[]
    for rel in item['textures']:
        try:
            with Image.open(ROOT/rel) as im:textures.append({'file':rel,'size':list(im.size),'mode':im.mode})
        except Exception as e:textures.append({'file':rel,'error':str(e)})
    models=[]
    # Prefer interchange meshes, assessing animation FBXs as well. .max is
    # inventoried but needs an export from 3ds Max; do not pretend to import it.
    paths=[ROOT/p for p in item['models'] if Path(p).suffix.lower() in ('.fbx','.glb','.gltf')]
    if not paths:paths=[ROOT/p for p in item['models'] if Path(p).suffix.lower()=='.obj']
    for src in paths:
        digest=hashlib.sha256(src.read_bytes()).hexdigest();out=ROOT/'build/new-assessments'/digest[:12];out.mkdir(parents=True,exist_ok=True)
        if not (out/'assessment.json').exists():
            with (out/'inspection.log').open('w') as log:
                subprocess.run([str(B),'--background','--threads','4','--python-exit-code','1','--python',str(ROOT/'blender_pipeline.py'),'--',str(src),str(out),'--inspect-only'],stdout=log,stderr=subprocess.STDOUT,check=True)
        d=json.loads((out/'assessment.json').read_text());models.append({'source':str(src.relative_to(ROOT)),'sha256':digest,'report':str(out.relative_to(ROOT)),**d})
        print(f"{family} / {src.name}: {d['totals']['triangles']} triangles, {d['material_count']} materials, {len(d['armatures'])} rigs, {len(d['animations'])} actions",flush=True)
    results[family]={'models':models,'textures':textures,'unsupported_max_only':not bool(paths) and any(Path(p).suffix.lower()=='.max' for p in item['models'])}
    (ROOT/'build/new-assets-assessment.json').write_text(json.dumps(results,indent=2))
