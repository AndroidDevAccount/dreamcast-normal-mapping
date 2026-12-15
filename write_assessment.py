"""Combine per-file Blender measurements with the archive/texture inventory."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
inv=json.loads((ROOT/'build/inventory.json').read_text())
rows=json.loads((ROOT/'build/model-assessments.json').read_text())
for r in rows:
    if 'report' not in r:
        # Blender 5 assessments of the two newer .blend formats.
        slug='SunKnightWarrior-c3d47d1f' if 'SunKnight' in r['source'] else 'Iron-Stalker-ef0b0f4c'
        p=ROOT/'build/assessments'/slug/'assessment.json'
        if p.exists():r['report']=str(p.parent.relative_to(ROOT));r.pop('error',None)
    if 'report' in r:
        d=json.loads((ROOT/r['report']/'assessment.json').read_text());r.update({k:d[k] for k in ('totals','armatures','animations')});r['materials']=d['material_count']
(ROOT/'build/model-assessments.json').write_text(json.dumps(rows,indent=2))
families=[('Hollowmourn','hollow','Hollowmourn, the Silent Blade.glb','One 4K base color and normal; 2K packed metallic/roughness and emission.','Static sculpture; no rig or animation.'),
 ('Lythos','lythos-repaired','Lythos.fbx','Six materials; 4K UDIM sets: base color, normal, roughness, metallic, plus head emission. FBX has no connected textures; pipeline reconnects accompanying UDIMs.','No armature or animation supplied. The fragmented conversion was replaced by a coherent 12K/18K/24K remeshed surface. Source Base Color is transferred through emission to avoid black diffuse bakes on fully metallic materials.'),
 ('Iron Stalker','iron','Iron-Stalker.fbx','Four FBX materials, multiple 4K base/normal/metal/roughness/emission maps and alpha. Blender source contains additional scene materials.','297-bone rig; IdleBreathing clip; Blender source also DefaultPose/InspectionPose. Dense rig is unsuitable unchanged; exhibit initially uses evaluated pose.'),
 ('Zombie Monster','zombie','Base mesh.fbx','Six materials, 4K albedo/diffuse, normal, metallic/gloss, roughness, AO, specular and emission for six body/armor groups.','121-bone base rig; 14 animation FBXs. Walking and attack are now baked into 22 shared vertex poses (1,001,112 bytes) on a separate 3,000-triangle, 2,528-vertex encounter mesh (176,912 bytes). Both live enemies share these files and the inspection textures. The inspection LODs below remain unchanged.'),
 ('Sun Knight','sun','SunKnightWarrior.fbx','One FBX material; four 2K JPEG base color/normal/metallic/roughness maps. Blender scene contains an extra material/object.','Static; no skeleton or animation.'),
 ('Gargoyle','gargoyle','SAMPLE.obj','No supplied texture maps; OBJ has one placeholder material, STL none.','Static sculpt, no UVs/rig/clips. New UV atlas and high-to-low geometric normal baking required.'),
 ('Damaged Helmet','helmet','DamagedHelmet.glb','One material; five 2048x2048 images containing base color, normal, metallic/roughness, AO and emission maps.','Static reference asset with no rig/animations; full image metadata is in build/helmet/assessment.json.')]
def source_row(file):
    if file=='DamagedHelmet.glb':
        d=json.loads((ROOT/'build/helmet/assessment.json').read_text());return dict(d,materials=d['material_count'])
    return next(r for r in rows if Path(r['source']).name==file and (file!='Base mesh.fbx' or 'Animation FBX' in r['source']))
lines=['# Sector 9 model assessment','','Measured locally with Blender 4.3.2; newer .blend files inspected with portable Blender 5.0.1. Original downloads were read/copied, never saved over. Counts describe source meshes before conversion, not evaluated subdivision surfaces. Full file-level measurements and animation names are in `build/model-assessments.json` and `build/assessments/`.','','| Model | Original vertices | Polygons | Triangles | Materials |','|---|---:|---:|---:|---:|']
for name,slug,file,maps,note in families:
    r=source_row(file)
    t=r['totals'];lines.append(f"| {name} | {t['vertices']:,} | {t['polygons']:,} | {t['triangles']:,} | {r['materials']} |")
lines+=['','Source-position counts are not always GPU vertex counts: UV seams, split normals, and material boundaries duplicate runtime vertices. For example Hollowmourn GLB has 390,044 imported vertices while its OBJ has 356,186.','','## Per-model suitability and conversions','']
for name,slug,file,maps,note in families:
    lines += [f'### {name}','',maps+' '+note,'']
    t=source_row(file)['totals'];baseline=(t['vertices']*32+t['triangles']*12)/1048576
    lines += [f'A baseline unconverted position/normal/UV mesh with uint32 indices would occupy approximately **{baseline:.2f} MiB**, before textures, skinning data or rendering buffers. This is an estimate, not Blender process memory.','']
    p=ROOT/'build'/slug/'assessment.json'
    if p.exists() and 'lods' in (d:=json.loads(p.read_text())):
        lines+=['| LOD | Triangles | Exported vertices | Mesh RAM | Mesh + transform/light caches |','|---|---:|---:|---:|---:|']
        for i,l in enumerate(d['lods']):lines.append(f"| {i+1} | {l['triangles']:,} | {l['vertices']:,} | {l['ram_bytes']/1048576:.2f} MiB | {(l['ram_bytes']+l['vertices']*117)/1048576:.2f} MiB |")
        lines+=['',d.get('conversion',''),'']
    else:lines+=['Recommended first LODs: 6K, 12K and 24K triangles; bake geometric detail into a tangent-space normal atlas. Conversion in progress.','']
lines+=['## Texture and memory budget','','One resident model: 512x512 RGB565 albedo (512 KiB), 512x512 native S/R bump (512 KiB), 256x256 RGB565 highlight mask (128 KiB): **1.125 MiB VRAM**. Base wall color+bump, environment lookup, font and glow add approximately 424 KiB; framebuffer, PowerVR object/tile buffers and vertex buffers consume further VRAM. Runtime overlay reads `pvr_mem_available()` rather than treating all 8 MiB as texture space.','','Mesh files hold 32-byte split vertices and 32-byte indexed triangle/tangent records. Transform/lighting caches add approximately 117 bytes per vertex; the shared draw cache is approximately 3 MiB. The test build additionally holds four 640x480 RGB captures (~3.52 MiB), which are absent from the release. Only the current model/LOD resides in RAM and VRAM. The other models and LODs remain on disc.','','Uncompressed 4K RGBA maps cost 64 MiB **each**, so none can be used unchanged in 8 MiB VRAM. Lythos alone has many UDIM tiles and requires severe atlas reduction. Original material maps are retained in project-local imports for higher-resolution experiments.','','The archived Unity editor Library/PackageCache contains sample meshes, icons and editor caches. They are listed in the complete archive inventory but are not separate user-selected showcase models. Duplicate zombie files from the Unity project are recorded and identical hashes reuse measurements.','','## Limits and licensing','','Normal maps preserve lighting detail; silhouettes, holes, transparency, shadows, and displaced outlines still require geometry or other techniques. The first runtime uses a single tangent-space bump light, an optional approximate vertex-lit specular/rim pass, and room culling. It does not implement Xbox 360 shaders, PBR, normal-mapped specular or soft dynamic shadows.','','Downloaded model redistribution rights were not established from the archives: keep this build private unless their source licenses permit sharing. Khronos Damaged Helmet retains the original authors and CC BY/CC BY-NC attribution in `ATTRIBUTIONS.md`.','','## Technical sources','','- [Sega System Architecture, bump algorithm pp.118–120](https://segaretro.org/images/7/78/DreamcastDevBoxSystemArchitecture.pdf#page=119)','- [KallistiOS official hardware bump example](https://github.com/KallistiOS/KallistiOS/blob/master/examples/dreamcast/pvr/bumpmap/bump.c)','- [PowerVR texture formats](https://dreamcast.wiki/Texture_Formats)','- [KallistiOS bump light packing](https://kos-docs.dreamcast.wiki/group__math__intrinsics.html)','']
(ROOT/'MODEL-ASSESSMENT.md').write_text('\n'.join(lines),encoding='utf-8')
print('Wrote MODEL-ASSESSMENT.md with '+str(len(rows))+' source-file records.')
