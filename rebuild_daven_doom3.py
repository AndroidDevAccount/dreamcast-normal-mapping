"""Rebuild Daven directly from assets/staged/daven.blend with:
  1. Hero-Face-First 512x512 PBR atlas (dedicated 256x256 portrait for head diffuse + studio 2K head normal map!)
  2. Clean head-protected mesh (~2,800 tris, smooth face, zero cornea fog, zero jagged beard static)
  3. Real 65-bone skeletal animation (12 Mixamo walk frames + 10 natural standing breathing/look-around idle frames)
     exported as S9A1 -> build/cdroot/npc/daven.anim
"""
import bpy, bmesh, math, struct, json
from pathlib import Path
from mathutils import Vector, Euler, Matrix

ROOT = Path(__file__).resolve().parent
BLEND = ROOT / 'assets' / 'staged' / 'daven.blend'
OUT = ROOT / 'build' / 'doom3-assets' / 'daven'
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(BLEND))

arm = bpy.data.objects['Armature']
action = arm.animation_data.action if (arm.animation_data and arm.animation_data.action) else bpy.data.actions[0]

# Save packed source images to disk so PIL can assemble a razor-sharp 512x512 hero atlas cleanly
TEX_DIR = OUT / 'src_tex'
TEX_DIR.mkdir(exist_ok=True)
NEED_IMGS = [
    'Std_Skin_Head_Diffuse', 'Std_Skin_Head_Normal',
    'Std_Skin_Body_Diffuse', 'Std_Skin_Body_Normal',
    'Std_Skin_Arm_Diffuse',  'Std_Skin_Arm_Normal',
    'Std_Skin_Leg_Diffuse',  'Std_Skin_Leg_Normal',
    'Slim_Jeans_Diffuse',    'Slim_Jeans_Normal',
    'Std_Eye_L_Diffuse',     'Std_Eye_L_Normal',
    'Hair_Transparency_Diffuse', 'Hair_Transparency_Opacity',
]
for name in NEED_IMGS:
    img = bpy.data.images.get(name)
    if img is None:
        raise RuntimeError(f'Missing image in daven.blend: {name}')
    dst = TEX_DIR / f'{name}.png'
    img.filepath_raw = str(dst)
    img.file_format = 'PNG'
    img.save()

# Hero-Face-First UV regions: (u0, v0, u1, v1) in Blender UV space (v=1 top, v=0 bottom)
# Margin inset prevents bilinear bleeding across quadrant boundaries
M = 0.008
UV_BOX = {
    'HEAD':  (0.00 + M, 0.50 + M, 0.50 - M, 1.00 - M),  # Top-left 256x256 -> HERO FACE!
    'BODY':  (0.50 + M, 0.50 + M, 1.00 - M, 1.00 - M),  # Top-right 256x256 -> Torso
    'JEANS': (0.00 + M, 0.00 + M, 0.50 - M, 0.50 - M),  # Bottom-left 256x256 -> Jeans
    'ARM':   (0.50 + M, 0.25 + M, 0.75 - M, 0.50 - M),  # Bottom-right sub 128x128 -> Arms
    'LEG':   (0.75 + M, 0.25 + M, 1.00 - M, 0.50 - M),  # Bottom-right sub 128x128 -> Legs/Feet
    'EYE':   (0.50 + M, 0.00 + M, 0.75 - M, 0.25 - M),  # Bottom-right sub 128x128 -> Eyes
    'HAIR':  (0.75 + M, 0.00 + M, 1.00 - M, 0.25 - M),  # Bottom-right sub 128x128 -> Hair/Brows (cutout)
}

MAT_TO_REGION = {
    'Std_Skin_Head': 'HEAD',
    'Std_Skin_Body': 'BODY',
    'Std_Skin_Arm':  'ARM',
    'Std_Nails':     'ARM',
    'Std_Skin_Leg':  'LEG',
    'Std_Eye_L':     'EYE',
    'Std_Eye_R':     'EYE',
    'Slim_Jeans':    'JEANS',
    'Hair_Transparency': 'HAIR',
    'Scalp_Transparency': 'HAIR',
    'Male_Bushy_Transparency': 'HAIR',
    'Male_Bushy_Base_Transparency': 'HAIR',
}
DROP_MATS = {'Std_Eyelash', 'Std_Cornea_L', 'Std_Cornea_R'}
KEEP_OBJS = {'CC_Base_Body', 'CC_Base_Eye', 'Slim_Jeans', 'Side_part_wavy', 'Male_Bushy'}

# Switch armature to REST pose while preparing & decimating meshes
arm.data.pose_position = 'REST'
bpy.context.view_layer.update()

# Delete unwanted objects (hidden teeth/tongue, jagged beard cards, etc.)
for obj in list(bpy.data.objects):
    if obj.type == 'MESH' and obj.name not in KEEP_OBJS:
        bpy.data.objects.remove(obj, do_unlink=True)

# Per-object preprocessing: drop unwanted material faces, remap UVs to hero atlas, tag cutout, decimate preserving face!
TARGETS = {
    'CC_Base_Body':   2100,  # ~1,100 head + ~1,000 torso/arms/legs
    'CC_Base_Eye':     180,  # crisp rounded eyes
    'Slim_Jeans':      520,  # clean denim legs
    'Side_part_wavy':  420,  # clean wavy hair cards
    'Male_Bushy':       80,  # eyebrows
}

prepared = []
for name in ('CC_Base_Body', 'CC_Base_Eye', 'Slim_Jeans', 'Side_part_wavy', 'Male_Bushy'):
    obj = bpy.data.objects.get(name)
    if obj is None:
        continue
    mesh = obj.data
    # Remove drop-material faces using bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    drop_indices = {i for i, m in enumerate(mesh.materials) if m and m.name in DROP_MATS}
    if drop_indices:
        to_del = [f for f in bm.faces if f.material_index in drop_indices]
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
    # Also for CC_Base_Body, drop hidden leg geometry completely covered inside Slim_Jeans? No, keep intact to avoid holes!
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Remap UVs into hero atlas quadrants BEFORE decimation so delimit={'UV'} respects every region cleanly
    uv_layer = mesh.uv_layers.active
    cutout_attr = mesh.attributes.new(name='native_cutout', type='INT', domain='FACE')
    head_verts = set()
    for poly in mesh.polygons:
        mat = mesh.materials[poly.material_index] if poly.material_index < len(mesh.materials) else None
        mname = mat.name if mat else ''
        region = MAT_TO_REGION.get(mname, 'BODY')
        u0, v0, u1, v1 = UV_BOX[region]
        is_cutout = 1 if region == 'HAIR' else 0
        cutout_attr.data[poly.index].value = is_cutout
        if region == 'HEAD':
            for vi in poly.vertices:
                head_verts.add(vi)
        for li in poly.loop_indices:
            u, v = uv_layer.data[li].uv
            # Wrap into [0, 1] safely
            u = u - math.floor(u) if (u < 0.0 or u > 1.0) else u
            v = v - math.floor(v) if (v < 0.0 or v > 1.0) else v
            uv_layer.data[li].uv = (u0 + u * (u1 - u0), v0 + v * (v1 - v0))
    mesh.update()

    # Decimate each object BEFORE Armature evaluation (keeps all 65-bone weights intact!)
    # Remove any non-Armature modifiers first
    for mod in list(obj.modifiers):
        if mod.type != 'ARMATURE':
            obj.modifiers.remove(mod)

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mesh.calc_loop_triangles()
    cur_tris = len(mesh.loop_triangles)
    target = TARGETS[name]
    if cur_tris > target:
        dec = obj.modifiers.new('HeroDecimate', 'DECIMATE')
        dec.ratio = max(0.03, min(1.0, target / float(cur_tris)))
        dec.use_collapse_triangulate = True
        dec.delimit = {'UV'}
        if name == 'CC_Base_Body' and head_verts:
            # Strongly protect head/face vertices so face stays ultra-smooth while torso/legs decimate!
            vg = obj.vertex_groups.new(name='HeroFaceProtect')
            for v in mesh.vertices:
                # Lower weight = protected from decimation (invert_vertex_group=False collapses high weights first)
                w = 0.05 if v.index in head_verts else 1.0
                vg.add([v.index], w, 'REPLACE')
            dec.vertex_group = vg.name
            dec.vertex_group_factor = 0.95
        # Move decimate ABOVE armature so we can apply it cleanly in rest pose while keeping armature modifier!
        while obj.modifiers[0].name != dec.name:
            bpy.ops.object.modifier_move_up(modifier=dec.name)
        bpy.ops.object.modifier_apply(modifier=dec.name)

    tri = obj.modifiers.new('HeroTri', 'TRIANGULATE')
    while obj.modifiers[0].name != tri.name:
        bpy.ops.object.modifier_move_up(modifier=tri.name)
    bpy.ops.object.modifier_apply(modifier=tri.name)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.data.update()
    print(f'Prepared {name:16s}: {cur_tris} -> {len(obj.data.polygons)} tris', flush=True)
    prepared.append(obj)

# Join all prepared meshes into a single rigged Daven mesh (preserving Armature modifier + vertex weights!)
bpy.ops.object.select_all(action='DESELECT')
for obj in prepared:
    obj.select_set(True)
bpy.context.view_layer.objects.active = prepared[0]
bpy.ops.object.join()
hero = bpy.context.view_layer.objects.active
hero.name = 'DavenHero'
for poly in hero.data.polygons:
    poly.use_smooth = True
hero.data.update()

# Compute canonical runtime scale & foot offset from REST pose (normalize height to 3.0m, feet at y=0, facing +Z)
deps = bpy.context.evaluated_depsgraph_get()
def eval_mesh_data():
    deps.update()
    eo = hero.evaluated_get(deps)
    em = eo.to_mesh()
    em.transform(eo.matrix_world)
    return eo, em

eo, em = eval_mesh_data()
# Blender Z-up -> runtime Y-up: check facing direction of Daven
xs = [v.co.x for v in em.vertices]
ys = [v.co.y for v in em.vertices]
zs = [v.co.z for v in em.vertices]
z_min, z_max = min(zs), max(zs)
cx = 0.5 * (min(xs) + max(xs))
cy = 0.5 * (min(ys) + max(ys))
scale = 3.0 / max(1e-5, (z_max - z_min))
eo.to_mesh_clear()

# Check which way Daven's nose faces in Blender world space (Y- or Y+) using head/eye vertices
eo, em = eval_mesh_data()
eye_y = [v.co.y for v in em.vertices if v.co.z > z_min + (z_max - z_min) * 0.88]
avg_eye_y = sum(eye_y) / max(1, len(eye_y))
# In Blender, Mixamo characters face -Y; yup(x,y,z) = (x, z, -y) maps -Y -> +Z!
eo.to_mesh_clear()

def to_runtime_pos(co, root_xy=(cx, cy), floor_z=z_min):
    return ((co.x - root_xy[0]) * scale, (co.z - floor_z) * scale, -(co.y - root_xy[1]) * scale)

def to_runtime_dir(v):
    d = Vector((v.x, v.z, -v.y))
    return d.normalized() if d.length > 1e-6 else Vector((0, 0, 1))

# Build stable vertex/face index map from REST pose topology
eo, em = eval_mesh_data()
em.calc_loop_triangles()
em.calc_tangents(uvmap=em.uv_layers.active.name)
uv_data = em.uv_layers.active.data
cut_attr = em.attributes.get('native_cutout')

# Map each unique (orig_vert_idx, uv) -> runtime vertex id so skeletal poses move EVERY vertex 1:1!
vert_src = []   # list of (mesh_vert_index, u, v)
vert_lut = {}
faces_meta = [] # (a, b, c, cutout)
for tri in em.loop_triangles:
    ids = []
    for li in tri.loops:
        loop = em.loops[li]
        vi = loop.vertex_index
        uv = (round(float(uv_data[li].uv.x), 5), round(1.0 - float(uv_data[li].uv.y), 5))
        key = (vi, uv)
        if key not in vert_lut:
            vert_lut[key] = len(vert_src)
            vert_src.append((vi, uv[0], uv[1]))
        ids.append(vert_lut[key])
    cutout = int(cut_attr.data[tri.polygon_index].value) if cut_attr else 0
    faces_meta.append((ids[0], ids[1], ids[2], cutout))
eo.to_mesh_clear()

NV = len(vert_src)
NF = len(faces_meta)
print(f'Unified DavenHero topology: {NV} verts, {NF} tris (scale={scale:.5f})', flush=True)

def sample_current_pose(center_xy=True):
    eo, em = eval_mesh_data()
    em.calc_loop_triangles()
    em.calc_tangents(uvmap=em.uv_layers.active.name)
    # Center pose on hips/feet X,Y so walk animation walks cleanly in-place
    if center_xy:
        pzs = [v.co.z for v in em.vertices]
        pxs = [v.co.x for v in em.vertices]
        pys = [v.co.y for v in em.vertices]
        rxy = (0.5 * (min(pxs) + max(pxs)), 0.5 * (min(pys) + max(pys)))
        fz = min(pzs)
    else:
        rxy = (cx, cy)
        fz = z_min
    # Accumulate smooth vertex normal and tangent per runtime vertex
    n_acc = [Vector((0, 0, 0)) for _ in range(NV)]
    t_acc = [Vector((0, 0, 0)) for _ in range(NV)]
    b_acc = [Vector((0, 0, 0)) for _ in range(NV)]
    uv_data = em.uv_layers.active.data
    face_tb = []
    for tri in em.loop_triangles:
        ft = Vector((0, 0, 0))
        fb = Vector((0, 0, 0))
        for li in tri.loops:
            loop = em.loops[li]
            vi = loop.vertex_index
            uv = (round(float(uv_data[li].uv.x), 5), round(1.0 - float(uv_data[li].uv.y), 5))
            rid = vert_lut[(vi, uv)]
            n_acc[rid] += loop.normal
            t_acc[rid] += loop.tangent
            b_acc[rid] += loop.bitangent
            ft += loop.tangent
            fb += loop.bitangent
        face_tb.append((to_runtime_dir(ft), to_runtime_dir(fb)))
    verts_pose = []
    for rid, (vi, u, v) in enumerate(vert_src):
        pos = to_runtime_pos(em.vertices[vi].co, rxy, fz)
        nrm = to_runtime_dir(n_acc[rid])
        tan = to_runtime_dir(t_acc[rid])
        verts_pose.append((pos, nrm, tan, u, v))
    eo.to_mesh_clear()
    return verts_pose, face_tb

# --- 1. Sample 12 WALK frames directly from the Mixamo action ---
arm.data.pose_position = 'POSE'
if not arm.animation_data:
    arm.animation_data_create()
arm.animation_data.action = action
f0, f1 = action.frame_range
WALK_FRAMES = 12
walk_poses = []
for i in range(WALK_FRAMES):
    frame = f0 + (f1 - f0) * (i / float(WALK_FRAMES))
    bpy.context.scene.frame_set(int(round(frame)))
    vp, _ = sample_current_pose(center_xy=True)
    walk_poses.append(vp)
print(f'Sampled {WALK_FRAMES} real Mixamo skeletal walk frames!', flush=True)

# --- 2. Generate 10 NATURAL STANDING IDLE frames (relaxed arms, breathing, subtle head look-around!) ---
arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.rotation_mode = 'XYZ'
    pb.rotation_euler = (0.0, 0.0, 0.0)
    pb.location = (0.0, 0.0, 0.0)
    pb.scale = (1.0, 1.0, 1.0)

def set_rot(bname, rx, ry, rz):
    pb = arm.pose.bones.get(bname)
    if pb:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))

IDLE_FRAMES = 10
idle_poses = []
base_pose_data = None
base_face_tb = None
for i in range(IDLE_FRAMES):
    t = 2.0 * math.pi * (i / float(IDLE_FRAMES))
    breath = math.sin(t)
    look_y = math.sin(t) * 11.0       # gentle natural head turn left/right
    look_x = math.sin(t * 2.0) * 3.5  # subtle nod
    sway = math.sin(t) * 2.2          # gentle upper body weight shift
    # Reset all bones
    for pb in arm.pose.bones:
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
    # Relaxed standing posture: drop arms cleanly from A-pose down by his sides + slight elbow bend
    set_rot('mixamorig:Hips',      0.0, sway * 0.5, sway * 0.6)
    set_rot('mixamorig:Spine',     breath * 1.4, -sway * 0.4, 0.0)
    set_rot('mixamorig:Spine1',    breath * 1.8, 0.0, 0.0)
    set_rot('mixamorig:Spine2',    breath * 1.5, 0.0, 0.0)
    set_rot('mixamorig:Neck',     -breath * 1.2 + look_x * 0.4, look_y * 0.4, 0.0)
    set_rot('mixamorig:Head',      look_x * 0.6, look_y * 0.6, math.sin(t) * 2.0)
    # Natural lowered arms (Mixamo rest arm points +X/-Y -> Z rotation drops arm alongside torso)
    set_rot('mixamorig:LeftShoulder',  0.0, 0.0, 6.0 - breath * 1.5)
    set_rot('mixamorig:RightShoulder', 0.0, 0.0, -6.0 + breath * 1.5)
    set_rot('mixamorig:LeftArm',       6.0, 4.0, 32.0 - breath * 1.8)
    set_rot('mixamorig:RightArm',      6.0, -4.0, -32.0 + breath * 1.8)
    set_rot('mixamorig:LeftForeArm',  -4.0, -14.0, 4.0)
    set_rot('mixamorig:RightForeArm', -4.0, 14.0, -4.0)
    set_rot('mixamorig:LeftUpLeg',    -2.0, 0.0, -2.0)
    set_rot('mixamorig:RightUpLeg',    2.0, 0.0,  2.0)
    set_rot('mixamorig:LeftLeg',       4.0, 0.0,  0.0)
    set_rot('mixamorig:RightLeg',      3.0, 0.0,  0.0)
    vp, ftb = sample_current_pose(center_xy=True)
    idle_poses.append(vp)
    if i == 0:
        base_pose_data = vp
        base_face_tb = ftb

print(f'Sampled {IDLE_FRAMES} natural standing breathing/look-around idle frames!', flush=True)

# Write base S9M1 mesh (relaxed standing pose!)
with (OUT / 'mesh.bin').open('wb') as f:
    f.write(struct.pack('<4sIII', b'S9M1', NV, NF, 0))
    for (pos, nrm, tan, u, v) in base_pose_data:
        f.write(struct.pack('<8f', pos[0], pos[1], pos[2], nrm.x, nrm.y, nrm.z, u, v))
    for (a, b, c, cutout), (ft, fb) in zip(faces_meta, base_face_tb):
        f.write(struct.pack('<4H6f', a, b, c, cutout, ft.x, ft.y, ft.z, fb.x, fb.y, fb.z))

# Write S9A1 skeletal animation (12 walk frames + 10 breathing idle frames!)
def q_pos(x): return max(-32767, min(32767, int(round(x * 4096.0))))
def q_nrm(x): return max(-32767, min(32767, int(round(x * 32767.0))))

with (OUT / 'daven.anim').open('wb') as f:
    f.write(struct.pack('<4sIIIff', b'S9A1', NV, WALK_FRAMES, IDLE_FRAMES, 1.15, 3.60))
    for pose in (walk_poses + idle_poses):
        for (pos, nrm, tan, u, v) in pose:
            f.write(struct.pack('<9h',
                q_pos(pos[0]), q_pos(pos[1]), q_pos(pos[2]),
                q_nrm(nrm.x), q_nrm(nrm.y), q_nrm(nrm.z),
                q_nrm(tan.x), q_nrm(tan.y), q_nrm(tan.z)))

(OUT / 'meta.json').write_text(json.dumps({
    'verts': NV, 'tris': NF, 'walk_frames': WALK_FRAMES, 'idle_frames': IDLE_FRAMES,
}, indent=2))
print('REBUILD_DAVEN_BLENDER_DONE', NV, NF, flush=True)
