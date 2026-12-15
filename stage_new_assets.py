"""Restore materials and assemble room copies in Blender, without editing downloads."""
import bpy,sys,math,json,re
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'assets/newmodels';OUT=ROOT/'assets/staged';OUT.mkdir(parents=True,exist_ok=True)
family=sys.argv[sys.argv.index('--')+1]
bpy.ops.wm.read_factory_settings(use_empty=True)
def load(path):
    before=set(bpy.data.objects)
    if path.suffix.lower()=='.fbx':bpy.ops.import_scene.fbx(filepath=str(path))
    elif path.suffix.lower() in ('.glb','.gltf'):bpy.ops.import_scene.gltf(filepath=str(path))
    elif path.suffix.lower()=='.obj':bpy.ops.wm.obj_import(filepath=str(path))
    elif path.suffix.lower()=='.blend':bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    return [o for o in bpy.data.objects if o not in before and o.type=='MESH']
def first(folder,pattern):return next((BASE/folder).rglob(pattern))
def material(name,color=(.35,.38,.4,1),base=None,normal=None,rough=.55,metal=0):
    mat=bpy.data.materials.new(name);mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=color;bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
    if base:
        node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=bpy.data.images.load(str(base),check_existing=True);node.image.colorspace_settings.name='sRGB';mat.node_tree.links.new(node.outputs['Color'],bs.inputs['Base Color'])
    if normal:
        node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=bpy.data.images.load(str(normal),check_existing=True);node.image.colorspace_settings.name='Non-Color';nm=mat.node_tree.nodes.new('ShaderNodeNormalMap');mat.node_tree.links.new(node.outputs['Color'],nm.inputs['Color']);mat.node_tree.links.new(nm.outputs['Normal'],bs.inputs['Normal'])
    return mat
def assign(obj,mat):obj.data.materials.clear();obj.data.materials.append(mat)
def fit(objects,minimum,maximum):
    deps=bpy.context.evaluated_depsgraph_get();corners=[o.matrix_world@Vector(c) for o in objects for c in o.bound_box]
    lo=Vector(tuple(min(c[k] for c in corners) for k in range(3)));hi=Vector(tuple(max(c[k] for c in corners) for k in range(3)))
    factor=Vector(tuple((maximum[k]-minimum[k])/max(hi[k]-lo[k],.001) for k in range(3)))
    transform=Matrix.Translation(Vector(minimum))@Matrix.Diagonal((*factor,1))@Matrix.Translation(-lo)
    for o in objects:o.matrix_world=transform@o.matrix_world
    return objects
def duplicate(objects):
    result=[]
    for original in objects:
        o=original.copy();o.data=original.data.copy();bpy.context.collection.objects.link(o);result.append(o)
    return result
if family=='daven':load(first('Daven','Running (1).fbx'));bpy.context.scene.frame_set(1)
elif family=='emily':load(first('Emily','Emily_Idle.fbx'));bpy.context.scene.frame_set(70)
elif family=='sage':
    objects=load(BASE/'green monster/recovered.glb')
    green=material('Sage speckled green',base=ROOT/'build/sage-green.png',rough=.38)
    eyes=material('Sage eyes',(.012,.021,.008,1),rough=.2);teeth=material('Sage teeth',(.65,.6,.35,1),rough=.8)
    for o in objects:assign(o,eyes if o.name.startswith('Sphere') else teeth if o.name.startswith('Chamfer') else green)
elif family=='zombie2':
    objects=load(BASE/'zombie/zombi.FBX');mat=material('New zombie',base=first('zombie','*BaseColor.png'),normal=first('zombie','*Normal.png'))
    for o in objects:assign(o,mat)
elif family=='handgun':
    objects=load(first('sci fi handgun','Handgun.fbx'));mat=material('Handgun',base=first('sci fi handgun','*BaseColor+Opacity.png'),normal=first('sci fi handgun','Handgun_Normal.png'),metal=.8,rough=.3)
    for o in objects:assign(o,mat)
elif family=='flamethrower':
    objects=load(first('flamethrower','Flamethrower with armor.fbx'));mat=material('Flamethrower',base=first('flamethrower','Diffuse.png'),normal=first('flamethrower','normal.png'),metal=.6)
    for o in objects:assign(o,mat)
elif family=='flashlight':
    objects=load(BASE/'sci fi flashlight/FlashLight.obj');mat=material('Flashlight',base=first('sci fi flashlight','*BaseColor.png'),normal=first('sci fi flashlight','*Normal.png'),metal=.8,rough=.28)
    for o in objects:assign(o,mat)
elif family=='flashlight2':load(BASE/'flashlight high poly/Flashlight.FBX')
elif family=='sword':load(first('sloth sword','SlothSword.gltf'))
elif family=='corridor':
    objects=load(first('sci fi corridor','Sci Fi Corridor.fbx'))
    # Preserve the imported corridor's shape. Bring its width to eight metres;
    # runtime metadata retains its actual length for movement and loading doors.
    corners=[o.matrix_world@Vector(c) for o in objects for c in o.bound_box]
    lo=Vector(tuple(min(c[k] for c in corners) for k in range(3)));hi=Vector(tuple(max(c[k] for c in corners) for k in range(3)));scale=8/(hi.x-lo.x)
    transform=Matrix.Translation(Vector((-4,-5,0)))@Matrix.Scale(scale,4)@Matrix.Translation(-lo)
    for o in objects:o.matrix_world=transform@o.matrix_world
    (ROOT/'build/corridor-bounds.json').write_text(json.dumps({'width':8,'length':(hi.y-lo.y)*scale,'height':(hi.z-lo.z)*scale}))
elif family=='dungeon':
    folder=next((BASE/'medieval dungeon').rglob('3D FBX'))
    textures=BASE/'medieval dungeon'
    wallmat=material('Dungeon stone',base=next(textures.rglob('wall1*BaseColor.tga')),normal=next(textures.rglob('wall1*Normal.tga')),rough=.9)
    floormat=material('Dungeon floor',base=next(textures.rglob('Floor2*BaseColor.png')),normal=next(textures.rglob('Floor2*NormalOpenGL.png')),rough=.9)
    wall=load(folder/'wall1.fbx')
    # Six original wall modules on each side. Their relief and normal maps are
    # retained and baked onto a reduced room mesh.
    for side in (-1,1):
        for i in range(6):
            parts=duplicate(wall)
            for o in parts:o.rotation_euler.z=math.pi/2 if side<0 else -math.pi/2
            bpy.context.view_layer.update();fit(parts,(-4 if side<0 else 3.8,-5+i*4.65,0),(-3.8 if side<0 else 4,-5+(i+1)*4.65,4.8))
            for o in parts:assign(o,wallmat)
    for o in wall:bpy.data.objects.remove(o,do_unlink=True)
    floor=load(folder/'Floor2.fbx');fit(floor,(-4,-5,-.18),(4,23,0))
    for o in floor:assign(o,floormat)
    ceiling=duplicate(floor);fit(ceiling,(-4,-5,4.8),(4,23,5.0))
    # Original arch/column modules provide more than a reskinned rectangular hall.
    for name in ('BigArch.fbx','BigColumn.fbx'):
        base=load(folder/name)
        if name.startswith('BigArch'):
            for o in base:o.rotation_euler.z+=math.pi/2
            bpy.context.view_layer.update();fit(base,(-4,5.5,0),(4,6.25,4.8))
        else:fit(base,(-3.8,11,0),(-3.15,11.65,4.8))
        for o in base:assign(o,wallmat)
    # End walls leave a two-metre loading doorway in the middle.
    for y in (-5,22.8):
        for x in (-4,1.2):
            bpy.ops.mesh.primitive_cube_add(size=1,location=(x+1.4,y+.1,2.4));o=bpy.context.object;o.scale=(2.8,.2,4.8);assign(o,wallmat)
else:raise ValueError(family)

# Reconnect only files belonging to this asset family; packed FBX images survive.
folder={'daven':'Daven','emily':'Emily','flashlight2':'flashlight high poly','corridor':'sci fi corridor'}.get(family)
if folder:
    paths=[p for p in (BASE/folder).rglob('*') if p.suffix.lower() in ('.png','.jpg','.jpeg','.tga','.tif')]
    for image in bpy.data.images:
        if image.packed_file:continue
        name=Path(image.filepath.replace('\\','/')).name
        matches=[p for p in paths if p.name.lower()==name.lower() or p.stem.lower()==image.name.lower()]
        if matches:image.filepath=str(matches[0]);image.reload()
    if family=='flashlight2':
        for mat in bpy.data.materials:
            if mat.use_nodes:
                bs=mat.node_tree.nodes.get('Principled BSDF')
                if bs:bs.inputs['Base Color'].default_value=(.16,.18,.19,1);bs.inputs['Metallic'].default_value=.75
if family=='daven':
    import bmesh
    import numpy as np
    masks={}
    for mat in bpy.data.materials:
        if not mat.use_nodes:continue
        bs=mat.node_tree.nodes.get('Principled BSDF')
        if not bs:continue
        if any(n in mat.name.lower() for n in ('hair','beard','bushy')):
            for link in list(bs.inputs['Base Color'].links):mat.node_tree.links.remove(link)
            bs.inputs['Base Color'].default_value=(.12,.055,.022,1)
        alpha=bs.inputs['Alpha']
        if alpha.is_linked:
            link=alpha.links[0];node=link.from_node
            if node.type=='TEX_IMAGE' and node.image and node.image.has_data:
                temp=node.image.copy();temp.scale(256,256);pixels=np.empty(256*256*4,dtype=np.float32);temp.pixels.foreach_get(pixels);pixels=pixels.reshape((256,256,4));masks[mat.name]=pixels[:,:,3 if link.from_socket.name=='Alpha' else 0].copy();bpy.data.images.remove(temp)
    for obj in list(bpy.data.objects):
        if obj.type!='MESH':continue
        if any(n in obj.name.lower() for n in ('eyeocclusion','tearline')):bpy.data.objects.remove(obj,do_unlink=True);continue
        uv=obj.data.uv_layers.active;remove=[]
        if not uv:continue
        for poly in obj.data.polygons:
            mat=obj.data.materials[poly.material_index] if poly.material_index<len(obj.data.materials) else None
            if mat and 'cornea' in mat.name.lower():remove.append(poly.index);continue
            mask=masks.get(mat.name) if mat else None
            if mask is None:continue
            coords=[uv.data[i].uv.copy() for i in poly.loop_indices];center=sum(coords,Vector((0,0)))/len(coords)
            samples=[center]+[center*.6+c*.4 for c in coords]
            if max(float(mask[min(255,int((c.y%1)*256)),min(255,int((c.x%1)*256))]) for c in samples)<.35:remove.append(poly.index)
        if remove:
            bm=bmesh.new();bm.from_mesh(obj.data);bm.faces.ensure_lookup_table();bmesh.ops.delete(bm,geom=[bm.faces[i] for i in remove],context='FACES_ONLY');bm.to_mesh(obj.data);bm.free()
for o in list(bpy.data.objects):
    if o.type in ('CAMERA','LIGHT'):bpy.data.objects.remove(o,do_unlink=True)
# Some source FBXs reference absent tearline/cornea helper textures. Preserve
# all available image data and record missing ones rather than failing the mesh.
missing=[]
for im in list(bpy.data.images):
    if im.packed_file:continue
    if im.has_data:
        try:im.pack()
        except RuntimeError:pass
    elif im.source=='FILE' and im.filepath:
        try:available=Path(bpy.path.abspath(im.filepath)).is_file()
        except OSError:available=False
        if available:continue
        missing.append(im.filepath)
        for mat in bpy.data.materials:
            if mat.use_nodes:
                for node in list(mat.node_tree.nodes):
                    if node.type=='TEX_IMAGE' and node.image==im:mat.node_tree.nodes.remove(node)
        bpy.data.images.remove(im)
(ROOT/'build'/f'{family}-missing-textures.json').write_text(json.dumps(missing,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(family+'.blend')))
print('STAGED '+family,flush=True)
