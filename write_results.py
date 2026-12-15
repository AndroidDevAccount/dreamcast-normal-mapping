"""Bind native test evidence to the final executable, disc and preserved assets."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parent
def load(file):return json.loads((ROOT/file).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
compare=load('test-state/verification.json');tour=load('test-state/model-tour.json');game=load('test-state/encounter-verification.json');world=load('test-state/world-verification.json');boot=load('test-state/release-boot.json');disc=load('dist/disc-verification.json');burn=load('dist/burner-compatibility.json');catalog=load('build/catalog.json')
for report,filename in [(compare,'sector9-test.elf'),(tour,'sector9-tour.elf'),(game,'sector9-encounter-test.elf'),(world,'sector9-world-test.elf'),(boot,'sector9.elf')]:
    assert report['errors']==report['overflow']==0
    assert report['elf_sha256']==sha(ROOT/'build'/filename),filename
assert boot['disc_sha256']==disc['sha256'] and boot['elf_sha256']==sha(ROOT/'dist/sector9.elf')
assert tour['system_checks']==31 and len(tour['model_lod_results'])==len(catalog)*3+2
assert world['world']['checks']==31 and world['world']['music_errors']==0 and world['real_pvr_framebuffer_captures']==11
assert game['encounter']['broken_lights']==4 and game['encounter']['kills']>=1
assert burn['Accepted'] and burn['SessionCount']==2
old=Path('C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/build/cdroot')
preserved={}
for index in (1,2):
    for p in (old/f'm{index}').iterdir():
        if p.is_file():
            q=ROOT/'build/cdroot'/f'm{index}'/p.name;assert sha(p)==sha(q),q
            preserved[str(q.relative_to(ROOT/'build/cdroot'))]=sha(q)
(ROOT/'build/preserved-assets.json').write_text(json.dumps(preserved,indent=2))
samples={r['capture']:r for r in tour['model_lod_results']}
baseline=load('build/baseline-performance.json')['model_lod_results'];performance=[]
for i in range(7):
    for l in range(3):
        b=next(r for r in baseline[:21] if r['model']==i and r['lod']==l);n=samples[f'model-{i}-lod-{l}.png']
        performance.append({'model':catalog[i]['name'],'lod':l,'previous_us':b['render_us'],'current_us':n['render_us'],'frame_work_speedup':b['render_us']/n['render_us']})
(ROOT/'build/performance-comparison.json').write_text(json.dumps(performance,indent=2))
lines=['# Sector 9 native verification','','Testing used official Flycast 2.7 with stock 16 MiB RAM / 8 MiB VRAM. The application runs native SH-4 code and submits real PowerVR polygons and S/R bump textures. Captures come from KOS after GPU rendering.','','## Passed checks','',f'- {len(catalog)} exhibits and {len(catalog)*3} successful model/LOD capture selections. Single-LOD assets reuse that LOD for subsequent selections.','- Native bump/Gouraud, moving-light and wireframe comparisons.','- Original room collision, doorway crossing, close-up inspection and optional third pass.','- Two independently moving enemies: actual supplied walk/attack playback, melee damage, hits, kill, reload, four broken lights and flashlight illumination.','- Door transitions facility -> imported corridor -> dungeon -> facility. Daven, Emily and recovered sage render in native 3D; the keeper opens dialogue.','- Independent handgun, flamethrower, sword and flashlight meshes.','- Hardware ADPCM music starts, callback buffers advance, and the stream reports no errors. Automated checks verify stream progress rather than subjective listening quality.','- Interactive release CDI boots without test screenshot buffers.',f"- Two-session self-boot layout and all {disc['asset_files_verified']} packaged files verified byte-for-byte. ImgBurn/Padus accepts both tracks.",'','## Preserved detail and frame work','','Sun Knight and Hollowmourn mesh and texture files match the previous project byte-for-byte (`build/preserved-assets.json`). Lythos is a coherent remesh/rebake from the original high-poly source; its old broken conversion and the pre-expansion encounter snapshot are retained.','','These are individual native frame-work samples, not sustained hardware benchmarks. Camera centering and environment materials also changed. Model switches include disc I/O, so rolling FPS in screenshots can lag the current scene.','','| Model | LOD | Previous work | Current work | Ratio |','|---|---:|---:|---:|---:|']
for r in performance:
    if r['model'] in ('HOLLOWMOURN','SUN KNIGHT'):
        lines.append(f"| {r['model']} | {r['lod']+1} | {r['previous_us']/1000:.1f} ms | {r['current_us']/1000:.1f} ms | {r['frame_work_speedup']:.2f}x |")
lines+=['','## All exhibit samples','','| Exhibit | LOD 1 tris / work ms | LOD 2 tris / work ms | LOD 3 tris / work ms |','|---|---:|---:|---:|']
for m in catalog:
    cells=[]
    for i in range(3):
        l=m['lods'][min(i,len(m['lods'])-1)];r=samples[f"model-{m['id']}-lod-{i}.png"];cells.append(f"{l['triangles']:,} / {r['render_us']/1000:.1f}")
    lines.append('| '+m['name']+' | '+' | '.join(cells)+' |')
g=game['encounter'];w=world['world']
lines+=['',f"Encounter test: {game['observed_emulated_fps_min']:.1f}-{game['observed_emulated_fps_max']:.1f} emulated FPS across scripted scenes; {g['attack_events']} enemy attacks, {g['hits']} hits, {g['kills']} kill, {g['broken_lights']} broken lights and {g['reloads']} reload. Connected areas: {w['transitions']} transitions, {w['talks']} conversation, {w['weapon_switches']} weapon changes.",'',f"Release startup: {boot['fps100']/100:.1f} emulated FPS, {boot['texture_bytes']/1048576:.2f} MiB textures, {boot['free_vram']/1048576:.2f} MiB free VRAM. Higher LODs and crowded/close-up scenes remain slow. Physical Dreamcast boot, audio and frame rate have not been tested for this release.",'','Daven and Emily are static pose previews with source rigs/clips retained. The original zombies have actual walk/attack playback. Lighting and metal reflections are fixed-function approximations, without modern PBR or Doom 3 shadow volumes.','','## Release identity','',f"CDI SHA-256: `{disc['sha256']}`",'',f"ELF SHA-256: `{boot['elf_sha256']}`",'','Evidence: `test-state/verification.json`, `model-tour.json`, `encounter-verification.json`, `world-verification.json`, `release-boot.json`, plus `dist/disc-verification.json` and `burner-compatibility.json`. Connected-area screenshots: `test-state/world-01.png` through `world-11.png`.','']
(ROOT/'TEST-RESULTS.md').write_text('\n'.join(lines),encoding='utf-8')
for filename in ('README.md','QUICKSTART.txt','MODEL-ASSESSMENT.md','NEW-ASSETS.md','ATTRIBUTIONS.md','TEST-RESULTS.md'):(ROOT/'dist'/filename).write_bytes((ROOT/filename).read_bytes())
print('Verified final artifacts; wrote test, performance and asset-preservation records.')
