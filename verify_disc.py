"""Validate native SH-4 ELF, two-session CDI and every packaged asset byte."""
from pathlib import Path
import struct,mmap,hashlib,json,argparse
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--disc',type=Path,default=ROOT/'dist/sector9-salvage.cdi');p.add_argument('--elf',type=Path,default=ROOT/'dist/sector9.elf');p.add_argument('--assets',type=Path,default=ROOT/'build/cdroot');a=p.parse_args()
elf=a.elf.read_bytes()
assert elf[:5]==b'\x7fELF\x01' and struct.unpack_from('<H',elf,18)[0]==42
entry=struct.unpack_from('<I',elf,24)[0];assert entry==0x8c010000
assert b'_dc_captures\0' not in elf # Test-only screenshot RAM must not be shipped.
path=a.disc
with path.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
    ip=data.find(b'SEGA SEGAKATANA');pvd=data.find(b'\x01CD001\x01')
    stride=(pvd-ip)//16;assert stride==2336 and pvd-ip==stride*16
    assert data[ip+0x60:ip+0x70].rstrip(b' \0')==b'1ST_READ.BIN'
    version,header_size=struct.unpack_from('<II',data,len(data)-8);assert version==0x80000006
    sessions=struct.unpack_from('<H',data,len(data)-header_size)[0];assert sessions==2
    root_lba=struct.unpack_from('<I',data,pvd+158)[0];root_size=struct.unpack_from('<I',data,pvd+166)[0]
    first=data.find(b'1ST_READ.BIN;1',pvd,pvd+stride*64);assert first>=0
    session=root_lba-(first-ip)//stride;assert session==11702
    def read(lba,size):
        start=lba-session
        return b''.join(data[ip+(start+i)*stride:ip+(start+i)*stride+2048] for i in range((size+2047)//2048))[:size]
    files={}
    def walk(lba,size,prefix=''):
        buf=read(lba,size);pos=0
        while pos<len(buf):
            length=buf[pos]
            if not length:pos=(pos//2048+1)*2048;continue
            rec=buf[pos:pos+length];pos+=length;name=rec[33:33+rec[32]]
            if name in (b'\0',b'\1'):continue
            name=name.decode('ascii').split(';')[0].lower();extent,nbytes=struct.unpack_from('<I',rec,2)[0],struct.unpack_from('<I',rec,10)[0]
            if rec[25]&2:walk(extent,nbytes,prefix+name+'/')
            else:files[prefix+name]={'bytes':nbytes,'sha256':hashlib.sha256(read(extent,nbytes)).hexdigest()}
    walk(root_lba,root_size)
    for src in a.assets.rglob('*'):
        if src.is_file():
            name=src.relative_to(a.assets).as_posix().lower()
            assert name in files,name
            assert files[name]['sha256']==hashlib.sha256(src.read_bytes()).hexdigest(),name
    report={'native_machine':'SH-4','entry':hex(entry),'disc':path.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'sessions':sessions,'sector_bytes':stride,'data_lba':session,'asset_files_verified':len(files)-1,'test_capture_buffers_absent':True,'files':files,'physical_console_tested':False}
(path.parent/'disc-verification.json').write_text(json.dumps(report,indent=2))
(path.parent/'SHA256SUMS.txt').write_text(report['sha256']+'  '+path.name+'\n'+hashlib.sha256(elf).hexdigest()+'  '+a.elf.name+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))
