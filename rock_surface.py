"""Bake an original seamless 3D rock material into the gargoyle's existing UVs.
The free sculpt includes no preview textures. Geometry and its high-to-low
normal bake are retained; this adds stone colour and physical-scale grain.
"""
from pathlib import Path
import math,struct,json,shutil
from PIL import Image,ImageFilter
from prepare import texture
ROOT=Path(__file__).resolve().parent;SRC=ROOT/'build/gargoyle';OUT=ROOT/'build/r4-assets/gargoyle';OUT.mkdir(parents=True,exist_ok=True)
SIZE=512
def noise(x,y,z):
    ix,iy,iz=math.floor(x),math.floor(y),math.floor(z);x-=ix;y-=iy;z-=iz
    x=x*x*(3-2*x);y=y*y*(3-2*y);z=z*z*(3-2*z)
    def h(a,b,c):
        v=(a*73856093^b*19349663^c*83492791)&0xffffffff;v=((v^(v>>13))*1274126177)&0xffffffff
        return (v&65535)/65535
    def mix(a,b,t):return a+(b-a)*t
    return mix(mix(mix(h(ix,iy,iz),h(ix+1,iy,iz),x),mix(h(ix,iy+1,iz),h(ix+1,iy+1,iz),x),y),mix(mix(h(ix,iy,iz+1),h(ix+1,iy,iz+1),x),mix(h(ix,iy+1,iz+1),h(ix+1,iy+1,iz+1),x),y),z)
def height(x,y,z):return .032*noise(x*9,y*9,z*9)+.009*noise(x*31,y*31,z*31)+.0025*noise(x*87,y*87,z*87)
def pad(im,mask):
    pix=im.load();old=mask.copy()
    for _ in range(5):
        grown=old.filter(ImageFilter.MaxFilter(3));mp=old.load();gp=grown.load();updates=[]
        for y in range(SIZE):
            for x in range(SIZE):
                if not mp[x,y] and gp[x,y]:
                    for xx,yy in ((x-1,y),(x+1,y),(x,y-1),(x,y+1),(x-1,y-1),(x+1,y+1)):
                        if 0<=xx<SIZE and 0<=yy<SIZE and mp[xx,yy]:updates.append((x,y,pix[xx,yy]));break
        for x,y,c in updates:pix[x,y]=c
        old=grown
    return im
report=json.loads((SRC/'assessment.json').read_text())
for lod in range(3):
    raw=(SRC/f'lod{lod}.s9m').read_bytes();nv,nf=struct.unpack_from('<II',raw,4)
    vs=[struct.unpack_from('<8f',raw,16+i*32) for i in range(nv)];off=16+nv*32
    colour=Image.new('RGB',(SIZE,SIZE),(75,77,76));normal=Image.new('RGB',(SIZE,SIZE),(128,128,255));mask=Image.new('L',(SIZE,SIZE))
    cp,np,mp=colour.load(),normal.load(),mask.load();base=Image.open(SRC/f'normal-lod{lod}.png').convert('RGB').load()
    for face in range(nf):
        ids=struct.unpack_from('<4H',raw,off+face*32)[:3];tbn=struct.unpack_from('<6f',raw,off+face*32+8);v=[vs[k] for k in ids]
        xy=[(p[6]*(SIZE-1),p[7]*(SIZE-1)) for p in v];(x0,y0),(x1,y1),(x2,y2)=xy
        den=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(den)<1e-7:continue
        for y in range(max(0,math.floor(min(p[1] for p in xy))),min(SIZE-1,math.ceil(max(p[1] for p in xy)))+1):
            for x in range(max(0,math.floor(min(p[0] for p in xy))),min(SIZE-1,math.ceil(max(p[0] for p in xy)))+1):
                a=((y1-y2)*(x+.5-x2)+(x2-x1)*(y+.5-y2))/den;b=((y2-y0)*(x+.5-x2)+(x0-x2)*(y+.5-y2))/den;c=1-a-b
                if min(a,b,c)<-.005:continue
                p=[a*v[0][k]+b*v[1][k]+c*v[2][k] for k in range(3)];px,py,pz=p;e=.002
                grad=((height(px+e,py,pz)-height(px-e,py,pz))/(2*e),(height(px,py+e,pz)-height(px,py-e,pz))/(2*e),(height(px,py,pz+e)-height(px,py,pz-e))/(2*e))
                r,g,bl=base[x,y];n=[r/127.5-1,g/127.5-1,max(.25,bl/127.5-1)]
                n[0]-=sum(grad[k]*tbn[k] for k in range(3))*1.25;n[1]-=sum(grad[k]*tbn[k+3] for k in range(3))*1.25
                length=math.sqrt(sum(q*q for q in n));np[x,y]=tuple(round(127.5+127.5*q/length) for q in n)
                coarse=noise(px*7,py*7,pz*7);grain=noise(px*53,py*53,pz*53);ridge=abs(coarse-.5)*2
                tone=43+67*coarse+39*ridge+24*grain;cp[x,y]=(int(tone*.94),int(tone*.98),int(tone));mp[x,y]=255
    pad(colour,mask).save(OUT/f'diffuse-lod{lod}.png');pad(normal,mask).save(OUT/f'normal-lod{lod}.png')
    shutil.copy2(SRC/f'lod{lod}.s9m',OUT/f'lod{lod}.s9m')
    texture(colour,ROOT/f'build/cdroot/m4/c{lod}.rgb',512);texture(normal,ROOT/f'build/cdroot/m4/n{lod}.sr',512,'bump')
    texture(Image.new('RGB',(256,256),(42,42,42)),ROOT/f'build/cdroot/m4/s{lod}.rgb',256)
    print('Rock material LOD',lod,'complete',flush=True)
report['original_rock_material']='Original procedural 3D value-noise stone, baked into existing UVs; original geometric normal detail retained.'
(OUT/'assessment.json').write_text(json.dumps(report,indent=2))
