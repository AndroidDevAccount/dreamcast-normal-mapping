"""Reproducible native conversion of the newly supplied assets (two jobs at a time)."""
from pathlib import Path
import subprocess,json,math,argparse
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
ROOT=Path(__file__).resolve().parent
B=Path('C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/tools/blender-4.3.2-windows-x64/blender.exe')
p=argparse.ArgumentParser();p.add_argument('--only',nargs='*');p.add_argument('--force',action='store_true');a=p.parse_args()
green=Image.new('RGB',(256,256))
for y in range(256):
    for x in range(256):
        n=((x*7937+y*5791+x*y*13)%101)/100;wide=math.sin(x*.17)*math.sin(y*.13)*8
        green.putpixel((x,y),(int(23+n*40+wide),int(72+n*90+wide),int(14+n*31)))
green.save(ROOT/'build/sage-green.png')
jobs=[('daven','6000,12000,18000'),('emily','6000,12000,18000'),('sage','3000,6000,10080'),('zombie2','6000,12000,20457'),('handgun','1000,2500,4776'),('flamethrower','1200,3000,7594'),('flashlight','906'),('flashlight2','1000,3000,6000'),('sword','1000,2500,3940'),('corridor','6000'),('dungeon','6000')]
def run(job):
    name,targets=job
    if a.only and name not in a.only:return
    out=ROOT/'build/new-assets'/name;out.mkdir(parents=True,exist_ok=True)
    report=out/'assessment.json'
    if not a.force and report.exists() and 'lods' in (d:=json.loads(report.read_text())) and (name!='emily' or d.get('lod_weld')):print('Already converted '+name,flush=True);return
    with (out/'conversion.log').open('w') as log:
        subprocess.run([str(B),'--background','--threads','4','--python-exit-code','1','--python',str(ROOT/'stage_new_assets.py'),'--',name],stdout=log,stderr=subprocess.STDOUT,check=True)
        extra=['--weld-lod','0.0001'] if name=='emily' else []
        subprocess.run([str(B),'--background','--threads','4','--python-exit-code','1','--python',str(ROOT/'blender_pipeline.py'),'--',str(ROOT/'assets/staged'/(name+'.blend')),str(out),'--targets',targets,*extra],stdout=log,stderr=subprocess.STDOUT,check=True)
    print('Converted '+name,flush=True)
failures=[]
with ThreadPoolExecutor(max_workers=2) as pool:
    futures=[(name,pool.submit(run,(name,targets))) for name,targets in jobs]
    for name,future in futures:
        try:future.result()
        except Exception as e:failures.append(name);print('FAILED '+name+': '+str(e),flush=True)
if failures:raise RuntimeError('Conversion failures: '+', '.join(failures))
