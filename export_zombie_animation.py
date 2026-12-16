"""Bake the supplied 121-bone walking/attack clips onto a shared native mesh.
This is real skeletal deformation sampled into compact vertex poses, not a
rigid bobbing prop. Originals and the 6K inspection mesh remain unchanged.
"""
import bpy,sys,struct,json,math
from pathlib import Path
from mathutils import Vector,Matrix,kdtree
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'build/cdroot/encounter';OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(ROOT/'assets/rig/zombie-base.fbx'),use_image_search=False)
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
source=[o for o in bpy.context.scene.objects if o.type=='MESH'];bones=list(rig.pose.bones);bone_names=[b.name for b in bones];indices={n:i for i,n in enumerate(bone_names)}
bpy.context.scene.frame_set(0);bpy.context.view_layer.update()
bind=[(rig.matrix_world@b.matrix).copy() for b in bones];inverses=[m.inverted() for m in bind]
points=[];weights=[]
deps=bpy.context.evaluated_depsgraph_get()
for obj in source:
    ev=obj.evaluated_get(deps);data=ev.to_mesh()
    for i,v in enumerate(data.vertices):
        points.append(obj.matrix_world@v.co)
        groups=[]
        if i<len(obj.data.vertices):
            for g in obj.data.vertices[i].groups:
                name=obj.vertex_groups[g.group].name
                if name in indices:groups.append((indices[name],g.weight))
        if not groups:
            groups=[(indices.get(obj.parent_bone,0),1)]
        groups=sorted(groups,key=lambda x:-x[1])[:4];total=sum(w for b,w in groups) or 1
        weights.append([(b,w/total) for b,w in groups])
    ev.to_mesh_clear()
mn=Vector(tuple(min(p[i] for p in points) for i in range(3)));mx=Vector(tuple(max(p[i] for p in points) for i in range(3)))
center=(mn+mx)*.5;scale=3/(mx.z-mn.z)
def to_runtime(p):return Vector(((p.x-center.x)*scale,(p.z-mn.z)*scale,-(p.y-center.y)*scale))
def to_source(p):return Vector((p.x/scale+center.x,-p.z/scale+center.y,p.y/scale+mn.z))
def dir_source(v):return Vector((v.x,-v.z,v.y))
def dir_runtime(v):return Vector((v.x,v.z,-v.y))
tree=kdtree.KDTree(len(points))
for i,p in enumerate(points):tree.insert(to_runtime(p),i)
tree.balance()
doom3_zombie = ROOT/'build/doom3-assets/zombie/mesh.bin'
raw = doom3_zombie.read_bytes() if doom3_zombie.exists() else (ROOT/'build/zombie/lod0.s9m').read_bytes()
nv,nf=struct.unpack_from('<II',raw,4)
old=[struct.unpack_from('<8f',raw,16+i*32) for i in range(nv)]
faces=[struct.unpack_from('<4H6f',raw,16+nv*32+i*32)[:3] for i in range(nf)]
data=bpy.data.meshes.new('Encounter zombie');data.from_pydata([v[:3] for v in old],[],faces);data.update()
obj=bpy.data.objects.new('Encounter zombie',data);bpy.context.collection.objects.link(obj)
uv=data.uv_layers.new(name='UVMap')
for poly in data.polygons:
    poly.use_smooth=True
    for li in poly.loop_indices:
        vertex=data.loops[li].vertex_index;uv.data[li].uv=(old[vertex][6],1-old[vertex][7])
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
if not doom3_zombie.exists():
    mod=obj.modifiers.new('Encounter LOD','DECIMATE');mod.ratio=.5;mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name)
data=obj.data;data.calc_loop_triangles();data.calc_tangents(uvmap='UVMap')
vertices=[];triangles=[];tangents=[];vertex_weights=[];neighbors=[];lut={}
for tri in data.loop_triangles:
    ids=[];t=Vector((0,0,0));b=Vector((0,0,0))
    for li in tri.loops:
        loop=data.loops[li];p=data.vertices[loop.vertex_index].co;n=loop.normal;u,v=data.uv_layers.active.data[li].uv
        key=tuple(round(float(x),7) for x in (*p,*n,u,1-v))
        if key not in lut:
            lut[key]=len(vertices);vertices.append(key);tangents.append(loop.tangent.copy())
            nearest=tree.find(p)[1];vertex_weights.append(weights[nearest])
            near=tree.find_n(p,4);factors=[1/max(x[2]*x[2],1e-7) for x in near];total=sum(factors)
            neighbors.append([(item[1],factor/total) for item,factor in zip(near,factors)])
        ids.append(lut[key]);t+=loop.tangent;b+=loop.bitangent
    t.normalize();b.normalize();triangles.append((*ids,0,*t,*b))
with (OUT/'zombie.bin').open('wb') as f:
    f.write(struct.pack('<4sIII',b'S9M1',len(vertices),len(triangles),0))
    for v in vertices:f.write(struct.pack('<8f',*v))
    for t in triangles:f.write(struct.pack('<4H6f',*t))
old_rigs=set(o.as_pointer() for o in bpy.context.scene.objects if o.type=='ARMATURE')
clips=[];pose_arrays=[];hip=indices['Character1_Hips'];hip_bind=bind[hip].translation.copy()
for clip,frames in [('walk',12),('attack',10)]:
    bpy.ops.import_scene.fbx(filepath=str(ROOT/f'assets/rig/zombie-{clip}.fbx'),use_image_search=False)
    imported=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE' and o.as_pointer() not in old_rigs)
    old_rigs.add(imported.as_pointer());action=imported.animation_data.action;rig.animation_data.action=action
    start,end=action.frame_range;fps=bpy.context.scene.render.fps/bpy.context.scene.render.fps_base
    duration=(end-start)/fps;clip_data=bytearray();max_displacement=0
    for frame in range(frames):
        at=start+(end-start)*(frame/(frames if clip=='walk' else frames-1))
        bpy.context.scene.frame_set(int(at),subframe=at-int(at));bpy.context.view_layer.update()
        current=[(rig.matrix_world@rig.pose.bones[n].matrix).copy() for n in bone_names]
        delta=[m@inv for m,inv in zip(current,inverses)]
        root_motion=current[hip].translation-hip_bind;root_motion.z=0
        evaluated_points=[];deps=bpy.context.evaluated_depsgraph_get()
        for source_object in source:
            evaluated=source_object.evaluated_get(deps);deformed=evaluated.to_mesh()
            evaluated_points.extend(source_object.matrix_world@v.co for v in deformed.vertices);evaluated.to_mesh_clear()
        if len(evaluated_points)!=len(points):raise ValueError('Animation changed vertex topology')
        frame_values=[]
        for i,v in enumerate(vertices):
            p=to_source(Vector(v[:3]));n=dir_source(Vector(v[3:6]));tan=dir_source(tangents[i]);pp=Vector((0,0,0));nn=Vector((0,0,0));tt=Vector((0,0,0))
            for bone,weight in vertex_weights[i]:
                matrix=delta[bone];pp+=(matrix@p)*weight;nn+=(matrix.to_3x3()@n)*weight;tt+=(matrix.to_3x3()@tan)*weight
            # Transfer actual Blender-evaluated skin displacement. This respects
            # inverse bind poses and bone-parented armor instead of assuming the
            # base FBX's pose is identical to its skeleton rest matrices.
            displacement=Vector((0,0,0))
            for source_index,weight in neighbors[i]:displacement+=(evaluated_points[source_index]-points[source_index]-root_motion)*weight
            pp=Vector(v[:3])+dir_runtime(displacement)*scale;nn=dir_runtime(nn).normalized();tt=dir_runtime(tt).normalized()
            max_displacement=max(max_displacement,(pp-Vector(v[:3])).length)
            frame_values.append((pp,nn,tt))
        floor=min(p.y for p,n,t in frame_values)
        for pp,nn,tt in frame_values:
            pp.y-=floor
            values=[round(x*4096) for x in pp]+[round(max(-1,min(1,x))*32767) for x in nn]+[round(max(-1,min(1,x))*32767) for x in tt]
            if any(abs(x)>32767 for x in values):raise ValueError('Animation escaped native position bounds')
            clip_data.extend(struct.pack('<9h',*values))
    if max_displacement>5:raise ValueError('Retargeted animation has implausible deformation')
    pose_arrays.append(clip_data);clips.append({'name':clip,'frames':frames,'duration':duration,'max_vertex_displacement':max_displacement})
with (OUT/'zombie.anim').open('wb') as f:
    f.write(struct.pack('<4sIIIff',b'S9A1',len(vertices),clips[0]['frames'],clips[1]['frames'],clips[0]['duration'],clips[1]['duration']))
    for data in pose_arrays:f.write(data)
report={'rig_bones':len(bones),'vertices':len(vertices),'triangles':len(triangles),'clips':clips,'animation_bytes':(OUT/'zombie.anim').stat().st_size,'shared_by_all_enemies':True,'source':'User-provided Zombie Monster skeletal FBX clips'}
(ROOT/'build/zombie-animation.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
