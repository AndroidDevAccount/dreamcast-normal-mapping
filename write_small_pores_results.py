"""Archive the material-only refinement without replacing the previous R5 build."""
from pathlib import Path
import json,shutil,zipfile,hashlib
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'dist/hardware-lab-r5-small-pores'
report=json.loads((ROOT/'lava-r5-small-pores-test-state/hardware-lab-verification.json').read_text())
boot=json.loads((ROOT/'lab-r5-small-pores-test-state/release-boot.json').read_text())
disc=json.loads((OUT/'disc-verification.json').read_text())
assert report['real_pvr_framebuffer_captures']==9
assert report['native_texture_upload']['failures']==0
assert report['flat_normal_control']['unexpected_dark_pixels']==0
assert boot['disc_sha256']==disc['sha256']
assert (OUT/'sector9-hardware-lab.elf').read_bytes()==(ROOT/'dist/hardware-lab-r5/sector9-hardware-lab.elf').read_bytes()
summary={'material_revision':'0.501 / smaller varied volcanic pores','physical_console_tested':False,'native_engine_unchanged':True,'disc':disc,'release_boot':boot,'focused_emulator_checks':report,'material_settings':json.loads((ROOT/'build/r5-small-pores/gargoyle-source.material.json').read_text()),'geometry_comparison':json.loads((ROOT/'build/r5-small-pores/unchanged-geometry.json').read_text())}
(OUT/'test-results.json').write_text(json.dumps(summary,indent=2))
shots=OUT/'screenshots';shots.mkdir(exist_ok=True)
shutil.copy2(ROOT/'dist/hardware-lab-r5/screenshots/lab-42.png',shots/'before-r5.png')
for num,name in [(2,'gouraud'),(3,'bump'),(4,'moving-light'),(5,'smaller-pores-lod2'),(6,'museum'),(8,'flat-normal-control')]:
    shutil.copy2(ROOT/f'lava-r5-small-pores-test-state/lab-{num:02}.png',shots/(name+'.png'))
shutil.copy2(ROOT/'build/r5-small-pores/gargoyle/assessment.json',OUT/'gargoyle-assessment.json')
files=[]
for pattern in ('*.c','*.h','*.py','*.ps1','*.sh','*.cmd','*.md','*.txt'):files.extend(ROOT.glob(pattern))
files.append(ROOT/'Makefile');files.extend(p for p in (ROOT/'build/cdroot').rglob('*') if p.is_file())
with zipfile.ZipFile(OUT/'source-and-converted-assets.zip','w',zipfile.ZIP_DEFLATED,compresslevel=3) as archive:
    archive.writestr('SOURCE-README.txt','Material revision 0.501. Rebuild with build-gargoyle-small-pores.ps1 -Convert -Test, using the existing R5 native executable, SDK and original downloaded sculpt. No native engine change. Original model downloads are untouched and not included.\n')
    for file in sorted(set(files)):archive.write(file,file.relative_to(ROOT).as_posix())
print(json.dumps({'captures':report['real_pvr_framebuffer_captures'],'native_engine_unchanged':True,'disc':disc['disc'],'physical_console_tested':False},indent=2))
