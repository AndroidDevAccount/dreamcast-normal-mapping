from pathlib import Path
import struct,json
ROOT=Path(__file__).resolve().parent;CD=ROOT/'build/cdroot'
def fnv(data):
    h=2166136261
    for v in data:h=((h^v)*16777619)&0xffffffff
    return h
lines=[]
obsolete=CD/'lab-checksums.txt'
if obsolete.exists():obsolete.unlink()
for p in sorted(CD.rglob('*')):
    if not p.is_file() or p.name=='labcrc.txt':continue
    data=p.read_bytes();whole=fnv(data);payload=fnv(data[16:]) if data[:4]==b'S9M1' else 0
    lines.append(f"/cd/{p.relative_to(CD).as_posix()} {len(data)} {whole:08x} {payload:08x}")
(CD/'labcrc.txt').write_text('\n'.join(lines)+'\n')
print('Prepared hardware checksums for',len(lines),'assets.')
