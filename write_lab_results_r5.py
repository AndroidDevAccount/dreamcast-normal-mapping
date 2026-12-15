"""Archive R5 with separately identified full-scene and focused native tests."""
from pathlib import Path
import json,hashlib,zipfile,shutil
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'dist/hardware-lab-r5'
reports={name:json.loads((ROOT/state/'hardware-lab-verification.json').read_text()) for name,state in [('full_dynarec','lab-r5-test-state'),('gargoyle_interpreter','lava-r5-interpreter-state')]}
assert reports['full_dynarec']['real_pvr_framebuffer_captures']==44
assert reports['full_dynarec']['hardware_lab']['completed_mask']==262143
assert reports['gargoyle_interpreter']['real_pvr_framebuffer_captures']==9
for report in reports.values():
    lab=report['hardware_lab']
    assert lab['file_checks']>=289
    assert not any(lab[key] for key in ['opb_errors','isp_errors','ta_errors','strip_errors','file_failures','ram_errors','fatal_error','budget_refusals'])
disc=json.loads((OUT/'disc-verification.json').read_text());boot=json.loads((ROOT/'lab-r5-test-state/release-boot.json').read_text())
assert boot['disc_sha256']==disc['sha256']
summary={'build':'Sector 9 Hardware Lab R5 / V0.500','physical_console_tested':False,'disc':disc,'release_boot':boot,'emulator_tests':reports}
(OUT/'test-results.json').write_text(json.dumps(summary,indent=2))
lines=['SECTOR 9 HARDWARE LAB R5 - VERIFIED RESULTS','',
'Native SH-4 code and PowerVR polygons, stock 16 MB RAM / 8 MB VRAM.',
'44 full-lab native framebuffer checks with Flycast 2.7 dynarec.',
'9 focused volcanic-gargoyle framebuffer checks with the SH-4 interpreter.',
'Both use DirectX 11 per-pixel sorting, native depth and GPU readback.',
'All 289 packaged asset payloads checked; zero file, RAM, GPU or budget errors.',
'Release CDI boots into the independent CPU menu; ImgBurn CDI reader accepts it.',
'', 'VOLCANIC GARGOYLE',
'Original porous basalt material based on user lava-rock visual references.',
'New nonoverlapping UV layouts and high-to-low normals from the 152,240-triangle source.',
'Close-up normal map: 1024x1024 S/R. Museum normal map: 512x512 S/R.',
'512x512 RGB565 colour, low gloss, irregular cavities, mineral rims and fine grain.',
'Close-up tests reserve 1.5 MB parameter buffers to fit the larger texture.',
'6K and 12K mesh, bump off/on, moving light and museum material checks included.',
'24K geometry remains experimental and may require fewer rendering passes.',
'', 'LIMITS',
'Physical Dreamcast verification of R5 is still pending.',
'Emulator GPU usage counters cannot prove the hardware parameter-buffer limit.',
'The 1K normal version is restricted to the isolated model tests, not the full museum.',
'Bump mapping changes shading; it does not cut new silhouette holes into the mesh.',
'', 'REPRODUCE',
'powershell -File build-hardware-lab-r5.ps1 -ConvertGargoyle -Test',
'python test_flycast.py --lava --interpreter --timeout 240',
'Uses the existing SDK Docker image and Blender installation.',
'Disc SHA256: '+disc['sha256']]
for name,report in reports.items():
    lines.append(name+': '+str(report.get('lava_gargoyle_native_changes',{})))
(OUT/'TEST-RESULTS.txt').write_text('\n'.join(lines)+'\n')
shutil.copy2(ROOT/'HARDWARE-TESTS-R5.txt',OUT/'HARDWARE-TESTS.txt')
shots=OUT/'screenshots';shots.mkdir(exist_ok=True)
for number in [7,24,29,31,32,39,40,41,42,43,44]:shutil.copy2(ROOT/'lab-r5-test-state'/f'lab-{number:02}.png',shots/f'lab-{number:02}.png')
inputs=[]
for pattern in ('*.c','*.h','*.py','*.ps1','*.sh','*.cmd','*.md','*.txt'):inputs.extend(ROOT.glob(pattern))
inputs.append(ROOT/'Makefile');inputs.extend(p for p in (ROOT/'build/cdroot').rglob('*') if p.is_file())
with zipfile.ZipFile(OUT/'source-and-converted-assets.zip','w',zipfile.ZIP_DEFLATED,compresslevel=3) as archive:
    archive.writestr('SOURCE-README.txt','See HARDWARE-TESTS-R5.txt. Native source, conversion scripts and preconverted assets included. Original downloaded high-poly models remain untouched and are not redistributed in this archive.\n')
    for path in sorted(set(inputs)):archive.write(path,path.relative_to(ROOT).as_posix())
print(json.dumps({'captures':{name:report['real_pvr_framebuffer_captures'] for name,report in reports.items()},'disc':disc['disc'],'physical_console_tested':False},indent=2))
