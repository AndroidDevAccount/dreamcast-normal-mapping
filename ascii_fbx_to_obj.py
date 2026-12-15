"""Static mesh fallback for the supplied ASCII 7.7 flashlight FBX.
Preserves source vertex positions, polygon-corner normals and indexed UVs.
No animation or arbitrary scene script evaluation.
"""
from pathlib import Path
import re,json
src=Path('assets/newmodels/sci fi flashlight/FlashLight.fbx');s=src.read_text()
def values(name,kind=float):
    m=re.search(r'\b'+name+r':\s*\*\d+\s*\{\s*a:\s*([^}]+)',s)
    return [kind(x) for x in re.split(r'[\s,]+',m[1].strip()) if x] if m else []
v=values('Vertices');n=values('Normals');uv=values('UV');ui=values('UVIndex',int);ix=values('PolygonVertexIndex',int)
lines=['mtllib flashlight.mtl','o FlashLight']
for i in range(0,len(v),3):lines.append('v '+' '.join(str(x) for x in v[i:i+3]))
for i in range(0,len(uv),2):lines.append('vt '+' '.join(str(x) for x in uv[i:i+2]))
for i in range(0,len(n),3):lines.append('vn '+' '.join(str(x) for x in n[i:i+3]))
lines+=['usemtl FlashLight','s 1'];face=[]
for i,index in enumerate(ix):
    end=index<0;index=-index-1 if end else index
    face.append(f'{index+1}/{ui[i]+1}/{i+1}')
    if end:lines.append('f '+' '.join(face));face=[]
out=src.with_suffix('.obj');out.write_text('\n'.join(lines))
base=next(src.parent.rglob('*BaseColor.png'));relative=base.relative_to(src.parent).as_posix()
out.with_name('flashlight.mtl').write_text('newmtl FlashLight\nKd 0.5 0.5 0.5\nmap_Kd '+relative+'\n')
print(json.dumps({'obj':str(out),'vertices':len(v)//3,'polygon_corners':len(ix),'normals':len(n)//3,'uvs':len(uv)//2}))
