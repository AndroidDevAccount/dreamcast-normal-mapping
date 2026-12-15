"""Try the local open-source Max mesh reader; never execute Max scene scripts."""
import bpy,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/max-importer/source'))
import import_max
bpy.ops.wm.read_factory_settings(use_empty=True)
import_max.load(None,bpy.context,filepath=str(ROOT/'assets/newmodels/green monster/monster.max'),use_image_search=False)
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
if not meshes:raise RuntimeError('Max importer recovered no mesh geometry')
report=[]
for o in meshes:
    o.data.calc_loop_triangles();report.append({'name':o.name,'vertices':len(o.data.vertices),'triangles':len(o.data.loop_triangles),'materials':[m.name for m in o.data.materials if m]})
(ROOT/'build/green-recovery.json').write_text(json.dumps(report,indent=2));print('GREEN_RECOVERED '+json.dumps(report),flush=True)
out=ROOT/'assets/newmodels/green monster/recovered.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(out))
bpy.ops.export_scene.gltf(filepath=str(out.with_suffix('.glb')),export_format='GLB')
