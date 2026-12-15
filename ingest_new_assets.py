"""Read new downloads; inventory variants and extract selected interchange files.
Original downloads and the previous native showcase are never changed.
"""
from pathlib import Path
import json,subprocess,shutil,hashlib,re
ROOT=Path(__file__).resolve().parent
SOURCE=Path('C:/Users/golup/OneDrive/Documents/Dreamcast')
OUT=ROOT/'assets/newmodels';OUT.mkdir(parents=True,exist_ok=True)
SEVEN='C:/Program Files/7-Zip/7z.exe'
choices={
 'Daven':['FBX+T-Pose.zip','Run+Animation.zip','textures.zip'],
 'Emily':['Emily_FBX_Idle+Animation.zip','Emily_FBX_Walk+Animation.zip','textures.zip'],
 'flamethrower':['Flamethrower_fbx.rar'],
 'flashlight high poly':None,
 'green monster':None,
 'medieval dungeon':['Models+++Textures+(FBX+++TGA+4k).zip'],
 'Music':None,
 'sci fi corridor':['Sci+Fi+Corridor_Fbx.zip'],
 'sci fi flashlight':['FlashLight.zip','FlashLight.fbx'],
 'sci fi handgun':['FBX.zip','Textures.zip'],
 'sloth sword':['gltf.zip'],
 'zombie':['zombi.FBX','Pbr.rar'],
}
report={'source':str(SOURCE),'families':{}}
for family,selected in choices.items():
    folder=SOURCE/family;dest=OUT/family;dest.mkdir(parents=True,exist_ok=True)
    entry={'original_files':[],'archives':[],'selected_files':selected,'models':[],'textures':[]}
    for src in sorted(folder.rglob('*')):
        if not src.is_file():continue
        entry['original_files'].append({'file':str(src.relative_to(folder)),'bytes':src.stat().st_size})
        if src.suffix.lower() in ('.zip','.rar','.7z'):
            listed=subprocess.run([SEVEN,'l','-slt',str(src)],capture_output=True,text=True,encoding='utf-8',errors='replace',check=True).stdout
            items=[]
            for block in listed.split('----------')[-1].split('\n\n'):
                fields=dict(line.split(' = ',1) for line in block.splitlines() if ' = ' in line)
                if 'Path' not in fields:continue
                name=fields['Path'].replace('\\','/')
                if name.startswith('/') or ':' in name or '..' in Path(name).parts:raise ValueError(name)
                if fields.get('Folder')!='+':items.append({'file':name,'bytes':int(fields.get('Size','0'))})
            entry['archives'].append({'file':src.name,'contents':items})
            if selected is not None and src.name not in selected:continue
            target=dest/re.sub('[^A-Za-z0-9_-]','_',src.stem);target.mkdir(exist_ok=True)
            marker=target/'.extracted'
            if not marker.exists():
                # Handgun package contains many duplicate resolutions; select
                # 2K (or smaller) maps when explicitly labelled, retaining metadata.
                names=[i['file'] for i in items]
                if family=='sci fi handgun' and src.name=='Textures.zip':
                    chosen=[n for n in names if not re.search(r'(^|[/_ -])(4k|8k|4096|8192)([/_. -]|$)',n,re.I)]
                    if chosen:names=chosen
                listing=target/'extract-list.txt';listing.write_text('\n'.join(names),encoding='utf-8')
                subprocess.run([SEVEN,'x','-y','-bso0','-bsp0','-scsUTF-8','-o'+str(target),str(src),'@'+str(listing)],check=True)
                marker.write_text(str(src))
        elif selected is None or src.name in selected:
            target=dest/src.relative_to(folder);target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists():shutil.copy2(src,target)
    for f in dest.rglob('*'):
        if f.suffix.lower() in ('.fbx','.glb','.gltf','.obj','.blend','.max','.3ds'):
            entry['models'].append(str(f.relative_to(ROOT)))
        elif f.suffix.lower() in ('.png','.jpg','.jpeg','.tga','.tif'):
            entry['textures'].append(str(f.relative_to(ROOT)))
    report['families'][family]=entry
    (ROOT/'build/new-assets-inventory.json').write_text(json.dumps(report,indent=2))
    print(f"{family}: {len(entry['models'])} selected model files, {len(entry['textures'])} textures",flush=True)
