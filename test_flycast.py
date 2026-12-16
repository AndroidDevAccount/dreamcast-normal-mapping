"""Boot native CDI in an isolated Flycast and read our own ELF's GPU captures.
Captures come from KOS vid_screen_shot_data after actual PVR rendering.
"""
from pathlib import Path
import ctypes,struct,re,json,time,subprocess,argparse,shutil,hashlib
from ctypes import wintypes
from PIL import Image,ImageChops,ImageStat
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--release',action='store_true');p.add_argument('--tour',action='store_true');p.add_argument('--encounter',action='store_true');p.add_argument('--world',action='store_true');p.add_argument('--lab',action='store_true');p.add_argument('--interpreter',action='store_true');p.add_argument('--show',action='store_true');p.add_argument('--timeout',type=int,default=240);p.add_argument('--revision',choices=('r4','r5'),default='r4');p.add_argument('--lava',action='store_true');p.add_argument('--opengl',action='store_true');p.add_argument('--edition',choices=('r5-small-pores','r5-basalt','r5-colored','r5-face','r5-controls'));p.add_argument('--strict',action='store_true',help='Require strict Flycast build with pvr.StrictTAValidation=yes');p.add_argument('--stock',action='store_true',help='Force stock tools/flycast.exe without strict TA validation')
p.add_argument('--controls', type=Path, metavar='CDI', help='Exercise menu and exit controls on the interactive hardware lab disc, using its sibling ELF')
a=p.parse_args()
if a.controls:
    if a.lava or a.edition or a.tour or a.world or a.encounter:
        p.error('--controls takes the interactive CDI directly')
    a.lab = a.release = True
    a.revision = 'r5'
if a.lava:a.lab=True;a.revision='r5'
R=a.revision
STATE=ROOT/(f'lab-{R}-interpreter-state' if a.lab and a.interpreter else f'lab-{R}-test-state' if a.lab else 'test-state');STATE=ROOT/('lava-r5-interpreter-state' if a.interpreter else 'lava-r5-test-state') if a.lava else STATE;STATE=ROOT/(STATE.name+'-opengl') if a.opengl else STATE;STATE.mkdir(exist_ok=True)
if a.edition:
    assert a.lab and R=='r5' and (a.lava or a.release or a.edition=='r5-controls')
    STATE=ROOT/f'{"lava" if a.lava else "lab"}-{a.edition}-{"interpreter" if a.interpreter else "test"}-state';STATE.mkdir(exist_ok=True)
STRICT_EXE=ROOT/'tools/flycast-strict/flycast.exe'
USE_STRICT=(not a.stock) and (a.strict or STRICT_EXE.exists())
if a.strict and not STRICT_EXE.exists():
    p.error(f'Strict Flycast binary not found at {STRICT_EXE}; run build-flycast-strict.ps1 first')
SRC_EXE=STRICT_EXE if USE_STRICT else ROOT/'tools/flycast.exe'
def sync_exe(dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    if not dst.exists() or dst.stat().st_size!=SRC_EXE.stat().st_size or dst.stat().st_mtime<SRC_EXE.stat().st_mtime:
        shutil.copy2(SRC_EXE,dst)
EXE=SRC_EXE;ELF=ROOT/('build/sector9.elf' if a.release else 'build/sector9-test.elf')
if a.tour:ELF=ROOT/'build/sector9-tour.elf'
if a.encounter:ELF=ROOT/'build/sector9-encounter-test.elf'
if a.world:ELF=ROOT/'build/sector9-world-test.elf'
if a.lab:
    EXE=ROOT/f'tools/flycast-{R}{"-interpreter" if a.interpreter else ""}/flycast.exe'
    sync_exe(EXE)
    ELF=ROOT/('build/sector9-hardware-lab.elf' if a.release else 'build/sector9-hardware-lab-test.elf')
if a.lava:ELF=ROOT/'build/sector9-lava-test.elf'
data=ROOT/'tools/data';data.mkdir(exist_ok=True)
for filename in ('dc_nvmem.bin','vmu_save_A2.bin'):
    src=ROOT.parent/'dreamcast/tools/flycast/data'/filename
    if src.exists() and not (data/filename).exists():shutil.copy2(src,data/filename)
image=ROOT/('dist/sector9-salvage.cdi' if a.release else 'build/sector9-test.cdi')
if a.tour:image=ROOT/'build/sector9-tour.cdi'
if a.encounter:image=ROOT/'build/sector9-encounter-test.cdi'
if a.world:image=ROOT/'build/sector9-world-test.cdi'
if a.lab:image=ROOT/(f'dist/hardware-lab-{R}/sector9-hardware-lab-{R}.cdi' if a.release else 'build/sector9-hardware-lab-test.cdi')
if a.lava:image=ROOT/'build/sector9-lava-test.cdi'
if a.edition:
    if a.release:
        image=ROOT/f'dist/hardware-lab-{a.edition}/sector9-hardware-lab-{a.edition}.cdi'
        ELF=ROOT/f'dist/hardware-lab-{a.edition}/sector9-hardware-lab.elf'
    elif a.edition=='r5-controls':
        image=ROOT/'build/sector9-hardware-lab-r5-controls-test.cdi'
    else:
        image=ROOT/f'build/sector9-lava-{a.edition}-test.cdi' if a.edition in ('r5-basalt','r5-colored','r5-face') else ROOT/'build/sector9-lava-small-pores-test.cdi'
if a.controls:
    image = a.controls.resolve(strict=True)
    ELF = image if image.suffix.lower() == '.elf' else image.with_name('sector9-hardware-lab.elf')
    STATE = ROOT/'build/lab-controller-test'
    STATE.mkdir(parents=True, exist_ok=True)
    EXE = STATE/'flycast.exe'
    sync_exe(EXE)
    control_log = STATE/'controller-results.txt'
    control_log.write_text('')
def sym(name):
    e=ELF.read_bytes();off=struct.unpack_from('<I',e,32)[0];stride,count=struct.unpack_from('<HH',e,46)
    sec=[struct.unpack_from('<10I',e,off+i*stride) for i in range(count)]
    for s in sec:
        if s[1]!=2:continue
        st=sec[s[6]];strings=e[st[4]:st[4]+st[5]]
        for o in range(s[4],s[4]+s[5],s[9]):
            n,v=struct.unpack_from('<II',e,o);end=strings.find(b'\0',n)
            if strings[n:end].decode() in (name,'_'+name):return v
    raise ValueError(name)
config='''[config]
UseReios=yes
Debug.SerialConsoleEnabled=no
Debug.GDBEnabled=no
Dreamcast.Region=1
Dreamcast.Language=1
Dynarec.Enabled=yes
FastGDRomLoad=yes
Dreamcast.RamMod32MB=no
rend.EmulateFramebuffer=yes
DiscordPresence=no
[window]
fullscreen=no
width=960
height=720
[log]
LogToFile=yes
LogToConsole=no
Verbosity=3
'''
if a.lab:config=config.replace('FastGDRomLoad=yes','FastGDRomLoad=no').replace('DiscordPresence=no','DiscordPresence=no\nrend.NativeDepthInterpolation=yes\nrend.Resolution=480\nrend.PerPixelLayers=64\npvr.rend=6')
if USE_STRICT:config=config.replace('DiscordPresence=no','DiscordPresence=no\npvr.StrictTAValidation=yes\npvr.StrictTiming=yes')
else:config=config.replace('DiscordPresence=no','DiscordPresence=no\npvr.StrictTAValidation=no\npvr.StrictTiming=no')
if a.opengl:config=config.replace('pvr.rend=6','pvr.rend=3')
if a.interpreter:config=config.replace('Dynarec.Enabled=yes','Dynarec.Enabled=no')
if a.release and not a.lab:config=config.replace('rend.EmulateFramebuffer=yes','rend.EmulateFramebuffer=no')
if a.controls:
    symbols = ('lab_stats', 'lab_buttons', 'lab_checking', 'lab_choice', 'lab_exit_prompt', 'lab_fault', 'lab_menu_alert', 'lab_menu_status')
    addresses = '\n'.join(f'local {name} = 0x{sym(name):08x}' for name in symbols)
    (STATE/'flycast.lua').write_text(addresses + '\n' + (ROOT/'test_lab_controls.lua').read_text())
(EXE.parent/'emu.cfg').write_text(config)
log=STATE/'flycast.log'
if log.exists():log.rename(STATE/('flycast-'+str(time.time_ns())+'.log'))
STARTUPINFO=subprocess.STARTUPINFO();STARTUPINFO.dwFlags|=subprocess.STARTF_USESHOWWINDOW;STARTUPINFO.wShowWindow=4 if a.show else 0
proc=subprocess.Popen([str(EXE),str(image)],cwd=STATE,startupinfo=STARTUPINFO)
(STATE/'process-id.txt').write_text(str(proc.pid))
(STATE/'active-elf.txt').write_text(str(ELF))
k=ctypes.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
k.ReadProcessMemory.argtypes=[wintypes.HANDLE,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
k.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
k.CloseHandle.argtypes=[wintypes.HANDLE]
handle=k.OpenProcess(0x410,False,proc.pid)
if not handle:raise ctypes.WinError(ctypes.get_last_error())
name=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(32768)
assert k.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(size)) and Path(name.value).resolve()==EXE.resolve()
ram=None
def read(address,size):
    assert address&0xff000000==0x8c000000 and size<=640*480*3*4
    buf=ctypes.create_string_buffer(size);got=ctypes.c_size_t()
    if not k.ReadProcessMemory(handle,ram+(address&0xffffff),buf,size,ctypes.byref(got)):raise ctypes.WinError(ctypes.get_last_error())
    assert got.value==size;return buf.raw
fields='magic ready frame stage fps100 source_triangles visible_triangles submitted_triangles texture_bytes mesh_bytes passes bump extra wire lod model models loads captures errors overflow'.split()
try:
    end=time.time()+a.timeout;captured=set();report={};fps=[];tour=[]
    while time.time()<end:
        if proc.poll() is not None:raise RuntimeError('Flycast exited '+str(proc.returncode))
        if ram is None and log.exists():
            found=re.findall(r'RAM\(16 MB\) ([0-9a-fA-F]+)',log.read_text(errors='replace'))
            if found:ram=int(found[-1],16)
        if ram is None:time.sleep(.3);continue
        raw=read(sym('telemetry'),132);vals=struct.unpack('<21I4f8I',raw)
        report=dict(zip(fields,vals[:21]));report.update(zip(['camera_x','camera_z','light_x','light_z','render_us','free_vram','geometry_us','gpu_wait_us','submit_us','ui_us','capture_sequence','system_checks'],vals[21:]))
        if report['magic']!=0x53394443:time.sleep(.3);continue
        if report['errors'] or report['overflow']:
            if a.lab:
                report['native_error']=read(sym('error_text'),128).split(b'\0')[0].decode(errors='replace')
                report['lab_raw']=list(struct.unpack('<33I',read(sym('lab_stats'),132)))
                for field in ('lab_menu_status','lab_menu_detail'):
                    try: report[field]=read(sym(field),96).split(b'\0')[0].decode(errors='replace')
                    except ValueError: pass
            (STATE/'failure.json').write_text(json.dumps(report,indent=2));raise RuntimeError(json.dumps(report))
        if report['fps100']:fps.append(report['fps100']/100)
        if a.controls:
            steps = control_log.read_text().splitlines()
            if steps and steps[-1].startswith('FAIL'):
                detail = {}
                for field in ('lab_menu_status','lab_menu_detail'):
                    try: detail[field]=read(sym(field),96).split(b'\0')[0].decode(errors='replace')
                    except ValueError: pass
                raise RuntimeError(steps[-1] + (' ' + json.dumps(detail) if detail else ''))
            if steps and steps[-1] == 'PASS':
                report['controller_steps'] = steps[:-1]
                break
            time.sleep(.1)
            continue
        if a.release and report['frame']>24:break
        if a.tour or a.world or a.lab:
            seq=report['capture_sequence']
            if seq and seq not in captured:
                pixels=read(sym('dc_captures'),640*480*3)
                # Save only stable reads: the next phase may replace this capture buffer.
                seq2=struct.unpack('<I',read(sym('telemetry')+124,4))[0]
                if seq==seq2:
                    filename=f'model-{(seq-1)//3}-lod-{(seq-1)%3}.png' if seq<=report['models']*3 else f'system-{seq-1-report["models"]*3}.png'
                    if a.world:filename=f'world-{seq:02d}.png'
                    if a.lab:filename=f'lab-{seq:02d}.png'
                    Image.frombytes('RGB',(640,480),pixels).save(STATE/filename);captured.add(seq)
                    snapshot=struct.unpack('<21I4f8I',read(sym('capture_telemetry'),132))
                    sample=dict(zip(list(report)[:33],snapshot))
                    tour.append(dict(sample,capture=filename));(STATE/'tour-progress.json').write_text(json.dumps(tour,indent=2))
                    if a.lava and seq in (3,7,8):
                        ptr=struct.unpack('<I',read(sym('draws'),4))[0];count=struct.unpack('<I',read(sym('ndraw'),4))[0];(STATE/f'draws-{seq}.bin').write_bytes(read(ptr,count*160))
                        tx=read(sym('tex')+192,168);normal_ptr=struct.unpack_from('<I',tx,4)[0];side=struct.unpack_from('<I',tx,164)[0];vbase=int(re.findall(r'VRAM64\(8 MB\) ([0-9a-fA-F]+)',log.read_text(errors='replace'))[-1],16);size=side*side*2
                        assert normal_ptr&0xff000000==0xa4000000 and side in (512,1024)
                        normal_data=ctypes.create_string_buffer(size);got=ctypes.c_size_t();assert k.ReadProcessMemory(handle,vbase+(normal_ptr&0x7fffff),normal_data,size,ctypes.byref(got))
                        (STATE/f'gpu-normal-{seq}.bin').write_bytes(normal_data.raw)
                        expected=(ROOT/'build/cdroot/m4/h0.sr').read_bytes() if seq==3 else b'\x00\xff'*(side*side)
                        assert normal_data.raw==expected,('GPU texture upload mismatch',seq)
                        (STATE/f'gpu-texture-{seq}.json').write_text(json.dumps({'pointer':hex(normal_ptr),'size':side,'bytes':size}))
                    print('Tested '+filename,flush=True)
            if len(captured)==((9 if a.lava else 44 if R=='r5' else 39) if a.lab else 11 if a.world else report['models']*3+2) and (not a.world or report['frame']>=275):break
        elif not a.release:
            sizes=struct.unpack('<4I',read(sym('dc_capture_sizes'),16))
            for i,s in enumerate(sizes):
                if s and i not in captured:
                    pixels=read(sym('dc_captures')+i*640*480*3,s)
                    im=Image.frombytes('RGB',(640,480),pixels);assert len(im.getcolors(640*480) or [])>100
                    names=['encounter-01-patrol.png','encounter-02-walking.png','encounter-03-lights-out.png','encounter-04-flashlight.png'] if a.encounter else ['01-bump.png','02-gouraud.png','03-moving-light.png','04-wireframe.png']
                    im.save(STATE/names[i]);captured.add(i)
                    print('GPU capture '+str(i+1)+' frame '+str(report['frame']),flush=True)
            if len(captured)==4 and report['frame']>=(270 if a.encounter else 64):break
        time.sleep(.01 if a.lab else .04)
    else:raise TimeoutError('Native application did not finish test: '+json.dumps(report))
    assert report.get('ready'),report
    if not a.lab:assert report['source_triangles']>(2000 if (a.encounter or a.world or a.release) else 6000) and report['visible_triangles']>100,report
    if a.lab:
        names='magic frame in_menu test model lod passes submission reader projection opb_errors isp_errors ta_errors strip_errors file_checks file_failures ram_errors budget_refusals gpu_bytes gpu_max_bytes gpu_limit opb_reserve triangles rendered_frames captures model_payload_crc expected_crc vram_free load_count tests_completed completed_mask fatal_error fps100'.split()
        report['hardware_lab']=dict(zip(names,struct.unpack('<33I',read(sym('lab_stats'),132))))
        lab=report['hardware_lab'];assert lab['magic']==0x53394c42 and lab['opb_reserve']==3,lab
        assert not any(lab[n] for n in ['opb_errors','isp_errors','ta_errors','strip_errors','file_failures','ram_errors','fatal_error']),lab
        if a.release:assert lab['in_menu']==1,lab
        elif not a.lava:
            assert lab['captures']==(44 if R=='r5' else 39) and lab['completed_mask']==262143 and lab['load_count']>=19 and lab['file_checks']>250,lab
            pairs=[(27,28,'bump_scalar_vs_ftrv'),(7,8,'scalar_vs_ftrv'),(11,12,'reader_malloc_vs_aligned'),(11,13,'reader_malloc_vs_chunked'),(14,15,'submit_packets_vs_batch'),(14,16,'submit_packets_vs_direct_storequeue')]
            comparisons={}
            for x,y,label in pairs:
                im1=Image.open(STATE/f'lab-{x:02d}.png').crop((60,110,580,365));im2=Image.open(STATE/f'lab-{y:02d}.png').crop((60,110,580,365))
                difference=sum(ImageStat.Stat(ImageChops.difference(im1,im2)).mean)/3
                bad_fraction=sum(max(px)>10 for px in ImageChops.difference(im1,im2).getdata())/(520*255)
                comparisons[label]=difference
                if 'ftrv' in label:assert difference<.5 and bad_fraction<.01,(label,difference,bad_fraction)
                else:assert difference==0,(label,difference)
            report['hardware_path_pixel_differences']=comparisons
            rotation={}
            for x,y in [(2,34),(3,35),(4,36),(5,37),(17,38)]:
                roi=(240,180,400,330) if x==17 else (180,110,460,365)
                diff=ImageChops.difference(Image.open(STATE/f'lab-{x:02d}.png').crop(roi),Image.open(STATE/f'lab-{y:02d}.png').crop(roi))
                value=sum(ImageStat.Stat(diff).mean)/3;assert value>1,(x,y,value);rotation[str(x)]=value
            report['rotation_pixel_differences']=rotation
            face_counts={}
            for number in (7,27,28):
                face=Image.open(STATE/f'lab-{number:02d}.png').crop((290,125,352,190))
                count=sum(r>60 and r>b*1.2 and g>r*.55 and g<r*1.1 for r,g,b in face.getdata());assert count>500,(number,count);face_counts[str(number)]=count
            report['emily_visible_skin_pixels']=face_counts
            if R=='r5':
                lava={}
                for x,y in [(39,40),(40,41)]:
                    roi=(150,120,490,360);delta=ImageChops.difference(Image.open(STATE/f'lab-{x:02d}.png').crop(roi),Image.open(STATE/f'lab-{y:02d}.png').crop(roi));value=sum(ImageStat.Stat(delta).mean)/3;assert value>2,(x,y,value);lava[f'{x}_vs_{y}']=value
                report['lava_gargoyle_native_changes']=lava
            walk=struct.unpack('<f',read(sym('museum_walk_distance'),4))[0];visits=struct.unpack('<I',read(sym('museum_visits'),4))[0]
            knights=struct.unpack('<I',read(sym('knight_draws'),4))[0];deformation=struct.unpack('<f',read(sym('procedural_motion_max'),4))[0]
            assert walk>.2 and visits&0x8101==0x8101,(walk,visits)
            assert knights>0 and deformation>.01,(knights,deformation)
            report['museum_and_knights']={'walk_distance':walk,'visited_exhibits_mask':visits,'knight_draws':knights,'max_procedural_displacement':deformation}
            by_name={x['capture']:x for x in tour};clipped,reference=by_name['lab-26.png'],by_name['lab-30.png']
            assert clipped['visible_triangles']==reference['visible_triangles'] and clipped['system_checks']<reference['system_checks'],(clipped,reference)
            roi=(60,140,580,300);cull_diff=ImageChops.difference(Image.open(STATE/'lab-26.png').crop(roi),Image.open(STATE/'lab-30.png').crop(roi));error=sum(ImageStat.Stat(cull_diff).mean)/3
            assert error<.5,error
            report['castle_culling']={'visible_triangles':clipped['visible_triangles'],'projected_vertices_with_culling':clipped['system_checks'],'projected_vertices_without_culling':reference['system_checks'],'geometry_us_with_culling':clipped['geometry_us'],'geometry_us_without_culling':reference['geometry_us'],'pixel_difference':error}
            baselines=[x for x in tour if int(x['capture'][4:6]) in range(22,27)]
            assert len(baselines)==5 and all(x['source_triangles']>1000 and x['visible_triangles']>200 for x in baselines),baselines
            report['full_scene_baselines']=[{'capture':x['capture'],'source_triangles':x['source_triangles'],'visible_triangles':x['visible_triangles'],'texture_bytes':x['texture_bytes']} for x in baselines]
    if a.lava:
        assert len(captured)==9 and report['hardware_lab']['file_checks']>=289
        values={}
        for x,y in [(2,3),(3,4)]:
            roi=(150,120,490,360);delta=ImageChops.difference(Image.open(STATE/f'lab-{x:02d}.png').crop(roi),Image.open(STATE/f'lab-{y:02d}.png').crop(roi));value=sum(ImageStat.Stat(delta).mean)/3;assert value>2,(x,y,value);values[f'{x}_vs_{y}']=value
        report['lava_gargoyle_native_changes']=values
        checks=struct.unpack('<I',read(sym('texture_upload_checks'),4))[0];failures=struct.unpack('<I',read(sym('texture_upload_failures'),4))[0];assert checks>=7 and failures==0;report['native_texture_upload']={'checked_transfers':checks,'failures':failures}
        colour=Image.open(STATE/'lab-02.png').crop((150,120,490,360));mask=Image.open(STATE/'lab-08.png').crop((150,120,490,360));covered=[(c,m) for c,m in zip(colour.getdata(),mask.getdata()) if max(c)>24];bad=sum(max(m)<35 for c,m in covered);assert bad<8,(bad,len(covered));report['flat_normal_control']={'covered_pixels':len(covered),'unexpected_dark_pixels':bad,'gpu_texture_bytes_exact':True}
    if a.tour:assert report['system_checks']==31,report
    if a.world:
        names='magic room loads transitions npc_draws talks weapon_switches ready music_fills music_errors music_playing gallery_entries source_props source_room source_npcs checks length height camera_x camera_z'.split()
        report['world']=dict(zip(names,struct.unpack('<16I4f',read(sym('world_stats'),80))))
        w=report['world'];assert w['room']==0 and w['checks']==31 and w['loads']>=4 and w['npc_draws']>0,w
        assert w['talks']>=1 and w['weapon_switches']>=2 and w['music_playing'] and w['music_fills']>2 and w['music_errors']==0,w
    if a.encounter:
        ef='magic frame mode actors alive shots hits kills broken_lights light_mask ammo reloads player_hp flashlight attack_events animation_frames animation_changed test_flags'.split()
        ev=struct.unpack('<18I8fI',read(sym('encounter_stats'),108));game=dict(zip(ef,ev[:18]));game.update(zip('enemy0_x enemy0_z enemy1_x enemy1_z pose_probe walk_distance player_x player_z captures'.split(),ev[18:]));report['encounter']=game
        assert game['actors']==2 and game['walk_distance']>.2 and game['animation_changed'].bit_count()>2,game
        assert game['broken_lights']==4 and game['kills']>=1 and game['hits']>=3 and game['reloads']>=1 and game['attack_events']>=1,game
        dark=Image.open(STATE/'encounter-03-lights-out.png').crop((100,100,540,390));lit=Image.open(STATE/'encounter-04-flashlight.png').crop((100,100,540,390))
        brightness=[sum(ImageStat.Stat(im).mean)/3 for im in (dark,lit)]
        assert brightness[1]>brightness[0]+1,brightness
        report['lights_out_vs_flashlight_brightness']=brightness
    if not a.release and not a.tour and not a.encounter and not a.world and not a.lab:
        ims=[Image.open(STATE/f) for f in ['01-bump.png','02-gouraud.png','03-moving-light.png','04-wireframe.png']]
        differences=[sum(ImageStat.Stat(ImageChops.difference(ims[0].crop((120,100,520,380)),im.crop((120,100,520,380)))).mean)/3 for im in ims[1:]]
        assert all(d>1.0 for d in differences),differences
        report['pixel_difference_bump_vs_gouraud_light_wire']=differences
    if USE_STRICT and log.exists():
        log_text = log.read_text(errors='replace')
        bump_ovf = re.findall(r'StrictTA: BUMP_OVERFLOW.*', log_text)
        report['strict_bump_overflow_warnings'] = len(bump_ovf)
        if bump_ovf:
            report['strict_bump_overflow_sample'] = bump_ovf[0]
    report.update(emulator='Flycast (strict TA+Timing)' if USE_STRICT else 'Flycast 2.7',strict_ta_validation=USE_STRICT,strict_timing=USE_STRICT,real_pvr_framebuffer_captures=len(captured),observed_emulated_fps_min=min(fps) if fps else None,observed_emulated_fps_max=max(fps) if fps else None,physical_hardware_tested=False)
    report['elf_sha256']=hashlib.sha256(ELF.read_bytes()).hexdigest()
    with image.open('rb') as disc:report['disc_sha256']=hashlib.file_digest(disc,'sha256').hexdigest()
    if a.tour or a.world or a.lab:report['model_lod_results']=tour
    report['cpu_interpreter']=a.interpreter
    (STATE/('controller-verification.json' if a.controls else 'release-boot.json' if a.release else 'hardware-lab-verification.json' if a.lab else 'world-verification.json' if a.world else 'encounter-verification.json' if a.encounter else 'model-tour.json' if a.tour else 'verification.json')).write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='model_lod_results'},indent=2))
finally:
    k.CloseHandle(handle)
    # Only the child emulator whose path and PID we checked above.
    proc.terminate();proc.wait(timeout=15)
