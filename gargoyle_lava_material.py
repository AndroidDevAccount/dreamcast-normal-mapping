"""Author porous volcanic stone on a COPY of the user's untextured sculpt.
Blender background script. No downloaded model is changed; no image synthesis.
The shader's real tangent normals and albedo are subsequently baked to the LODs.
"""
import bpy,sys,argparse,json
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument('source',type=Path);parser.add_argument('output',type=Path)
parser.add_argument('--pore-frequency',type=float,default=1.0)
parser.add_argument('--varied-pores',action='store_true')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:]);source,output=args.source,args.output
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(source))
obj=next(o for o in bpy.context.scene.objects if o.type=='MESH')
# Use coordinates normalized to the same three-unit height as the native asset.
bpy.context.view_layer.objects.active=obj
bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
coords=[v.co.copy() for v in obj.data.vertices]
low=min(v.z for v in coords);scale=3/(max(v.z for v in coords)-low)
for v in obj.data.vertices:v.co*=scale
mat=bpy.data.materials.new('Original porous basalt / volcanic scoria');mat.use_nodes=True
obj.data.materials.clear();obj.data.materials.append(mat)
for poly in obj.data.polygons:poly.use_smooth=True;poly.material_index=0
n=mat.node_tree.nodes;links=mat.node_tree.links;bs=n.get('Principled BSDF')
bs.inputs['Roughness'].default_value=.94
bs.inputs['Specular IOR Level'].default_value=.16
def node(kind,name):
    x=n.new(kind);x.label=x.name=name;return x
def link(a,out,b,inp):links.new(a.outputs[out],b.inputs[inp])
def ramp(name,values):
    x=node('ShaderNodeValToRGB',name);x.color_ramp.interpolation='EASE'
    x.color_ramp.elements.remove(x.color_ramp.elements[1])
    for i,(p,c) in enumerate(values):
        e=x.color_ramp.elements[0] if i==0 else x.color_ramp.elements.new(p)
        e.position=p;e.color=(*c,1)
    return x
coord=node('ShaderNodeTexCoord','Physical stone coordinates')
warp=node('ShaderNodeTexNoise','Irregular pore boundaries');warp.inputs['Scale'].default_value=17*args.pore_frequency;warp.inputs['Detail'].default_value=3;warp.inputs['Roughness'].default_value=.72
link(coord,'Object',warp,'Vector')
offset=node('ShaderNodeVectorMath','Organic pore distortion');offset.operation='SCALE';offset.inputs['Scale'].default_value=.055/args.pore_frequency
link(warp,'Color',offset,0)
add=node('ShaderNodeVectorMath','Distorted stone coordinates');add.operation='ADD';link(coord,'Object',add,0);link(offset,'Vector',add,1)
pores=node('ShaderNodeTexVoronoi','Large irregular volcanic cavities');pores.distance='EUCLIDEAN';pores.feature='F1';pores.inputs['Scale'].default_value=15*args.pore_frequency;pores.inputs['Randomness'].default_value=1
link(add,'Vector',pores,'Vector')
distance_source,distance_output=pores,'Distance'
if args.varied_pores:
    # A stable random radius per Voronoi cell varies hole sizes without adding
    # another mesh or changing the atlas. A soft ellipsoid makes the face finer.
    random=node('ShaderNodeRGBToBW','Per-cavity radius seed');link(pores,'Color',random,'Color')
    radius=node('ShaderNodeMapRange','Mixed small and medium cavity sizes');radius.inputs['From Min'].default_value=0;radius.inputs['From Max'].default_value=1;radius.inputs['To Min'].default_value=.78;radius.inputs['To Max'].default_value=1.22;link(random,'Val',radius,'Value')
    face=node('ShaderNodeVectorMath','Face-centred pore refinement');face.operation='SUBTRACT';link(coord,'Object',face,0);face.inputs[1].default_value=(0,-1.45,1.75)
    ellipse=node('ShaderNodeVectorMath','Soft head region');ellipse.operation='MULTIPLY';link(face,'Vector',ellipse,0);ellipse.inputs[1].default_value=(1/.65,1/.7,1/.65)
    length=node('ShaderNodeVectorMath','Distance from face');length.operation='LENGTH';link(ellipse,'Vector',length,0)
    face_scale=node('ShaderNodeMapRange','Extra fifteen percent finer on face');face_scale.interpolation_type='SMOOTHSTEP';face_scale.clamp=True;face_scale.inputs['From Min'].default_value=.15;face_scale.inputs['From Max'].default_value=1.25;face_scale.inputs['To Min'].default_value=1.15;face_scale.inputs['To Max'].default_value=1;link(length,'Value',face_scale,'Value')
    factor=node('ShaderNodeMath','Radius variation and face mask');factor.operation='MULTIPLY';link(radius,'Result',factor,0);link(face_scale,'Result',factor,1)
    varied=node('ShaderNodeMath','Variable cavity radius');varied.operation='MULTIPLY';link(pores,'Distance',varied,0);link(factor,'Value',varied,1)
    distance_source,distance_output=varied,'Value'
height=ramp('Deep bowls with narrow broken lips',[(0,(.025,)*3),(.20,(.025,)*3),(.34,(.18,)*3),(.48,(.90,)*3),(.57,(1,)*3)])
link(distance_source,distance_output,height,'Fac')
shade=ramp('Dark pores / charcoal walls / worn grey rims',[(.05,(.009,.011,.013)),(.24,(.016,.019,.021)),(.35,(.043,.047,.049)),(.46,(.20,.215,.22)),(.58,(.29,.30,.30)),(.75,(.20,.215,.22))])
link(distance_source,distance_output,shade,'Fac')
fine=node('ShaderNodeTexVoronoi','Secondary small vesicles');fine.feature='F1';fine.inputs['Scale'].default_value=42*args.pore_frequency;link(add,'Vector',fine,'Vector')
fineheight=ramp('Small porous cavities',[(0,(.03,)*3),(.22,(.03,)*3),(.43,(1,)*3),(.8,(1,)*3)]);link(fine,'Distance',fineheight,'Fac')
mix=node('ShaderNodeMixRGB','Fine cavities darken albedo');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.55;link(shade,'Color',mix,1);link(fineheight,'Color',mix,2)
grain=node('ShaderNodeTexNoise','Fine jagged mineral grain');grain.inputs['Scale'].default_value=110;grain.inputs['Detail'].default_value=3;grain.inputs['Roughness'].default_value=.76;link(coord,'Object',grain,'Vector')
graincol=ramp('Basalt grain colour',[(0,(.3,)*3),(.4,(.6,)*3),(.8,(1,)*3)]);link(grain,'Fac',graincol,'Fac')
mixgrain=node('ShaderNodeMixRGB','Mineral mottling');mixgrain.blend_type='MULTIPLY';mixgrain.inputs[0].default_value=.45;link(mix,'Color',mixgrain,1);link(graincol,'Color',mixgrain,2);link(mixgrain,'Color',bs,'Base Color')
previous=None
for name,src,strength,distance in [('Large pore wall normals',height,.74,.03/args.pore_frequency),('Small pore wall normals',fineheight,.40,.005/args.pore_frequency),('Grain normals',grain,.22,.0015)]:
    bump=node('ShaderNodeBump',name);bump.inputs['Strength'].default_value=strength;bump.inputs['Distance'].default_value=distance
    link(src,'Fac' if src==grain else 'Color',bump,'Height')
    if previous:link(previous,'Normal',bump,'Normal')
    previous=bump
link(previous,'Normal',bs,'Normal')
output.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(output))
(output.with_suffix('.material.json')).write_text(json.dumps({'pore_frequency_multiplier':args.pore_frequency,'nominal_diameter_fraction':1/args.pore_frequency,'varied_cavity_radius':args.varied_pores,'face_distance_factor':1.15 if args.varied_pores else 1},indent=2))
print('Saved original porous stone shader on source copy:',output,flush=True)
