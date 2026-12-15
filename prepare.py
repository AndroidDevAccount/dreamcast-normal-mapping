"""Compile texture maps and model catalog for the real PowerVR renderer."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageFilter
import math,struct,json,shutil,argparse
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'build/cdroot';OUT.mkdir(parents=True,exist_ok=True)
def twiddle(words,size):
    result=bytearray(size*size*2)
    def spread(x):
        x=(x|(x<<8))&0x00ff00ff;x=(x|(x<<4))&0x0f0f0f0f;x=(x|(x<<2))&0x33333333;return (x|(x<<1))&0x55555555
    table=[spread(i) for i in range(size)]
    for y in range(size):
        for x in range(size):struct.pack_into('<H',result,2*(table[y]|(table[x]<<1)),words[y*size+x])
    return result
def texture(im,path,size,kind='rgb'):
    im=im.convert('RGBA' if kind in ('glow','cutout') else 'RGB').resize((size,size),Image.Resampling.LANCZOS)
    words=[]
    for pixel in im.getdata():
        r,g,b=pixel[:3]
        if kind=='bump':
            if max(r,g,b)<24:r,g,b=128,128,255 # Missed bake rays are flat normals, never arbitrary sideways normals.
            nx,ny,nz=r/127.5-1,g/127.5-1,max(0,b/127.5-1)
            length=math.sqrt(nx*nx+ny*ny+nz*nz) or 1
            elevation=round(math.asin(min(1,nz/length))/(math.pi/2)*255)
            rotation=round((math.atan2(ny,nx)%(2*math.pi))/(2*math.pi)*255)&255
            words.append(elevation<<8|rotation) # R low byte / S high byte, KOS dcbumpgen layout.
        elif kind=='glow':words.append((pixel[3]>>4)<<12|(r>>4)<<8|(g>>4)<<4|(b>>4))
        elif kind=='font':words.append((0x8000 if r>90 else 0)|((r>>3)<<10)|((g>>3)<<5)|(b>>3))
        elif kind=='cutout':words.append((0x8000 if pixel[3]>=110 else 0)|((r>>3)<<10)|((g>>3)<<5)|(b>>3))
        else:words.append((r>>3)<<11|(g>>2)<<5|(b>>3))
    Path(path).write_bytes(twiddle(words,size))

def industrial():
    size=256;im=Image.new('RGB',(size,size));h=Image.new('L',(size,size),128)
    d=ImageDraw.Draw(im);hd=ImageDraw.Draw(h)
    d.rectangle((0,0,255,255),fill=(79,87,91));hd.rectangle((5,5,250,250),fill=160)
    for y in range(size):
        for x in range(size):
            noise=((x*73+y*37+(x*y)%53)%17)-8
            im.putpixel((x,y),tuple(max(0,c+noise) for c in im.getpixel((x,y))))
    d.rectangle((12,12,243,243),outline=(27,32,36),width=4);hd.rectangle((12,12,243,243),outline=65,width=3)
    d.rectangle((19,19,236,236),outline=(115,124,129),width=1);hd.rectangle((19,19,236,236),outline=184,width=2)
    for x,y in [(26,26),(230,26),(26,230),(230,230)]:
        d.ellipse((x-6,y-6,x+6,y+6),fill=(110,115,116),outline=(34,38,40),width=2)
        hd.ellipse((x-6,y-6,x+6,y+6),fill=215);hd.line((x-3,y,x+3,y),fill=110,width=2)
    for y in range(100,159,10):d.rounded_rectangle((50,y,206,y+4),2,fill=(22,27,29));hd.rectangle((50,y,206,y+4),fill=62)
    # Finite differences generate a real tangent-space normal texture for rivets and recesses.
    norm=Image.new('RGB',(size,size))
    for y in range(size):
        for x in range(size):
            dx=(h.getpixel(((x-1)%size,y))-h.getpixel(((x+1)%size,y)))/52
            dy=(h.getpixel((x,(y-1)%size))-h.getpixel((x,(y+1)%size)))/52
            l=math.sqrt(dx*dx+dy*dy+1);norm.putpixel((x,y),(round(127.5+127.5*dx/l),round(127.5+127.5*dy/l),round(127.5+127.5/l)))
    texture(im,OUT/'wall.rgb',256);texture(norm,OUT/'wall.sr',256,'bump');im.save(ROOT/'build/wall-preview.png');norm.save(ROOT/'build/wall-normal.png')
    font=Image.new('RGB',(256,256));fd=ImageDraw.Draw(font)
    ff=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',14)
    for code in range(32,128):i=code-32;fd.text(((i%16)*16,(i//16)*24),chr(code),font=ff,fill='white')
    texture(font,OUT/'font.rgb',256,'font')
    glow=Image.new('RGBA',(64,64))
    for y in range(64):
        for x in range(64):
            radius=math.sqrt(((x-31.5)/31.5)**2+((y-31.5)/31.5)**2)
            alpha=int(max(0,1-radius)**3*255);glow.putpixel((x,y),(255,255,255,alpha))
    texture(glow,OUT/'glow.argb',64,'glow')

def compile_model(src,index,name):
    src=Path(src);report=json.loads((src/'assessment.json').read_text())
    shared=report.get('textures_shared_across_lods',True)
    folder=OUT/f'm{index}';folder.mkdir(exist_ok=True)
    for i,lod in enumerate(report['lods']):
        shutil.copy2(src/lod['file'],folder/f'l{i}.bin')
        suffix='' if shared else f'-lod{i}'
        def image(role,default):
            path=src/(role+suffix+'.png')
            if not path.exists():path=src/(role+'.png')
            return Image.open(path).convert('RGB') if path.exists() else Image.new('RGB',(512,512),default)
        diffuse=image('diffuse',(130,147,151));normal=image('normal',(128,128,255))
        recipe=src/f'atlas-lod{i}.json'
        if recipe.exists():
            layout=json.loads(recipe.read_text());diffuse=Image.new('RGBA',(512,512),(0,0,0,0))
            for key,cell in layout['cells'].items():
                k=int(key);cx=k%layout['cols'];cy=k//layout['cols'];margin=layout['margin']
                x0=round((cx+margin)*512/layout['cols']);x1=round((cx+1-margin)*512/layout['cols'])
                y0=round((1-(cy+1-margin)/layout['rows'])*512);y1=round((1-(cy+margin)/layout['rows'])*512)
                tile=Image.open(cell['source']).convert('RGBA') if 'source' in cell else Image.new('RGBA',(1,1),tuple(round(v*255) for v in cell['color'])+(255,))
                if 'alpha_source' in cell:
                    alpha=Image.open(cell['alpha_source']).convert('RGBA');mask=alpha.getchannel(cell.get('alpha_channel','R'));tile=tile.resize(mask.size,Image.Resampling.LANCZOS);tile.putalpha(mask)
                else:tile.putalpha(255)
                # Source UVs are retained within these cells: albedo transfer needs no ray casting.
                diffuse.paste(tile.resize((x1-x0,y1-y0),Image.Resampling.LANCZOS),(x0,y0))
            diffuse.save(src/f'direct-albedo-lod{i}.png')
        if report.get('native_cutout'):texture(diffuse,folder/f'a{i}.argb',512,'cutout')
        # Optional glTF AO baked into albedo; metallic/roughness only drive the approximation pass.
        if (src/'ao.png').exists():
            ao=Image.open(src/'ao.png').convert('RGB').split()[0].resize(diffuse.size)
            ao=ao.point(lambda x:128+x//2);diffuse=ImageChops.multiply(diffuse,Image.merge('RGB',(ao,ao,ao)))
        texture(diffuse,folder/f'c{i}.rgb',512);texture(normal,folder/f'n{i}.sr',512,'bump')
        rough=Image.open(src/'roughness.png').convert('RGB').split()[1] if (src/'roughness.png').exists() else Image.new('L',(512,512),150)
        gloss=rough.point(lambda v:40+(255-v)*150//255)
        texture(Image.merge('RGB',(gloss,gloss,gloss)),folder/f's{i}.rgb',256)
        if shared:
            # Identical files are deduplicated by mkdcdisc; one resident texture set at runtime.
            pass
    report['runtime_texture_bytes']=512*512*2*2+256*256*2
    report['runtime_mesh_bytes']=[x['ram_bytes'] for x in report['lods']]
    (src/'assessment.json').write_text(json.dumps(report,indent=2))
    return {'id':index,'name':name,'directory':f'm{index}','lods':report['lods'],'source':report['source'],'texture_bytes':report['runtime_texture_bytes']}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',nargs=2,action='append',metavar=('CONVERTED_DIR','NAME'));a=p.parse_args()
    industrial();catalog=[compile_model(path,i,name) for i,(path,name) in enumerate(a.model or [])]
    (ROOT/'build/catalog.json').write_text(json.dumps(catalog,indent=2))
    with (OUT/'models.txt').open('w') as f:
        f.write(str(len(catalog))+'\n')
        for m in catalog:f.write(f"{m['directory']} {len(m['lods'])} {m['name']}\n")
    print(json.dumps(catalog,indent=2))
