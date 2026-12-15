import bpy, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
out={}
for name in ('base','walk','attack'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(ROOT/f'assets/rig/zombie-{name}.fbx'),use_image_search=False)
    rigs=[o for o in bpy.context.scene.objects if o.type=='ARMATURE']
    info={'objects':len(bpy.context.scene.objects),'meshes':len([o for o in bpy.context.scene.objects if o.type=='MESH']),'rigs':[]}
    for r in rigs:
        frames=[];matrices=[]
        for frame in (2,12,24,36,48):
            bpy.context.scene.frame_set(frame);bpy.context.view_layer.update()
            matrices.append({b.name:[round(v,5) for row in b.matrix for v in row] for b in r.pose.bones})
            frames.append({'frame':frame,'bones':{b.name:[round(x,4) for x in (r.matrix_world@b.matrix).translation] for b in r.pose.bones if any(k in b.name.lower() for k in ('foot','upleg','hips')) and 'ctrl' not in b.name.lower()}})
        moving=[n for n in matrices[0] if any(m[n]!=matrices[0][n] for m in matrices[1:])]
        ad=r.animation_data
        info['rigs'].append({'name':r.name,'bones':len(r.data.bones),'names':[b.name for b in r.data.bones],
          'action':ad.action.name if ad and ad.action else None,'action_range':list(ad.action.frame_range) if ad and ad.action else None,
          'moving_bones':moving,'frames':frames})
    info['actions']=[{'name':a.name,'range':list(a.frame_range),'curves':len(a.fcurves)} for a in bpy.data.actions if 'Reference' in a.name or 'Hips' in a.name]
    out[name]=info
(ROOT/'build/animation-probe.json').write_text(json.dumps(out,indent=2))
for name,d in out.items():print(name, 'meshes',d['meshes'],[(r['bones'],r['action'],len(r['moving_bones']),r['moving_bones'][:8]) for r in d['rigs']],d['actions'])
