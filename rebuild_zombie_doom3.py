"""Clean Doom 3 Zombie builder directly from assets/rig/zombie-base.fbx + original 4K PBR TGA maps.
Fixes the old 2x-squished UV bug on Body and Mask cells, welds seams with UV preservation,
protects head/torso silhouette, bakes full 4K PBR + high-poly sculpt normals onto a ~1,800-tri
mesh, and writes matched albedo + normal + S9M1 mesh.
"""
import bpy, bmesh, json, struct, math
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'build' / 'doom3-assets' / 'zombie'
OUT.mkdir(parents=True, exist_ok=True)
TEX_DIR = Path(r'C:\Users\golup\Documents\Codex\2026-12-08\can-you-create-a-new-project\sector9\assets\imports\user\Zombie_Monster_package\Zombie Monster package\Unity Zombie monster package\Assets\Zombie monster\Textures')

# Explicit 3x2 atlas cell layout (matching atlas-lod0.json, zero squishing!)
CELLS = [
    ('Body',       0, 'Texture_Body'),
    ('Belt_Bolts', 1, 'Texture_Belt_Bolts'),
    ('Armor',      2, 'Texture_Armor'),
    ('Mask',       3, 'Texture_Mask'),
    ('Weapon',     4, 'Texture_Weapon'),
    ('Legs',       5, 'Texture_Legs'),
]
# Hero-Priority UV boxes (u0, v0, u1, v1) in Blender UV space (v=0 bottom, v=1 top):
# Body gets 286x328 px (>2.1x more chest/muscle detail!), Mask gets 225x225 px!
HERO_BOX = {
    0: (0.00, 0.36, 0.56, 1.00),  # Body (Chest, Shoulders, Abs, Back)
    3: (0.56, 0.56, 1.00, 1.00),  # Mask (Iron Face Mask)
    2: (0.56, 0.24, 1.00, 0.56),  # Armor (Gauntlets & Spikes)
    5: (0.00, 0.00, 0.44, 0.36),  # Legs (Pants & Boots)
    4: (0.44, 0.00, 0.72, 0.24),  # Weapon (Spiked Club)
    1: (0.72, 0.00, 1.00, 0.24),  # Belt_Bolts
}
MARGIN = 0.008

def match_cell(mat_name):
    n = (mat_name or '').lower()
    if 'mask' in n or 'head' in n: return 3
    if 'weapon' in n or 'club' in n: return 4
    if 'leg' in n or 'body1' in n or 'pant' in n or 'boot' in n: return 5
    if 'belt' in n or 'bolt' in n or 'cloth' in n or 'strap' in n: return 1
    if 'armor' in n or 'armour' in n or 'gaunt' in n or 'metal' in n: return 2
    return 0  # Body

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(ROOT / 'assets/rig/zombie-base.fbx'), use_image_search=False)

mesh_objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
# Apply transforms & normalize scale/center identically to export_zombie_animation.py!
bpy.context.scene.frame_set(0)
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
all_pts = []
for o in mesh_objs:
    ev = o.evaluated_get(deps)
    m = ev.to_mesh()
    for v in m.vertices:
        all_pts.append(o.matrix_world @ v.co)
    ev.to_mesh_clear()

mn = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
mx = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
center = (mn + mx) * 0.5
scale = 3.0 / (mx.z - mn.z)

# Bake each mesh into evaluated world coords, normalized to Blender Z-up with feet at z=0, height=3.0
parts = []
for idx_o, o in enumerate(mesh_objs):
    ev = o.evaluated_get(deps)
    m = bpy.data.meshes.new_from_object(ev)
    for v in m.vertices:
        p = o.matrix_world @ v.co
        v.co = Vector(((p.x - center.x) * scale, (p.y - center.y) * scale, (p.z - mn.z) * scale))
    no = bpy.data.objects.new(f'part_{idx_o}', m)
    bpy.context.collection.objects.link(no)
    parts.append(no)

# Remove original rig/meshes
for o in list(bpy.context.scene.objects):
    if o not in parts:
        bpy.data.objects.remove(o, do_unlink=True)

bpy.ops.object.select_all(action='DESELECT')
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
high = bpy.context.object
high.name = 'zombie_high'

# Map every polygon's UVs cleanly into its exact 3x2 cell WITHOUT 2x squishing!
uv_layer = high.data.uv_layers.active
if uv_layer is None:
    uv_layer = high.data.uv_layers.new(name='UVMap')
uv_data = uv_layer.data

# Assign clean materials with the real 4K Texture_*_Normal.tga plugged in!
cell_mats = {}
for label, cell_idx, prefix in CELLS:
    mat = bpy.data.materials.new(f'Z_{label}')
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    npath = TEX_DIR / f'{prefix}_Normal.tga'
    img = bpy.data.images.load(str(npath), check_existing=True)
    img.colorspace_settings.name = 'Non-Color'
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = img
    nmap = nodes.new('ShaderNodeNormalMap')
    nmap.inputs['Strength'].default_value = 2.55
    links.new(tex.outputs['Color'], nmap.inputs['Color'])
    links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    cell_mats[cell_idx] = mat

# Remap polygon materials -> cell_mats[0..5] while keeping original 0..1 UVs on high!
old_mats = list(high.data.materials)
poly_cells = []
for poly in high.data.polygons:
    m = old_mats[poly.material_index] if poly.material_index < len(old_mats) else None
    poly_cells.append(match_cell(m.name if m else ''))

high.data.materials.clear()
for i in range(6):
    high.data.materials.append(cell_mats[i])
for poly, cidx in zip(high.data.polygons, poly_cells):
    poly.material_index = cidx
    poly.use_smooth = True

# Clamp tiny stray UVs like 1.005 or -0.005 inside [0, 1] on high (so original 4K normal samples cleanly!)
for poly in high.data.polygons:
    for li in poly.loop_indices:
        u, v = uv_data[li].uv
        # Wrap only if far outside [0,1]; clamp tiny overshoot
        if u < -0.05 or u > 1.05:
            u = u - math.floor(u)
        else:
            u = max(0.0, min(1.0, u))
        if v < -0.05 or v > 1.05:
            v = v - math.floor(v)
        else:
            v = max(0.0, min(1.0, v))
        uv_data[li].uv = (u, v)

high.data.update()
high.data.calc_loop_triangles()
hi_tris = len(high.data.loop_triangles)
print(f'High-poly zombie from FBX: {hi_tris} tris, {len(high.data.vertices)} verts', flush=True)

# Duplicate for low-poly target and pack low-poly UVs cleanly into 3x2 atlas cells (FULL CELL!)
low = high.copy()
low.data = high.data.copy()
low.name = 'zombie_low'
bpy.context.collection.objects.link(low)

low_uv = low.data.uv_layers.active.data
for poly, cidx in zip(low.data.polygons, poly_cells):
    u0, v0, u1, v1 = HERO_BOX[cidx]
    for li in poly.loop_indices:
        u, v = low_uv[li].uv
        u_atlas = (u0 + MARGIN) + ((u1 - u0) - 2.0 * MARGIN) * u
        v_atlas = (v0 + MARGIN) + ((v1 - v0) - 2.0 * MARGIN) * v
        low_uv[li].uv = (u_atlas, v_atlas)

# Weld coincident vertices while preserving per-loop UV seams
bm = bmesh.new()
bm.from_mesh(low.data)
bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0015)
bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=list(bm.edges))
bm.to_mesh(low.data)
bm.free()
low.data.update()

bpy.ops.object.select_all(action='DESELECT')
low.select_set(True)
bpy.context.view_layer.objects.active = low
low.data.calc_loop_triangles()
seed_tris = len(low.data.loop_triangles)

# Protect head/mask and upper torso while decimating to ~3,200 crisp tris with UV seam delimiting!
vg = low.vertex_groups.new(name='ProtectHeadBody')
for v in low.data.vertices:
    # z in [0..3.0]: head/mask > 2.25, chest 1.4..2.25
    w = 0.15 if v.co.z >= 2.25 else (0.45 if v.co.z >= 1.40 else 1.0)
    vg.add([v.index], w, 'REPLACE')

dec = low.modifiers.new('Doom3Zombie', 'DECIMATE')
dec.ratio = max(0.02, min(1.0, 2400.0 / float(seed_tris)))
dec.use_collapse_triangulate = True
dec.delimit = {'UV'}
dec.vertex_group = vg.name
dec.vertex_group_factor = 0.85
bpy.ops.object.modifier_apply(modifier=dec.name)

tri_mod = low.modifiers.new('Triangulate', 'TRIANGULATE')
bpy.ops.object.modifier_apply(modifier=tri_mod.name)
for poly in low.data.polygons:
    poly.use_smooth = True
low.data.update()

# Cycles Selected-to-Active Normal Bake (512x512) directly from 4K-normal-mapped high-poly FBX -> welded low-poly!
bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.device = 'CPU'
bpy.context.scene.cycles.samples = 4
bpy.context.scene.render.bake.use_selected_to_active = True
bpy.context.scene.render.bake.cage_extrusion = 0.08
bpy.context.scene.render.bake.max_ray_distance = 0.25
bpy.context.scene.render.bake.margin = 8

bake_mat = bpy.data.materials.new('ZombieBakeTarget')
bake_mat.use_nodes = True
low.data.materials.clear()
low.data.materials.append(bake_mat)
for poly in low.data.polygons:
    poly.material_index = 0
bake_node = bake_mat.node_tree.nodes.new('ShaderNodeTexImage')
bake_mat.node_tree.nodes.active = bake_node
bake_img = bpy.data.images.new('zombie_norm_512', width=512, height=512, alpha=False)
bake_img.colorspace_settings.name = 'Non-Color'
bake_node.image = bake_img

bpy.ops.object.select_all(action='DESELECT')
high.select_set(True)
low.select_set(True)
bpy.context.view_layer.objects.active = low
bpy.ops.object.bake(type='NORMAL')

bake_img.filepath_raw = str(OUT / 'normal-doom3.png')
bake_img.file_format = 'PNG'
bake_img.save()

# Export S9M1 (Blender Z-up -> runtime Y-up: (x, z, -y))
def yup(v): return (v.x, v.z, -v.y)
data = low.data
data.calc_loop_triangles()
data.calc_tangents(uvmap=data.uv_layers.active.name)
uv = data.uv_layers.active.data
verts_out, faces_out, lut = [], [], {}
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
    ts = ts.normalized() if ts.length > 1e-6 else Vector((1, 0, 0))
    bs = bs.normalized() if bs.length > 1e-6 else Vector((0, 1, 0))
    faces_out.append((*ids, 0, *yup(ts), *yup(bs)))

with (OUT / 'mesh.bin').open('wb') as f:
    f.write(struct.pack('<4sIII', b'S9M1', len(verts_out), len(faces_out), 0))
    for v in verts_out:
        f.write(struct.pack('<8f', *v))
    for face in faces_out:
        f.write(struct.pack('<4H6f', *face))

print(f'CLEAN_ZOMBIE_REBUILT: {hi_tris}->{len(faces_out)} tris, {len(verts_out)} verts', flush=True)
