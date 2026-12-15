from pathlib import Path
import struct,json
ROOT=Path(__file__).resolve().parent
probe=json.loads((ROOT/'build/animation-probe.json').read_text())
print('Hip source:',[(k,v['rigs'][0]['frames'][0]['bones'].get('Character1_Hips')) for k,v in probe.items()])
b=(ROOT/'build/cdroot/encounter/zombie.anim').read_bytes();nv,w,a,wd,ad=struct.unpack_from('<IIIff',b,4)
out=[]
for frame in [0,3,6,9,12,17,21]:
    vs=[struct.unpack_from('<9h',b,24+(frame*nv+i)*18)[:3] for i in range(nv)]
    out.append({'frame':frame,'bounds':[[round(min(v[k] for v in vs)/4096,3),round(max(v[k] for v in vs)/4096,3)] for k in range(3)]})
print(json.dumps(out,indent=2));(ROOT/'build/animation-bounds.json').write_text(json.dumps(out,indent=2))
