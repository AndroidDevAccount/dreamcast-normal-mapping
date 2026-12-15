import bpy,json,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/staged/emily.blend'),load_ui=False,use_scripts=False)
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
print('OBJECT_VISIBILITY',json.dumps([(o.name,o.hide_get(),o.hide_viewport,o.hide_render,o.visible_get()) for o in meshes]))
for c in bpy.data.collections:c.hide_viewport=False
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:o.hide_set(False);o.hide_viewport=False;o.select_set(True)
bpy.context.view_layer.objects.active=meshes[0]
bpy.ops.object.convert(target='MESH');bpy.ops.object.join();o=bpy.context.object
counts=collections.Counter(o.data.materials[p.material_index].name for p in o.data.polygons)
print('JOINED_MATERIALS',json.dumps(counts));print('JOINED',len(o.data.vertices),len(o.data.polygons))
