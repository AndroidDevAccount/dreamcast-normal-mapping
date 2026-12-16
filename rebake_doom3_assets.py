"""Blender 4.3 Doom 3 normal-map re-baker.
Takes each high-poly S9M mesh + its high-res normal map, welds seams to eliminate
cracks, decimates to Dreamcast Doom 3 budgets (500-2200 tris), and runs Cycles
selected-to-active tangent-space normal baking from the high-poly sculpt onto the
welded low-poly mesh.

Run: blender --background --threads 8 --python-exit-code 1 --python rebake_doom3_assets.py
"""
import bpy, bmesh, json, struct, sys, math
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT_ROOT = ROOT / 'build' / 'doom3-assets'
OUT_ROOT.mkdir(parents=True, exist_ok=True)

# (name, source_dir_rel, high_s9m, high_norm_candidates, target_tris, bake_size, weld_dist, protect_head)
JOBS = [
    ('zombie',       'build/zombie',                  'lod2.s9m', ['../doom3-assets/zombie/source-normal-atlas-2k.png', 'normal-lod2.png'], 1800, 512, 0.0015, True),
    ('emily',        'build/r4-assets/emily',         'lod2.s9m', ['normal-lod2.png', 'normal-lod0.png'], 1500, 512, 0.0015, True),
    ('daven',        'build/revised-assets/daven',    'lod2.s9m', ['normal-lod2.png', 'normal-lod0.png'], 1300, 512, 0.0015, False),
    ('sun',          'build/sun',                     'lod2.s9m', ['normal-lod2.png', 'normal.png'],      1300, 512, 0.0015, False),
    ('hollow',       'build/hollow',                  'lod2.s9m', ['normal-lod2.png', 'normal.png'],      1300, 512, 0.0025, False),
    ('sage',         'build/revised-assets/sage',     'lod2.s9m', ['normal-lod2.png', 'normal-lod0.png'], 1100, 256, 0.0015, False),
    ('corridor',     'build/new-assets/corridor',     'lod0.s9m', ['normal-lod0.png', 'normal.png'],      2200, 512, 0.0020, False),
    ('dungeon',      'build/new-assets/dungeon',      'lod0.s9m', ['normal-lod0.png', 'normal.png'],      2200, 512, 0.0020, False),
    ('handgun',      'build/new-assets/handgun',      'lod2.s9m', ['normal-lod2.png', 'normal-lod0.png'],  650, 256, 0.0015, False),
    ('flamethrower', 'build/new-assets/flamethrower', 'lod2.s9m', ['normal-lod2.png', 'normal-lod0.png'],  750, 256, 0.0015, False),
    ('sword',        'build/new-assets/sword',        'lod2.s9m', ['normal-lod2.png', 'normal-lod0.png'],  600, 256, 0.0015, False),
    ('flashlight',   'build/new-assets/flashlight',   'lod0.s9m', ['normal-lod0.png', 'normal.png'],       500, 256, 0.0015, False),
]

only = set()
if '--' in sys.argv:
    args = sys.argv[sys.argv.index('--') + 1:]
    only = set(args)

def yup(v):
    return (v.x, v.z, -v.y)

def load_s9m_object(name, s9m_path):
    raw = s9m_path.read_bytes()
    magic, nv, nf, flags = struct.unpack_from('<4sIII', raw, 0)
    if magic != b'S9M1':
        raise ValueError(f'Not an S9M1 file: {s9m_path}')
    verts = [struct.unpack_from('<8f', raw, 16 + i * 32) for i in range(nv)]
    faces_raw = [struct.unpack_from('<4H', raw, 16 + nv * 32 + i * 32) for i in range(nf)]
    # S9M runtime Y-up -> Blender Z-up: (x, -z, y)
    coords = [(v[0], -v[2], v[1]) for v in verts]
    tris = [(f[0], f[1], f[2]) for f in faces_raw]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords, [], tris)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name='UVMap')
    cutout_attr = mesh.attributes.new(name='native_cutout', type='INT', domain='FACE')
    for poly, fraw in zip(mesh.polygons, faces_raw):
        poly.use_smooth = True
        cutout_attr.data[poly.index].value = int(fraw[3] & 1)
        for li in poly.loop_indices:
            v = verts[mesh.loops[li].vertex_index]
            uv_layer.data[li].uv = (v[6], 1.0 - v[7])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj, nv, nf

def run_job(job):
    name, src_rel, high_s9m, norm_cands, target_tris, bake_size, weld_dist, protect_head = job
    if only and name not in only:
        return None
    src_dir = ROOT / src_rel
    s9m_path = src_dir / high_s9m
    if not s9m_path.exists():
        s9m_path = src_dir / 'lod0.s9m'
    norm_path = next((src_dir / c for c in norm_cands if (src_dir / c).exists()), None)
    out_dir = OUT_ROOT / name
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    high, hi_nv, hi_nf = load_s9m_object(f'{name}_high', s9m_path)

    # Give high-poly its source tangent normal map so Cycles bakes BOTH
    # geometric sculpt detail AND source micro-detail into the low-poly normal map.
    hi_mat = bpy.data.materials.new(f'{name}_hi_mat')
    hi_mat.use_nodes = True
    nodes = hi_mat.node_tree.nodes
    links = hi_mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    if norm_path is not None:
        img = bpy.data.images.load(str(norm_path), check_existing=True)
        img.colorspace_settings.name = 'Non-Color'
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = img
        nmap = nodes.new('ShaderNodeNormalMap')
        nmap.inputs['Strength'].default_value = 1.75 if name == 'zombie' else 1.25
        links.new(tex.outputs['Color'], nmap.inputs['Color'])
        links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    high.data.materials.append(hi_mat)

    # Duplicate for welded low-poly target
    low = high.copy()
    low.data = high.data.copy()
    low.name = f'{name}_low'
    bpy.context.collection.objects.link(low)

    # Weld coincident vertices while keeping per-loop UVs intact -> fixes cracks/separation!
    bm = bmesh.new()
    bm.from_mesh(low.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=weld_dist)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=list(bm.edges))
    bm.to_mesh(low.data)
    bm.free()
    low.data.update()

    bpy.ops.object.select_all(action='DESELECT')
    low.select_set(True)
    bpy.context.view_layer.objects.active = low

    low.data.calc_loop_triangles()
    seed_tris = len(low.data.loop_triangles)
    if seed_tris > target_tris:
        dec = low.modifiers.new('Doom3LOD', 'DECIMATE')
        dec.ratio = max(0.02, min(1.0, target_tris / float(seed_tris)))
        dec.use_collapse_triangulate = True
        if name in ('zombie', 'emily', 'daven', 'corridor', 'dungeon'):
            dec.delimit = {'UV'}
        if protect_head:
            zs = [v.co.z for v in low.data.vertices]
            z_head = min(zs) + (max(zs) - min(zs)) * 0.78
            vg = low.vertex_groups.new(name='ProtectHead')
            for v in low.data.vertices:
                w = 0.25 if v.co.z >= z_head else 1.0
                vg.add([v.index], w, 'REPLACE')
            dec.vertex_group = vg.name
            dec.vertex_group_factor = 0.85
        bpy.ops.object.modifier_apply(modifier=dec.name)

    tri_mod = low.modifiers.new('Triangulate', 'TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=tri_mod.name)
    for poly in low.data.polygons:
        poly.use_smooth = True
    low.data.update()

    # Cycles selected-to-active tangent-space normal bake (high -> welded low)
    bpy.context.scene.render.engine = 'CYCLES'
    bpy.context.scene.cycles.device = 'CPU'
    bpy.context.scene.cycles.samples = 4
    bpy.context.scene.render.bake.use_selected_to_active = True
    bpy.context.scene.render.bake.cage_extrusion = 0.08
    bpy.context.scene.render.bake.max_ray_distance = 0.25
    bpy.context.scene.render.bake.margin = 8

    bake_mat = bpy.data.materials.new(f'{name}_bake_mat')
    bake_mat.use_nodes = True
    low.data.materials.clear()
    low.data.materials.append(bake_mat)
    for poly in low.data.polygons:
        poly.material_index = 0
    bake_node = bake_mat.node_tree.nodes.new('ShaderNodeTexImage')
    bake_mat.node_tree.nodes.active = bake_node
    bake_img = bpy.data.images.new(f'{name}_norm', width=bake_size, height=bake_size, alpha=False)
    bake_img.colorspace_settings.name = 'Non-Color'
    bake_node.image = bake_img

    bpy.ops.object.select_all(action='DESELECT')
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type='NORMAL')

    out_norm = out_dir / 'normal-doom3.png'
    bake_img.filepath_raw = str(out_norm)
    bake_img.file_format = 'PNG'
    bake_img.save()

    # Export welded low-poly S9M1 with fresh Mikktspace tangents matching the baked normal map
    data = low.data
    data.calc_loop_triangles()
    data.calc_tangents(uvmap=data.uv_layers.active.name)
    uv = data.uv_layers.active.data
    cutout_attr = data.attributes.get('native_cutout')
    verts_out = []
    faces_out = []
    lut = {}
    for tri in data.loop_triangles:
        ids = []
        ts = Vector((0, 0, 0))
        bs = Vector((0, 0, 0))
        for li in tri.loops:
            loop = data.loops[li]
            v = data.vertices[loop.vertex_index]
            pos = yup(v.co)
            nrm = yup(loop.normal)
            tex = (uv[li].uv.x, 1.0 - uv[li].uv.y)
            key = tuple(round(float(x), 6) for x in (*pos, *nrm, *tex))
            if key not in lut:
                lut[key] = len(verts_out)
                verts_out.append((*pos, *nrm, *tex))
            ids.append(lut[key])
            ts += loop.tangent
            bs += loop.bitangent
        cutout = int(cutout_attr.data[tri.polygon_index].value) if cutout_attr else 0
        if ts.length > 1e-6:
            ts.normalize()
        else:
            ts = Vector((1, 0, 0))
        if bs.length > 1e-6:
            bs.normalize()
        else:
            bs = Vector((0, 1, 0))
        faces_out.append((*ids, cutout, *yup(ts), *yup(bs)))

    out_mesh = out_dir / 'mesh.bin'
    with out_mesh.open('wb') as f:
        f.write(struct.pack('<4sIII', b'S9M1', len(verts_out), len(faces_out), 0))
        for v in verts_out:
            f.write(struct.pack('<8f', *v))
        for face in faces_out:
            f.write(struct.pack('<4H6f', *face))

    info = {
        'name': name,
        'source_mesh': str(s9m_path.relative_to(ROOT)),
        'source_tris': hi_nf,
        'source_verts': hi_nv,
        'baked_tris': len(faces_out),
        'baked_verts': len(verts_out),
        'bake_size': bake_size,
        'weld_dist': weld_dist,
        'head_protected': protect_head,
    }
    (out_dir / 'doom3-meta.json').write_text(json.dumps(info, indent=2))
    print(f'REBAKED {name}: {hi_nf}->{len(faces_out)} tris, {hi_nv}->{len(verts_out)} verts ({bake_size}x{bake_size} normal)', flush=True)
    return info

results = []
for job in JOBS:
    r = run_job(job)
    if r:
        results.append(r)
(OUT_ROOT / 'summary.json').write_text(json.dumps(results, indent=2))
print('DOOM3_REBAKE_DONE', len(results), flush=True)
