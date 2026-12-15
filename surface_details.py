"""Add native skin microstructure while preserving all mesh files.
The keeper gets a restrained procedural normal rather than the faulty
overlapping-UV high-to-low bake. Original bakes remain on disk.
"""
from pathlib import Path
from PIL import Image,ImageStat
import math,json
from prepare import texture
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'build/cdroot';D=ROOT/'build/surface-details';D.mkdir(exist_ok=True)
def noise(x,y):return ((x*1103515245+y*12345+(x*y)*3571)&65535)/65535
def enhance(normal,layout):
    im=normal.convert('RGB').copy();size=im.width
    cells=[]
    for key,cell in layout['cells'].items():
        if 'Texture_Body_' not in cell.get('source',''):continue
        k=int(key);cols=layout['cols'];rows=layout['rows'];cells.append((int((k%cols+.02)*size/cols),int((1-(k//cols+1-.02)/rows)*size),int((k%cols+.98)*size/cols),int((1-(k//cols+.02)/rows)*size)))
    def height(x,y):
        pores=noise(x,y)*.17+noise(x//3,y//3)*.14
        wrinkles=math.sin(y*.86+math.sin(x*.17)*2.2)*.22+math.sin(x*.53+y*.21)*.12
        return pores+wrinkles
    for x0,y0,x1,y1 in cells:
        for y in range(y0+2,y1-2):
            for x in range(x0+2,x1-2):
                r,g,b=im.getpixel((x,y));nx=(r/127.5-1)*1.4+(height(x-1,y)-height(x+1,y))*.95;ny=(g/127.5-1)*1.4+(height(x,y-1)-height(x,y+1))*.95;nz=max(.3,b/127.5-1);length=math.sqrt(nx*nx+ny*ny+nz*nz)
                im.putpixel((x,y),tuple(round(127.5+127.5*v/length) for v in (nx,ny,nz)))
    return im
report={}
for lod in range(3):
    src=ROOT/'build/zombie';normal=Image.open(src/f'normal-lod{lod}.png');layout=json.loads((src/f'atlas-lod{lod}.json').read_text());enhanced=enhance(normal,layout);enhanced.save(D/f'zombie-normal-{lod}.png');texture(enhanced,OUT/f'm3/n{lod}.sr',512,'bump');report[f'zombie_lod{lod}']={'skin_cell':'Body','original':str(src/f'normal-lod{lod}.png'),'rgb_difference_mean':sum(abs(a-b) for p,q in zip(normal.convert('RGB').getdata(),enhanced.getdata()) for a,b in zip(p,q))/(512*512*3)}
# Low-frequency body shape comes from geometry; this prevents failed baked
# rays from creating black blocks on the recovered keeper's shoulders.
keeper=Image.new('RGB',(512,512))
for y in range(512):
    for x in range(512):
        nx=(noise(x-1,y)-noise(x+1,y))*.12;ny=(noise(x,y-1)-noise(x,y+1))*.12;length=math.sqrt(1+nx*nx+ny*ny);keeper.putpixel((x,y),(round(127.5+127.5*nx/length),round(127.5+127.5*ny/length),round(127.5+127.5/length)))
keeper.save(D/'keeper-normal.png')
for lod in range(3):texture(keeper,OUT/f'm9/n{lod}.sr',512,'bump')
texture(keeper,OUT/'npc/sage/n.sr',128,'bump')
(D/'report.json').write_text(json.dumps(report,indent=2));print('Enhanced masked-zombie skin and replaced faulty keeper surface normals.')
