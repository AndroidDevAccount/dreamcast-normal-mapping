"""Prepare small native 3D distance meshes; closest exhibits use original LODs."""
from pathlib import Path
import sys,struct,subprocess,json,math
ROOT=Path(__file__).resolve().parent;CD=ROOT/'build/cdroot';OUT=CD/'museum';OUT.mkdir(exist_ok=True)
models=[int(sys.argv[sys.argv.index('--model')+1])] if '--model' in sys.argv else range(16)
if '--geometry' in sys.argv:
    import bpy,bmesh
    from mathutils import Vector,kdtree
    for model in models:
        dest=OUT/f'p{model}.bin';raw=(CD/f'm{model}/l0.bin').read_bytes();nv,nf=struct.unpack_from('<II',raw,4)
        vs=[struct.unpack_from('<8f',raw,16+i*32) for i in range(nv)];faces=[struct.unpack_from('<3H',raw,16+nv*32+i*32) for i in range(nf)]
        bpy.ops.wm.read_factory_settings(use_empty=True);data=bpy.data.meshes.new('Distance mesh');data.from_pydata([v[:3] for v in vs],[],faces);uv=data.uv_layers.new(name='UVMap')
        for p in data.polygons:
            p.use_smooth=True
            for li in p.loop_indices:v=vs[data.loops[li].vertex_index];uv.data[li].uv=(v[6],v[7])
        obj=bpy.data.objects.new('Native exhibit',data);bpy.context.collection.objects.link(obj);obj.select_set(True);bpy.context.view_layer.objects.active=obj
        bm=bmesh.new();bm.from_mesh(data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-6);bm.to_mesh(data);bm.free()
        mod=obj.modifiers.new('Distance only','DECIMATE');mod.ratio=min(1,480/nf);mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.data.calc_loop_triangles()
        if len(obj.data.loop_triangles)>900:
            tree=kdtree.KDTree(len(vs))
            for i,v in enumerate(vs):tree.insert(Vector(v[:3]),i)
            tree.balance();obj.data.remesh_voxel_size=.065;bpy.ops.object.voxel_remesh();obj.data.calc_loop_triangles();count=len(obj.data.loop_triangles)
            mod=obj.modifiers.new('Distant coherent silhouette','DECIMATE');mod.ratio=min(1,480/max(1,count));mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name)
            uv=obj.data.uv_layers.new(name='UVMap')
            for loop in obj.data.loops:
                nearest=tree.find(obj.data.vertices[loop.vertex_index].co)[1];uv.data[loop.index].uv=vs[nearest][6:8]
        data=obj.data;data.calc_loop_triangles();verts=[];tris=[];lut={}
        for tri in data.loop_triangles:
            ids=[]
            for li in tri.loops:
                loop=data.loops[li];v=data.vertices[loop.vertex_index];u,w=data.uv_layers.active.data[li].uv;key=tuple(round(float(x),7) for x in (*v.co,*loop.normal,u,w))
                if key not in lut:lut[key]=len(verts);verts.append(key)
                ids.append(lut[key])
            tris.append((*ids,0,1.,0.,0.,0.,1.,0.))
        with dest.open('wb') as f:
            f.write(struct.pack('<4sIII',b'S9M1',len(verts),len(tris),0))
            for v in verts:f.write(struct.pack('<8f',*v))
            for t in tris:f.write(struct.pack('<4H6f',*t))
        print('Museum proxy',model,len(tris),flush=True)
else:
    from PIL import Image
    from prepare import texture
    B='C:/Users/golup/Documents/Codex/2026-12-08/can-you-create-a-new-project/sector9/tools/blender-4.3.2-windows-x64/blender.exe'
    subprocess.run([B,'--background','--threads','4','--python-exit-code','1','--python',str(Path(__file__).resolve()),'--','--geometry',*(['--model',str(models[0])] if '--model' in sys.argv else [])],check=True)
    def spread(x):
        x=(x|(x<<8))&0x00ff00ff;x=(x|(x<<4))&0x0f0f0f0f;x=(x|(x<<2))&0x33333333;return(x|(x<<1))&0x55555555
    st=[spread(i) for i in range(512)]
    for model in models:
        alpha=CD/f'm{model}/a0.argb';has_alpha=alpha.exists();src=alpha if has_alpha else CD/f'm{model}/c0.rgb';raw=src.read_bytes();im=Image.new('RGBA',(512,512));px=im.load()
        for y in range(512):
            for x in range(512):
                word=struct.unpack_from('<H',raw,2*(st[y]|st[x]<<1))[0]
                px[x,y]=(((word>>10)&31)*255//31,((word>>5)&31)*255//31,(word&31)*255//31,255 if word&32768 else 0) if has_alpha else (((word>>11)&31)*255//31,((word>>5)&63)*255//63,(word&31)*255//31,255)
        texture(im,OUT/f'c{model}.argb',64,'cutout')
    (ROOT/'build/museum-assets.json').write_text(json.dumps({'exhibits':16,'distant_meshes':'Native 3D meshes, approximately 480 triangles.','closest':'Original full-detail native LOD and 512x512 textures; streamed as you walk.'},indent=2))
