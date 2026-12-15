"""Procedural porous basalt experiment, applied to a separate copy of the sculpt.
Blender: --background --python basalt_material_experiment.py -- SOURCE OUTPUT
"""
import bpy, sys, math
from pathlib import Path
source, output = map(Path, sys.argv[sys.argv.index('--') + 1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(source))
obj = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
bpy.context.view_layer.objects.active = obj
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
low = min(v.co.z for v in obj.data.vertices)
scale = 3 / (max(v.co.z for v in obj.data.vertices) - low)
for v in obj.data.vertices: v.co *= scale
mat = bpy.data.materials.new('Volcanic basalt / fractured vesicles')
mat.use_nodes = True
obj.data.materials.clear(); obj.data.materials.append(mat)
for p in obj.data.polygons: p.use_smooth = True; p.material_index = 0
nodes, links = mat.node_tree.nodes, mat.node_tree.links
bs = nodes.get('Principled BSDF'); bs.inputs['Roughness'].default_value = .96; bs.inputs['Specular IOR Level'].default_value = .13
def node(kind, name):
    result = nodes.new(kind); result.name = result.label = name; return result
def link(a, ao, b, bi): links.new(a.outputs[ao], b.inputs[bi])
def ramp(name, values):
    result = node('ShaderNodeValToRGB', name); result.color_ramp.interpolation = 'EASE'
    result.color_ramp.elements.remove(result.color_ramp.elements[1])
    for i, (position, rgb) in enumerate(values):
        e = result.color_ramp.elements[0] if i == 0 else result.color_ramp.elements.new(position)
        e.position = position; e.color = (*rgb, 1)
    return result
coord = node('ShaderNodeTexCoord','Object-space stone')
distort = node('ShaderNodeTexNoise','Coarse irregular distortion'); distort.inputs['Scale'].default_value = 11; distort.inputs['Detail'].default_value = 4; distort.inputs['Roughness'].default_value = .8
link(coord,'Object',distort,'Vector')
warp = node('ShaderNodeVectorMath','Asymmetric mineral shifts'); warp.operation='SCALE'; warp.inputs['Scale'].default_value=.105; link(distort,'Color',warp,0)
xyz = node('ShaderNodeVectorMath','Distorted position'); xyz.operation='ADD'; link(coord,'Object',xyz,0); link(warp,'Vector',xyz,1)
cell = node('ShaderNodeTexVoronoi','Rare cavity seeds'); cell.feature='F1'; cell.inputs['Scale'].default_value=23; cell.inputs['Randomness'].default_value=1; link(xyz,'Vector',cell,'Vector')
fracture = node('ShaderNodeTexNoise','Irregular chipped surfaces'); fracture.inputs['Scale'].default_value=70; fracture.inputs['Detail'].default_value=4; fracture.inputs['Roughness'].default_value=.82; link(xyz,'Vector',fracture,'Vector')
dist = node('ShaderNodeMath','Break circular cavity outlines'); dist.operation='MULTIPLY_ADD'; dist.inputs[1].default_value=.20; link(fracture,'Fac',dist,0); link(cell,'Distance',dist,2)
height = ramp('Shallow irregular cavity height',[(.15,(.24,)*3),(.26,(.33,)*3),(.36,(.62,)*3),(.49,(.88,)*3),(.7,(.94,)*3)]); link(dist,'Value',height,'Fac')
tone = node('ShaderNodeTexNoise','Stone mineral variations'); tone.inputs['Scale'].default_value=48; tone.inputs['Detail'].default_value=5; tone.inputs['Roughness'].default_value=.78; link(xyz,'Vector',tone,'Vector')
color = ramp('Charcoal basalt midtones',[(.18,(.035,.039,.043)),(.48,(.14,.15,.16)),(.75,(.27,.28,.29))]); link(tone,'Fac',color,'Fac')
occlusion = ramp('Subtle darkening inside hollows',[(.18,(.48,)*3),(.29,(.65,)*3),(.47,(.9,)*3),(.65,(1,)*3)]); link(dist,'Value',occlusion,'Fac')
blend = node('ShaderNodeMixRGB','Basalt with subtle pores'); blend.blend_type='MULTIPLY'; blend.inputs[0].default_value=.55; link(color,'Color',blend,1); link(occlusion,'Color',blend,2)
# Broad, irregular mineral streaks; colors are restrained and not tied to pits.
weather = node('ShaderNodeTexNoise','Broad weathered mineral variation'); weather.inputs['Scale'].default_value=2.6; weather.inputs['Detail'].default_value=3; weather.inputs['Roughness'].default_value=.72; link(xyz,'Vector',weather,'Vector')
minerals = ramp('Charcoal slate and cool mineral tint',[(.18,(.28,.29,.30)),(.4,(.48,.50,.53)),(.58,(.67,.71,.76)),(.82,(.83,.80,.75))]); link(weather,'Fac',minerals,'Fac')
colored = node('ShaderNodeMixRGB','Layered basalt color'); colored.blend_type='MULTIPLY'; colored.inputs[0].default_value=.40; link(blend,'Color',colored,1); link(minerals,'Color',colored,2); link(colored,'Color',bs,'Base Color')
# Tints are masks on the sculpt, carried through its original UV bake.
def ellipsoid(name,center,radii):
    v=node('ShaderNodeVectorMath',name+' center');v.operation='SUBTRACT';link(coord,'Object',v,0);v.inputs[1].default_value=center
    m=node('ShaderNodeVectorMath',name+' shape');m.operation='MULTIPLY';link(v,'Vector',m,0);m.inputs[1].default_value=tuple(1/r for r in radii)
    d=node('ShaderNodeVectorMath',name+' distance');d.operation='LENGTH';link(m,'Vector',d,0)
    mask=node('ShaderNodeMapRange',name+' soft edge');mask.clamp=True;mask.interpolation_type='SMOOTHSTEP';mask.inputs['From Min'].default_value=.65;mask.inputs['From Max'].default_value=1.0;mask.inputs['To Min'].default_value=1;mask.inputs['To Max'].default_value=0;link(d,'Value',mask,'Value');return mask
mouth=ellipsoid('Mouth interior',(-.03,-1.76,1.21),(.12,.13,.105))
mouthmix=node('ShaderNodeMixRGB','Dark red mouth');mouthmix.blend_type='MIX';link(mouth,'Result',mouthmix,0);link(colored,'Color',mouthmix,1);mouthmix.inputs[2].default_value=(.29,.022,.017,1)
eye1=ellipsoid('Left eye',(.115,-1.84,1.40),(.04,.05,.035))
eye2=ellipsoid('Right eye',(-.16,-1.84,1.40),(.05,.05,.035))
both=node('ShaderNodeMath','Both eyes');both.operation='MAXIMUM';link(eye1,'Result',both,0);link(eye2,'Result',both,1)
eyemix=node('ShaderNodeMixRGB','Warm amber eyes');eyemix.blend_type='MIX';link(both,'Value',eyemix,0);link(mouthmix,'Color',eyemix,1);eyemix.inputs[2].default_value=(1.0,.28,.012,1);link(eyemix,'Color',bs,'Base Color')
b1=node('ShaderNodeBump','Porous broken relief'); b1.inputs['Strength'].default_value=.68; b1.inputs['Distance'].default_value=.035; link(height,'Color',b1,'Height')
b2=node('ShaderNodeBump','Fine stone grain'); b2.inputs['Strength'].default_value=.32; b2.inputs['Distance'].default_value=.006; link(fracture,'Fac',b2,'Height'); link(b1,'Normal',b2,'Normal'); link(b2,'Normal',bs,'Normal')
output.parent.mkdir(parents=True,exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=str(output))
print('Original basalt experiment saved',output,flush=True)
