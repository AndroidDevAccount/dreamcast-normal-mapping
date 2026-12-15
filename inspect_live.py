"""Read only Sector 9 telemetry from the child emulator PID saved by our tester."""
from pathlib import Path
import ctypes,struct,json,re,sys
from ctypes import wintypes
ROOT=Path(__file__).resolve().parent
lab=any(x in sys.argv for x in ('--lab','--lab-interpreter','--lab-play'))
STATE=ROOT/('lab-play-state' if '--lab-play' in sys.argv else 'lab-interpreter-state' if '--lab-interpreter' in sys.argv else 'lab-test-state' if lab else 'play-state' if '--play' in sys.argv else 'test-state')
if lab and '--r4' in sys.argv:STATE=ROOT/STATE.name.replace('lab-','lab-r4-',1)
if lab and '--r5' in sys.argv:STATE=ROOT/STATE.name.replace('lab-','lab-r5-',1)
if '--edition' in sys.argv:
    edition=sys.argv[sys.argv.index('--edition')+1];assert edition in ('r5-small-pores','r5-basalt','r5-colored','r5-face');STATE=ROOT/f'lab-{edition}-play-state'
active=STATE/'active-elf.txt';elf=Path(active.read_text().strip()) if active.exists() else ROOT/'build/sector9-test.elf'
assert elf.resolve().is_relative_to((ROOT/'build').resolve()) or elf.resolve().is_relative_to((ROOT/'dist').resolve())
e=elf.read_bytes();off=struct.unpack_from('<I',e,32)[0];st,n=struct.unpack_from('<HH',e,46)
sections=[struct.unpack_from('<10I',e,off+i*st) for i in range(n)]
address=None;lab_address=None;symbols={}
for s in sections:
    if s[1]!=2:continue
    ss=sections[s[6]];strings=e[ss[4]:ss[4]+ss[5]]
    for x in range(s[4],s[4]+s[5],s[9]):
        nam,val=struct.unpack_from('<II',e,x)
        symbols[strings[nam:strings.find(b'\0',nam)].decode(errors='replace')]=val
        if strings[nam:strings.find(b'\0',nam)]==b'_telemetry':address=val
        if strings[nam:strings.find(b'\0',nam)]==b'_lab_stats':lab_address=val
k=ctypes.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
k.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
k.ReadProcessMemory.argtypes=[wintypes.HANDLE,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
k.CloseHandle.argtypes=[wintypes.HANDLE]
pid=int((STATE/'process-id.txt').read_text());h=k.OpenProcess(0x410,False,pid)
if not h:raise ctypes.WinError(ctypes.get_last_error())
try:
    name=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(32768)
    expected=ROOT/('tools/flycast-lab/flycast.exe' if lab else 'tools/flycast.exe')
    if lab and '--r4' in sys.argv:expected=ROOT/'tools/flycast-r4/flycast.exe'
    if lab and '--r5' in sys.argv:expected=ROOT/'tools/flycast-r5/flycast.exe'
    assert k.QueryFullProcessImageNameW(h,0,name,ctypes.byref(size)) and Path(name.value).resolve()==expected.resolve()
    log=(STATE/'flycast.log').read_text(errors='replace');ram=int(re.findall(r'RAM\(16 MB\) ([0-9a-fA-F]+)',log)[-1],16)
    data=ctypes.create_string_buffer(132);got=ctypes.c_size_t()
    assert k.ReadProcessMemory(h,ram+(address&0xffffff),data,132,ctypes.byref(got))
    fields='magic ready frame stage fps100 source_triangles visible_triangles submitted_triangles texture_bytes mesh_bytes passes bump extra wire lod model models loads captures errors overflow camera_x camera_z light_x light_z render_us free_vram geometry_us gpu_wait_us submit_us ui_us capture_sequence system_checks'.split()
    print(json.dumps(dict(zip(fields,struct.unpack('<21I4f8I',data.raw))),indent=2))
    if lab:
        assert lab_address and k.ReadProcessMemory(h,ram+(lab_address&0xffffff),data,132,ctypes.byref(got))
        fields='magic frame in_menu test model lod passes submission reader projection opb_errors isp_errors ta_errors strip_errors file_checks file_failures ram_errors budget_refusals gpu_bytes gpu_max_bytes gpu_limit opb_reserve triangles rendered_frames captures model_payload_crc expected_crc vram_free load_count tests_completed completed_mask fatal_error fps100'.split()
        print(json.dumps(dict(zip(fields,struct.unpack('<33I',data.raw))),indent=2))
        ui={}
        for key in ('lab_choice','lab_menu','menu_dirty','lab_buttons','lab_checking','lab_check_index'):
            if '_'+key in symbols:
                value=ctypes.create_string_buffer(4)
                assert k.ReadProcessMemory(h,ram+(symbols['_'+key]&0xffffff),value,4,ctypes.byref(got))
                ui[key]=struct.unpack('<I',value.raw)[0]
        print(json.dumps(ui,indent=2))
finally:k.CloseHandle(h)
