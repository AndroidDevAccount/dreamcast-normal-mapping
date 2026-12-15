from pathlib import Path
import struct,json,math,hashlib
ROOT=Path(__file__).resolve().parent
out={}
for name in ('sun','hollow','lythos'):
    d=(ROOT/'build'/name/'lod0.s9m').read_bytes();nv,nf=struct.unpack_from('<II',d,4)
    vs=[struct.unpack_from('<8f',d,16+32*i) for i in range(nv)];bad=small=0
    for i in range(nf):
        f=struct.unpack_from('<4H6f',d,16+32*nv+32*i);a,b,c=[vs[k] for k in f[:3]]
        u=[b[j]-a[j] for j in range(3)];v=[c[j]-a[j] for j in range(3)]
        n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
        bad+=sum(n[j]*(a[j+3]+b[j+3]+c[j+3]) for j in range(3))<0
        small+=sum(x*x for x in n)<1e-12
    out[name]={'vertices':nv,'triangles':nf,'normals_opposed_to_winding':bad,'degenerates':small}
(ROOT/'build/geometry-audit.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
baseline={str(p.relative_to(ROOT/'build/cdroot')):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'build/cdroot').rglob('*.bin')}
if not (ROOT/'build/baseline-mesh-hashes.json').exists():(ROOT/'build/baseline-mesh-hashes.json').write_text(json.dumps(baseline,indent=2))
