"""Blender 4.3+: inspect without editing originals; export UV-preserving LODs.
Run with blender --background --python blender_pipeline.py -- SOURCE OUTPUT.
"""
import bpy, json, sys, struct, math, argparse, os
from pathlib import Path
from mathutils import Vector

p=argparse.ArgumentParser()
p.add_argument('source'); p.add_argument('output')
p.add_argument('--inspect-only',action='store_true')
p.add_argument('--atlas-only',action='store_true',help='Regenerate deterministic UV/model/atlas recipes, retaining existing normal bakes')
p.add_argument('--targets',default='6000,12000,30000')
p.add_argument('--solid-remesh',type=float,default=0,help='Repair a fragmented high-poly model into a coherent silhouette before reduction')
p.add_argument('--color-only',action='store_true',help='Rebake base color onto existing S9M LODs without changing geometry or normals')
p.add_argument('--weld-lod',type=float,default=0,help='Weld coincident FBX export seams in the reduction copy, retaining per-corner UVs')
p.add_argument('--alpha-cards',action='store_true',help='Retain opacity masks and mark cutout triangles for the native punch-through pass')
p.add_argument('--preserve-head',action='store_true',help='Protect face and hand geometry while reducing clothing and hair')
p.add_argument('--partition-materials',action='store_true',help='Reduce disconnected character surfaces independently so skin cannot collapse away')
p.add_argument('--bake-cage',type=float,default=.12)
p.add_argument('--bake-distance',type=float,default=.3)
p.add_argument('--reunwrap',action='store_true',help='Create a clean nonoverlapping UV layout rather than retaining source UVs')
p.add_argument('--bake-size',type=int,default=512,choices=(256,512,1024,2048))
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
src=Path(a.source).resolve(); out=Path(a.output).resolve(); out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
ext=src.suffix.lower()
if ext in ('.glb','.gltf'): bpy.ops.import_scene.gltf(filepath=str(src))
elif ext=='.fbx': bpy.ops.import_scene.fbx(filepath=str(src))
elif ext=='.obj': bpy.ops.wm.obj_import(filepath=str(src))
elif ext=='.blend': bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
elif ext=='.stl': bpy.ops.wm.stl_import(filepath=str(src))
else: raise ValueError('Unsupported model: '+str(src))
if not a.inspect_only:
    # Recover accompanying textures that FBX exporters left disconnected.
    search=src.parent
    if 'newmodels' in src.parts:
        search=Path(*src.parts[:src.parts.index('newmodels')+2])
    elif 'imports' in src.parts:
        while search.parent.name not in ('user','imports') and search.parent!=search:search=search.parent
    texture_paths=[]
    for folder,dirs,files in os.walk(search):
        dirs[:]=[d for d in dirs if d not in ('Library','Packages','.git')]
        texture_paths.extend(Path(folder)/f for f in files if Path(f).suffix.lower() in ('.png','.jpeg','.jpg','.tga'))
    for im in list(bpy.data.images):
        if im.filepath and not im.packed_file and not Path(bpy.path.abspath(im.filepath)).exists():
            matches=[f for f in texture_paths if f.name.lower()==Path(im.filepath.replace('\\','/')).name.lower()]
            if matches:im.filepath=str(matches[0]);im.reload()
    for mat in bpy.data.materials:
        if not mat.use_nodes:mat.use_nodes=True
        nodes=mat.node_tree.nodes;links=mat.node_tree.links
        bsdf=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
        if not bsdf:continue
        token=mat.name.removeprefix('Mat_');token='Legs' if token=='Body1' else token
        is_lythos='lythos' in str(src).lower()
        for role,socket in [('Albedo','Base Color'),('Normal','Normal'),('Metallic','Metallic'),('Roughness','Roughness'),('Emission','Emission Color')]:
            if bsdf.inputs[socket].is_linked:continue
            pattern=('Lythos_'+token+'_'+('BaseColor' if role=='Albedo' else 'Emissive' if role=='Emission' else role)+'.') if is_lythos else 'Texture_'+token+'_'+role+'.'
            matches=[f for f in texture_paths if f.name.startswith(pattern)]
            if not matches:continue
            matches.sort();im=bpy.data.images.load(str(matches[0]),check_existing=True)
            atlas_info=None
            if is_lythos:
                manifest=Path(__file__).resolve().parent/'build/udim_sources/manifest.json'
                if manifest.exists():
                    atlas_info=json.loads(manifest.read_text())[token+'_'+('BaseColor' if role=='Albedo' else 'Emissive' if role=='Emission' else role)]
                    im=bpy.data.images.load(atlas_info['file'],check_existing=True)
            im.colorspace_settings.name='sRGB' if role in ('Albedo','Emission') else 'Non-Color'
            texnode=nodes.new('ShaderNodeTexImage');texnode.image=im
            if atlas_info:
                coord=nodes.new('ShaderNodeTexCoord');mapping=nodes.new('ShaderNodeMapping')
                mapping.inputs['Scale'].default_value=(1/atlas_info['cols'],1/atlas_info['rows'],1)
                mapping.inputs['Location'].default_value=(-atlas_info['u']/atlas_info['cols'],-atlas_info['v']/atlas_info['rows'],0)
                links.new(coord.outputs['UV'],mapping.inputs['Vector']);links.new(mapping.outputs['Vector'],texnode.inputs['Vector'])
            if role=='Normal':
                nm=nodes.new('ShaderNodeNormalMap');links.new(texnode.outputs['Color'],nm.inputs['Color']);links.new(nm.outputs['Normal'],bsdf.inputs[socket])
            else:links.new(texnode.outputs['Color'],bsdf.inputs[socket])
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
report={'source':str(src),'meshes':[], 'materials':[], 'images':[],
        'armatures':[], 'animations':[], 'notes':[]}
for o in meshes:
    o.data.calc_loop_triangles()
    corners=[o.matrix_world@Vector(v) for v in o.bound_box]
    report['meshes'].append({'name':o.name,'vertices':len(o.data.vertices),
       'polygons':len(o.data.polygons),'triangles':len(o.data.loop_triangles),
       'uv_layers':len(o.data.uv_layers),'vertex_groups':len(o.vertex_groups),
       'modifiers':[m.type for m in o.modifiers],
       'world_bounds':[[min(v[k] for v in corners),max(v[k] for v in corners)] for k in range(3)]})
for o in bpy.context.scene.objects:
    if o.type=='ARMATURE': report['armatures'].append({'name':o.name,'bones':len(o.data.bones)})
for act in bpy.data.actions:
    report['animations'].append({'name':act.name,'frames':list(act.frame_range)})
for im in bpy.data.images:
    if im.size[0]: report['images'].append({'name':im.name,'size':list(im.size),'path':im.filepath,'color_space':im.colorspace_settings.name})
roles={}
def image_input(socket,seen=None):
    seen=set() if seen is None else seen
    if not socket or not socket.is_linked:return None
    node=socket.links[0].from_node
    if node.as_pointer() in seen:return None
    seen.add(node.as_pointer())
    if node.type=='TEX_IMAGE':return node.image
    for s in node.inputs:
        found=image_input(s,seen)
        if found:return found
    return None
for m in bpy.data.materials:
    maps={}
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED':
                for label,sock in [('diffuse','Base Color'),('normal','Normal'),('roughness','Roughness'),('metallic','Metallic'),('specular','Specular IOR Level'),('emissive','Emission Color')]:
                    im=image_input(n.inputs.get(sock))
                    if im:maps[label]=im.name; roles.setdefault(label,im)
            if n.type=='GROUP' and 'glTF' in n.node_tree.name:
                im=image_input(n.inputs.get('Occlusion'))
                if im:maps['ao']=im.name;roles.setdefault('ao',im)
    report['materials'].append({'name':m.name,'maps':maps})
report['totals']={k:sum(m[k] for m in report['meshes']) for k in ('vertices','polygons','triangles')}
report['material_count']=len(report['materials'])
report['original_texture_bytes_rgba8']=sum(im['size'][0]*im['size'][1]*4 for im in report['images'])
if not a.color_only:(out/'assessment.json').write_text(json.dumps(report,indent=2))
print('SECTOR9_ASSESSMENT '+json.dumps({k:report[k] for k in ('totals','material_count','armatures','animations')}),flush=True)
if a.inspect_only:sys.exit(0)
if not meshes:raise ValueError('No meshes in model')
# Evaluate modifiers at the current/rest pose, then join. Sources remain on disk untouched.
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
    # Mesh joins match UVs by name; normalize each original render UV first.
    if o.data.uv_layers:
        active=next((u for u in o.data.uv_layers if u.active_render),o.data.uv_layers.active)
        for uv in list(o.data.uv_layers):
            if uv!=active:o.data.uv_layers.remove(uv)
        active.name='UVMap'
    o.select_set(True)
bpy.context.view_layer.objects.active=meshes[0]
bpy.ops.object.convert(target='MESH'); bpy.ops.object.join()
high=bpy.context.object
bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
# Runtime coordinates are Y-up. Put the subject on the display plinth at height 3.
coords=[high.matrix_world@v.co for v in high.data.vertices]
mn=Vector(tuple(min(v[i] for v in coords) for i in range(3)))
mx=Vector(tuple(max(v[i] for v in coords) for i in range(3)))
scale=3.0/max(mx.z-mn.z,0.001); center=(mn+mx)*0.5
for v,w in zip(high.data.vertices,coords):v.co=((w.x-center.x)*scale,(w.y-center.y)*scale,(w.z-mn.z)*scale)
high.matrix_world.identity()
def geometry_material_audit(obj,phase):
    counts={}
    for p in obj.data.polygons:
        name=obj.data.materials[p.material_index].name if obj.data.materials[p.material_index] else 'NONE'
        counts[name]=counts.get(name,0)+1
    (out/('audit-'+phase+'.json')).write_text(json.dumps(counts,indent=2))
geometry_material_audit(high,'joined')
material_slots=[m for m in high.data.materials if m]
single=len(material_slots)==1 and len(high.data.uv_layers)>0 and 'diffuse' in roles

def export_image(im,name):
    dup=im.copy();dup.scale(512,512);dup.filepath_raw=str(out/(name+'.png'));dup.file_format='PNG';dup.save();bpy.data.images.remove(dup)

if single:
    for role,im in roles.items():export_image(im,role)
    report['conversion']='UV-preserving decimation; existing tangent normal map retained. No invented animation.'
else:
    report['notes'].append('Multiple materials/no usable atlas: bake base color and tangent normal from evaluated high-poly to each low-poly atlas (Cycles CPU).')

def bake_atlas(low,idx,reunwrap=True,only_normal=False):
    # Actual selected-to-active normal baking, including geometric detail and linked normal nodes.
    bpy.ops.object.select_all(action='DESELECT');low.select_set(True);bpy.context.view_layer.objects.active=low
    had_uv=bool(low.data.uv_layers)
    if not had_uv:low.data.uv_layers.new(name='UVMap')
    if reunwrap:
        if had_uv:
            # Preserve source layouts inside material cells instead of shrinking thousands
            # of tiny triangle islands with a large packing margin.
            groups={};slots={};bounds={};sources={};uv=low.data.uv_layers.active.data
            for i,m in enumerate(low.data.materials):
                bs=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if m and m.use_nodes else None
                image=image_input(bs.inputs.get('Base Color')) if bs else None
                key=image.name if image else m.name if m else str(i)
                slots[i]=groups.setdefault(key,len(groups))
                if image:
                    filepath=Path(bpy.path.abspath(image.filepath)) if image.filepath else None
                    if not filepath or not filepath.is_file():
                        filepath=out/f'atlas-source-{slots[i]}.png';dup=image.copy();dup.filepath_raw=str(filepath);dup.file_format='PNG';dup.save();bpy.data.images.remove(dup)
                    sources[slots[i]]={'source':str(filepath)}
                else:sources[slots[i]]={'color':list(bs.inputs['Base Color'].default_value[:3]) if bs else [.3,.35,.4]}
                if a.alpha_cards and bs and bs.inputs['Alpha'].is_linked:
                    link=bs.inputs['Alpha'].links[0];alpha=image_input(bs.inputs['Alpha'])
                    if alpha:
                        ap=out/f'opacity-source-{slots[i]}.png';dup=alpha.copy();dup.filepath_raw=str(ap);dup.file_format='PNG';dup.save();bpy.data.images.remove(dup)
                        sources[slots[i]].update(alpha_source=str(ap),alpha_channel='A' if link.from_socket.name=='Alpha' else 'R')
            cols=math.ceil(math.sqrt(len(groups)));rows=math.ceil(len(groups)/cols)
            for poly in low.data.polygons:
                group=slots[poly.material_index]
                bounds.setdefault(group,[1e9,1e9,-1e9,-1e9])
                bb=bounds[group]
                for li in poly.loop_indices:
                    u,v=uv[li].uv;bb[0]=min(bb[0],u);bb[1]=min(bb[1],v);bb[2]=max(bb[2],u);bb[3]=max(bb[3],v)
            for poly in low.data.polygons:
                group=slots[poly.material_index];bb=bounds[group]
                u0=math.floor(bb[0]+1e-4);v0=math.floor(bb[1]+1e-4);uw=max(1,math.ceil(bb[2]-1e-4)-u0);vh=max(1,math.ceil(bb[3]-1e-4)-v0)
                for li in poly.loop_indices:
                    u,v=uv[li].uv;uv[li].uv=((group%cols+.015+.97*(u-u0)/uw)/cols,(group//cols+.015+.97*(v-v0)/vh)/rows)
            for i,m in enumerate(low.data.materials):
                if m:sources[slots[i]].setdefault('materials',[]).append(m.name)
            recipe={'cols':cols,'rows':rows,'margin':.015,'cells':dict((str(k),v) for k,v in sources.items())}
            (out/f'atlas-lod{idx}.json').write_text(json.dumps(recipe,indent=2))
        else:
            bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.smart_project(island_margin=0.002,area_weight=0.5);bpy.ops.object.mode_set(mode='OBJECT')
    if a.atlas_only:return
    bpy.context.scene.render.engine='CYCLES';bpy.context.scene.cycles.device='CPU';bpy.context.scene.cycles.samples=8
    bpy.context.scene.render.bake.use_selected_to_active=True
    bpy.context.scene.render.bake.cage_extrusion=a.bake_cage
    bpy.context.scene.render.bake.max_ray_distance=a.bake_distance
    bpy.context.scene.render.bake.margin=8
    mat=bpy.data.materials.new('Sector9 bake target');mat.use_nodes=True
    low.data.materials.clear();low.data.materials.append(mat)
    for poly in low.data.polygons:poly.material_index=0
    node=mat.node_tree.nodes.new('ShaderNodeTexImage');mat.node_tree.nodes.active=node
    passes=[('normal','NORMAL')] if only_normal else [('diffuse','EMIT'),('normal','NORMAL')]
    if a.color_only:passes=[('diffuse','EMIT')]
    for role,kind in passes:
        im=bpy.data.images.new(role+str(idx),width=a.bake_size,height=a.bake_size,alpha=False)
        im.colorspace_settings.name='Non-Color' if role=='normal' else 'sRGB';node.image=im
        bpy.ops.object.select_all(action='DESELECT');high.select_set(True);low.select_set(True);bpy.context.view_layer.objects.active=low
        # Base color is independent of metallic response. A DIFFUSE bake of a
        # fully metallic source returns black; temporarily emit its Base Color.
        restore=[]
        if kind=='EMIT':
            for source_mat in set(high.data.materials):
                if not source_mat or not source_mat.use_nodes:continue
                nodes=source_mat.node_tree.nodes;links=source_mat.node_tree.links
                bs=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
                output=next((n for n in nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
                if not bs or not output:continue
                previous=[link.from_socket for link in output.inputs['Surface'].links]
                emission=nodes.new('ShaderNodeEmission');color=bs.inputs['Base Color']
                emission.inputs['Color'].default_value=color.default_value
                if color.is_linked:links.new(color.links[0].from_socket,emission.inputs['Color'])
                links.new(emission.outputs[0],output.inputs['Surface']);restore.append((source_mat,output,previous,emission))
        try:bpy.ops.object.bake(type=kind)
        finally:
            for source_mat,output,previous,emission in restore:
                source_mat.node_tree.nodes.remove(emission)
                for socket in previous:source_mat.node_tree.links.new(socket,output.inputs['Surface'])
        im.filepath_raw=str(out/(role+f'-lod{idx}.png'));im.file_format='PNG';im.save()

def yup(v):return (v.x,v.z,-v.y)

if a.color_only:
    existing=sorted(out.glob('lod*.s9m'))
    if not existing:raise ValueError('Color-only bake requires existing native LODs')
    for idx,path in enumerate(existing):
        raw=path.read_bytes();nv,nf=struct.unpack_from('<II',raw,4)
        vertices=[struct.unpack_from('<8f',raw,16+i*32) for i in range(nv)]
        faces=[struct.unpack_from('<3H',raw,16+nv*32+i*32) for i in range(nf)]
        data=bpy.data.meshes.new('Existing native LOD');data.from_pydata([(v[0],-v[2],v[1]) for v in vertices],[],faces);data.update()
        low=bpy.data.objects.new('Color transfer target',data);bpy.context.collection.objects.link(low)
        uv=data.uv_layers.new(name='UVMap')
        for poly in data.polygons:
            for li in poly.loop_indices:
                v=vertices[data.loops[li].vertex_index];uv.data[li].uv=(v[6],1-v[7])
        bake_atlas(low,idx,reunwrap=False);bpy.data.objects.remove(low,do_unlink=True)
    print('SECTOR9_COLOR_REBAKE_COMPLETE',flush=True);sys.exit(0)

targets=sorted(set(min(int(t),report['totals']['triangles']) for t in a.targets.split(',')))
seed=high;seed_triangles=report['totals']['triangles']
if a.weld_lod:
    import bmesh
    seed=high.copy();seed.data=high.data.copy();bpy.context.collection.objects.link(seed)
    bm=bmesh.new();bm.from_mesh(seed.data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=a.weld_lod);bm.to_mesh(seed.data);bm.free()
    seed.data.calc_loop_triangles();seed_triangles=len(seed.data.loop_triangles);report['lod_weld']=a.weld_lod
    # Collapsed export triangles have no silhouette or shading contribution.
    bm=bmesh.new();bm.from_mesh(seed.data);bmesh.ops.dissolve_degenerate(bm,dist=1e-6,edges=list(bm.edges));bm.to_mesh(seed.data);bm.free()
    seed.data.calc_loop_triangles();seed_triangles=len(seed.data.loop_triangles)
if a.solid_remesh:
    seed=high.copy();seed.data=high.data.copy();bpy.context.collection.objects.link(seed)
    bpy.ops.object.select_all(action='DESELECT');seed.select_set(True);bpy.context.view_layer.objects.active=seed
    seed.data.remesh_voxel_size=a.solid_remesh
    if hasattr(seed.data,'use_remesh_preserve_volume'):seed.data.use_remesh_preserve_volume=True
    bpy.ops.object.voxel_remesh()
    for layer in list(seed.data.uv_layers):seed.data.uv_layers.remove(layer)
    seed.data.calc_loop_triangles();seed_triangles=len(seed.data.loop_triangles)
    single=False;report['structural_repair']={'voxel_size':a.solid_remesh,'seed_triangles':seed_triangles,'source_preserved':True}
    print('SECTOR9_SOLID_SEED '+str(seed_triangles),flush=True)
lods=[]
geometry_material_audit(seed,'seed')
def partitioned_low(target):
    parts=[];groups={}
    for poly in seed.data.polygons:groups.setdefault(poly.material_index,[]).append(poly)
    fractions={};remainder=[]
    for index,polys in groups.items():
        name=seed.data.materials[index].name.lower()
        fraction=.23 if 'skinhead' in name or 'skin_head' in name else .105 if 'hair' in name else .07 if 'skin_arm' in name else .03 if 'skin_leg' in name else .025 if 'skin_body' in name else .012 if 'eye' in name else .008 if 'teeth' in name or 'tongue' in name or 'nail' in name else 0
        if 'cornea' in name:continue
        if fraction:fractions[index]=fraction
        else:remainder.append(index)
    remaining=max(.1,1-sum(fractions.values()));scores={i:math.sqrt(sum(len(p.vertices)-2 for p in groups[i])) for i in remainder};total=sum(scores.values()) or 1
    fractions.update({i:remaining*scores[i]/total for i in remainder})
    for index,fraction in fractions.items():
        polys=groups[index];lookup={};positions=[];faces=[];coords=[]
        for poly in polys:
            face=[]
            for li in poly.loop_indices:
                vi=seed.data.loops[li].vertex_index
                if vi not in lookup:lookup[vi]=len(positions);positions.append(tuple(seed.data.vertices[vi].co))
                face.append(lookup[vi]);coords.append(tuple(seed.data.uv_layers.active.data[li].uv))
            faces.append(face)
        data=bpy.data.meshes.new('Independent surface');data.from_pydata(positions,[],faces);data.materials.append(seed.data.materials[index]);uv=data.uv_layers.new(name='UVMap')
        for li,coord in enumerate(coords):uv.data[li].uv=coord
        obj=bpy.data.objects.new('Protected '+seed.data.materials[index].name,data);bpy.context.collection.objects.link(obj)
        bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
        count=sum(len(face)-2 for face in faces);mod=obj.modifiers.new('Per-surface budget','DECIMATE');mod.ratio=min(1,max(8,target*fraction)/max(1,count));mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name);parts.append(obj)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in parts:obj.select_set(True)
    bpy.context.view_layer.objects.active=parts[0];bpy.ops.object.join();return bpy.context.object
for idx,target in enumerate(targets):
    if a.partition_materials:low=partitioned_low(target)
    else:low=seed.copy();low.data=seed.data.copy();bpy.context.collection.objects.link(low)
    bpy.ops.object.select_all(action='DESELECT');low.select_set(True);bpy.context.view_layer.objects.active=low
    dec=low.modifiers.new('Silhouette LOD','DECIMATE');dec.ratio=1 if a.partition_materials else min(1.0,target/max(seed_triangles,1));dec.use_collapse_triangulate=True
    if a.preserve_head and not a.partition_materials:
        group=low.vertex_groups.new(name='Preserve face and hands')
        weights=[1.0]*len(low.data.vertices)
        for poly in low.data.polygons:
            name=low.data.materials[poly.material_index].name.lower()
            weight=.035 if any(k in name for k in ('skin_head','skinhead','eye','teeth')) else .35 if 'skin_arm' in name else 1.0
            for vi in poly.vertices:weights[vi]=min(weights[vi],weight)
        for i,weight in enumerate(weights):group.add([i],weight,'REPLACE')
        dec.vertex_group=group.name;dec.vertex_group_factor=1.0
    bpy.ops.object.modifier_apply(modifier=dec.name)
    triangulate=low.modifiers.new('Native triangle topology','TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=triangulate.name)
    material_counts={}
    for poly in low.data.polygons:
        key=low.data.materials[poly.material_index].name if low.data.materials[poly.material_index] else 'NONE'
        info=material_counts.setdefault(key,{'faces':0,'head_faces':0});info['faces']+=1
        if sum(low.data.vertices[i].co.z for i in poly.vertices)/len(poly.vertices)>2.4:info['head_faces']+=1
    (out/f'materials-lod{idx}.json').write_text(json.dumps(material_counts,indent=2))
    if a.alpha_cards:
        flags=low.data.attributes.new(name='native_cutout',type='INT',domain='FACE')
        for poly in low.data.polygons:
            m=low.data.materials[poly.material_index] if poly.material_index<len(low.data.materials) else None
            bs=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if m and m.use_nodes else None
            flags.data[poly.index].value=int(bool(bs and bs.inputs['Alpha'].is_linked))
    if a.reunwrap:
        for layer in list(low.data.uv_layers):low.data.uv_layers.remove(layer)
    if low.data.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for poly in low.data.polygons:poly.use_smooth=True
    low.data.update()
    if not single:bake_atlas(low,idx)
    else:bake_atlas(low,idx,reunwrap=False,only_normal=True)
    data=low.data;data.calc_loop_triangles();data.calc_tangents(uvmap=data.uv_layers.active.name)
    verts=[];faces=[];lookup={}
    uv=data.uv_layers.active.data
    for tri in data.loop_triangles:
        ids=[];ts=Vector((0,0,0));bs=Vector((0,0,0))
        for li in tri.loops:
            loop=data.loops[li];v=data.vertices[loop.vertex_index]
            pos=yup(v.co);norm=yup(loop.normal);tex=(uv[li].uv.x,1.0-uv[li].uv.y)
            key=tuple(round(float(n),7) for n in (*pos,*norm,*tex))
            if key not in lookup:lookup[key]=len(verts);verts.append((*pos,*norm,*tex))
            ids.append(lookup[key]);ts+=loop.tangent;bs+=loop.bitangent
        flags=data.attributes.get('native_cutout')
        cutout=flags.data[tri.polygon_index].value if flags else 0
        ts.normalize();bs.normalize();faces.append((*ids,cutout,*yup(ts),*yup(bs)))
    if len(verts)>65535:raise ValueError('LOD exceeds uint16 vertex index range; reduce target')
    fn=out/f'lod{idx}.s9m'
    with fn.open('wb') as f:
        f.write(struct.pack('<4sIII',b'S9M1',len(verts),len(faces),0))
        for v in verts:f.write(struct.pack('<8f',*v))
        for face in faces:f.write(struct.pack('<4H6f',*face))
    lods.append({'file':fn.name,'triangles':len(faces),'vertices':len(verts),'ram_bytes':fn.stat().st_size})
    bpy.data.objects.remove(low,do_unlink=True)
report['lods']=lods;report['textures_shared_across_lods']=False
report['conversion']='Selected-to-active high-to-low tangent normal baking for each LOD; '+('original UVs and base color retained' if single else 'new nonoverlapping base-color/normal atlas')
report['pipeline_version']=2
report['native_cutout']=a.alpha_cards
report['head_protected']=a.preserve_head
(out/'assessment.json').write_text(json.dumps(report,indent=2))
print('SECTOR9_EXPORTED '+json.dumps(lods),flush=True)
