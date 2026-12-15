"""Inspect every distinct supplied model; identical archive duplicates reuse reports."""
from pathlib import Path
import subprocess,json,hashlib,re
ROOT=Path(__file__).resolve().parent
BLENDER=ROOT/'tools/blender-4.3.2-windows-x64/blender.exe'
inv=json.loads((ROOT/'build/inventory.json').read_text());results=[];hashes={}
for rel in inv['models']:
    # Unity's editor package-cache examples are inventoried but aren't the supplied zombie assets.
    if '\\Library\\' in rel:continue
    src=ROOT/rel;digest=hashlib.sha256(src.read_bytes()).hexdigest()
    slug=re.sub('[^A-Za-z0-9_-]','_',src.stem)[:60]+'-'+digest[:8]
    out=ROOT/'build/assessments'/slug
    if digest not in hashes:
        out.mkdir(parents=True,exist_ok=True)
        if not (out/'assessment.json').exists():
            with (out/'blender.log').open('w') as log:
                proc=subprocess.run([str(BLENDER),'--background','--python',str(ROOT/'blender_pipeline.py'),'--',str(src),str(out),'--inspect-only'],stdout=log,stderr=subprocess.STDOUT)
            if not (out/'assessment.json').exists():
                results.append({'source':rel,'error':'Blender inspection failed; see '+str(out/'blender.log')});continue
        hashes[digest]=str(out.relative_to(ROOT))
    report=json.loads((ROOT/hashes[digest]/'assessment.json').read_text())
    results.append({'source':rel,'sha256':digest,'report':hashes[digest], 'totals':report['totals'], 'materials':report['material_count'],'armatures':report['armatures'],'animations':report['animations']})
    (ROOT/'build/model-assessments.json').write_text(json.dumps(results,indent=2))
    print(json.dumps(results[-1]),flush=True)
