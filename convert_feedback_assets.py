from pathlib import Path
import subprocess,json
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parent
B=Path('C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/tools/blender-4.3.2-windows-x64/blender.exe')
jobs=[('daven','6000,12000,18000',['--alpha-cards']),('emily','6000,12000,18000',['--alpha-cards','--weld-lod','0.0001','--preserve-head']),('sage','3000,6000,10080',['--weld-lod','0.0001','--reunwrap'])]
def run(job):
    name,targets,flags=job;out=ROOT/'build/revised-assets'/name;out.mkdir(parents=True,exist_ok=True)
    report=out/'assessment.json'
    if report.exists() and 'lods' in json.loads(report.read_text()):print('Already revised '+name,flush=True);return
    with (out/'conversion.log').open('w') as log:
        subprocess.run([str(B),'--background','--threads','4','--python-exit-code','1','--python',str(ROOT/'stage_new_assets.py'),'--',name],stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run([str(B),'--background','--threads','4','--python-exit-code','1','--python',str(ROOT/'blender_pipeline.py'),'--',str(ROOT/'assets/staged'/(name+'.blend')),str(out),'--targets',targets,*flags],stdout=log,stderr=subprocess.STDOUT,check=True)
    print('Revised '+name,flush=True)
with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(run,jobs))
