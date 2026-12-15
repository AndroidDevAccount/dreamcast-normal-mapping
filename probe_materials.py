import bpy,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/staged/daven.blend'),load_ui=False,use_scripts=False)
out=[]
for m in bpy.data.materials:
    if not m.use_nodes:continue
    bs=m.node_tree.nodes.get('Principled BSDF')
    out.append({'name':m.name,'color':list(bs.inputs['Base Color'].default_value) if bs else [],'alpha':bs.inputs['Alpha'].default_value if bs else 1,'links':[(l.from_node.name,l.from_socket.name,l.to_node.name,l.to_socket.name) for l in m.node_tree.links],'images':[{'name':n.image.name,'path':n.image.filepath,'size':list(n.image.size),'channels':n.image.channels} for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]})
(ROOT/'build/daven-material-probe.json').write_text(json.dumps(out,indent=2))
for m in out:
    if any(k in m['name'].lower() for k in ('hair','beard','skin_head','cornea')):print(json.dumps(m))
