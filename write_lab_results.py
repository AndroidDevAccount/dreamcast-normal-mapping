"""Collect verified lab results and archive the native source plus converted assets."""
from pathlib import Path
import json,zipfile,hashlib
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'dist/hardware-lab-r4'
reports={name:json.loads((ROOT/f'{state}/hardware-lab-verification.json').read_text()) for name,state in [('dynarec','lab-r4-test-state'),('interpreter','lab-r4-interpreter-state')]}
for r in reports.values():
    assert r['real_pvr_framebuffer_captures']==39
    assert r['hardware_lab']['completed_mask']==262143
    assert r['hardware_lab']['file_checks']>=286
assert reports['dynarec']['elf_sha256']==reports['interpreter']['elf_sha256']
disc=json.loads((OUT/'disc-verification.json').read_text())
boot=json.loads((ROOT/'lab-r4-test-state/release-boot.json').read_text())
assert boot['disc_sha256']==disc['sha256']
summary={'build':'Sector 9 Hardware Lab R4 / V0.400','physical_console_tested':False,'disc':disc,'release_boot':boot,'emulator_tests':reports}
(OUT/'test-results.json').write_text(json.dumps(summary,indent=2))
lines=['SECTOR 9 HARDWARE LAB R4 - VERIFIED RESULTS','',
    'Native SH-4 application; 640x480 and standard 16 MB Dreamcast RAM.',
    'Interactive disc boots into the independent CPU-drawn test menu.',
    '18 selectable tests; Start returns from a 3D test to the plain menu.',
    'Two automated runs: Flycast 2.7 dynarec and SH-4 interpreter.',
    'DirectX 11 per-pixel sorting, native depth interpolation and framebuffer emulation.',
    'Each run captured 39 native framebuffers and checked all 286 disc assets.',
    'Scalar/FTRV, allocation/alignment/chunking, and three store-queue drawing paths compared.',
    'No reported file checksum, mesh RAM, OPB, ISP, TA or strip errors.',
    'The image passed SH-4 boot-header, two-session CDI and packaged-asset byte verification.',
    'The Padus CDI reader used by ImgBurn accepted both sessions.',
    '', 'LIKELY CAUSE / PHYSICAL TEST STILL NEEDED',
    'The previous custom PVR initializer reserved zero additional OPB overflow blocks.',
    'The SDK documents tile-boundary geometry flickering when this space is insufficient.',
    'The lab reserves three blocks, bounds geometry submission and records native errors.',
    'The full castle check also caught an opaque sage material routed into the',
    'cutout list. Its material classification is corrected in the shared renderer.',
    'The CPU menu now draws into a back buffer and presents the completed page.',
    'This is a strong match to the console photos, not a confirmed console fix.',
    'Flycast reports zero hardware parameter-buffer usage here; emulator success cannot',
    'validate the real GPU buffer limit. Hardware photos and counters are the next evidence.',
    '', 'LIMITS',
    'These short diagnostic checks do not replace console performance measurements.',
    'Reference scalar rendering deliberately repeats work to avoid the optimized path.',
    'The knight walk rig is a simple procedural adaptation, not a supplied animation clip.',
    'Castle test 11 is a small preview. Full scene tests are 13-17: robot face,',
    'original robot corridor, walkable sixteen-exhibit museum, zombie corridor, and castle/green keeper.',
    'Full-scene tests start with one colour pass; the robot face starts with bump mapping.',
    'The zombie and castle baselines include live combat, weapons and flashlight.',
    'Full scenes reserve 1.5 MB per parameter buffer, leaving more VRAM for materials.',
    'Emily skin is protected per surface; the gargoyle has an original rocky material.',
    'Visible room clusters preserve every original room face and closest-model detail.',
    'Interactive play disables GPU readback; automated tests keep it for captures.',
    'Music and further advanced shadow work remain on hold.',
    'An experimental cache-direct API produced blank Flycast frames and was replaced',
    'with the documented store-queue direct-rendering API; the final paths are compared.',
    '', 'Primary reference: https://kos-docs.dreamcast.wiki/structpvr__init__params__t.html',
    'Flycast renderer enum: https://github.com/flyinghead/flycast/blob/v2.7/core/types.h',
    '', 'Rebuild: powershell -File build-hardware-lab.ps1 -Test -Interpreter',
    'Uses the existing local SDK Docker image and converted build/cdroot inputs.',
    'CDI SHA256: '+disc['sha256']]
for name,r in reports.items():
    lines.extend(['',name.upper()+' PIXEL COMPARISONS (mean absolute RGB difference):'])
    lines.extend(f'  {key}: {value:.6f}' for key,value in r['hardware_path_pixel_differences'].items())
    c=r['castle_culling'];saving=100*(1-c['geometry_us_with_culling']/c['geometry_us_without_culling'])
    lines.extend([f"  Castle: {c['visible_triangles']} visible triangles in both paths; pixel difference {c['pixel_difference']:.6f}.",f"  Geometry time: {c['geometry_us_without_culling']/1000:.2f} ms -> {c['geometry_us_with_culling']/1000:.2f} ms ({saving:.1f}% lower).",f"  Museum walk distance / visited mask: {r['museum_and_knights']['walk_distance']:.2f} / {r['museum_and_knights']['visited_exhibits_mask']:04x}.",f"  Procedural knight displacement probe: {r['museum_and_knights']['max_procedural_displacement']:.3f}."])
(OUT/'TEST-RESULTS.txt').write_text('\n'.join(lines)+'\n')
inputs=[]
for pattern in ('*.c','*.h','*.py','*.ps1','*.sh','*.cmd','*.md','*.txt'):
    inputs.extend(ROOT.glob(pattern))
inputs.append(ROOT/'Makefile')
inputs.extend(p for p in (ROOT/'build/cdroot').rglob('*') if p.is_file())
with zipfile.ZipFile(OUT/'source-and-converted-assets.zip','w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
    z.writestr('SOURCE-README.txt','Start with HARDWARE-TESTS.txt. This archive includes the native diagnostic app, shared renderer source, conversion scripts and already-converted assets. Run build-hardware-lab.ps1 -Test -Interpreter with the existing tlh-dreamcast-sdk:local image. The normal game revision is unfinished; hardware_lab.c is the diagnostic entry point. Original downloaded high-poly assets are not modified or included.\n')
    for p in sorted(set(inputs)):z.write(p,p.relative_to(ROOT).as_posix())
    for p in (OUT/'TEST-RESULTS.txt',OUT/'test-results.json'):z.write(p,'verification/'+p.name)
print(json.dumps({'source_archive':str(OUT/'source-and-converted-assets.zip'),'files':len(set(inputs)),'physical_console_tested':False},indent=2))
