"""Inventory/extract user assets into this project only, retaining originals."""
from pathlib import Path
import subprocess,json,re,shutil,sys
from PIL import Image
ROOT=Path(__file__).resolve().parent
source=Path(sys.argv[1]).resolve()
dest=ROOT/'assets/imports/user';dest.mkdir(parents=True,exist_ok=True)
seven=Path('C:/Program Files/7-Zip/7z.exe')
files=[];archives=[]
for f in source.rglob('*'):
    if not f.is_file():continue
    rel=f.relative_to(source);files.append({'path':str(rel),'bytes':f.stat().st_size})
    if f.suffix.lower() in ('.zip','.rar','.7z'):
        result=subprocess.run([str(seven),'l','-slt',str(f)],capture_output=True,text=True,encoding='utf-8',errors='replace',check=True)
        entries=[]
        for block in result.stdout.split('----------')[-1].split('\n\n'):
            entry=dict(line.split(' = ',1) for line in block.splitlines() if ' = ' in line)
            if 'Path' not in entry:continue
            # Reject paths escaping the output, including absolute/drive-qualified entries.
            name=entry['Path'].replace('\\','/')
            if name.startswith('/') or ':' in name or '..' in Path(name).parts:raise ValueError('Unsafe archive path: '+name)
            entries.append({'path':name,'bytes':int(entry.get('Size','0'))})
        archives.append({'file':str(rel),'entries':entries})
        out=dest/rel.parent/re.sub(r'[^A-Za-z0-9_-]','_',f.stem)
        out.mkdir(parents=True,exist_ok=True)
        if not (out/'.extracted').exists():
            subprocess.run([str(seven),'x','-y','-bso0','-bsp0','-o'+str(out),str(f)],check=True)
            (out/'.extracted').write_text(str(f))
    else:
        to=dest/rel;to.parent.mkdir(parents=True,exist_ok=True)
        if not to.exists():shutil.copy2(f,to)
images=[];models=[]
for f in dest.rglob('*'):
    if not f.is_file():continue
    if f.suffix.lower() in ('.glb','.gltf','.blend','.fbx','.obj','.stl'):models.append(str(f.relative_to(ROOT)))
    if f.suffix.lower() in ('.png','.jpg','.jpeg','.tga','.bmp','.tif','.tiff'):
        try:
            with Image.open(f) as im:images.append({'file':str(f.relative_to(ROOT)),'size':list(im.size),'mode':im.mode})
        except Exception as e:images.append({'file':str(f),'error':str(e)})
report={'original_directory':str(source),'original_files':files,'archives':archives,'models':models,'images':images}
(ROOT/'build/inventory.json').write_text(json.dumps(report,indent=2))
print(json.dumps({'models':models,'image_count':len(images),'archive_count':len(archives)},indent=2))
