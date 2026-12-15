from pathlib import Path
from PIL import Image,ImageDraw
import math,struct,json
from prepare import texture,compile_model
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'build/cdroot'
image=Image.new('RGB',(256,256))
for y in range(256):
    for x in range(256):
        grain=((x*37+y*13+(x*y)%19)%11)-5;brush=(y*41%9)-4
        image.putpixel((x,y),(104+grain+brush,115+grain+brush,124+grain+brush))
d=ImageDraw.Draw(image);d.rectangle((10,10,245,245),outline=(24,30,36),width=4);d.rectangle((17,17,238,238),outline=(167,179,188),width=1)
for x,y in [(26,26),(230,26),(26,230),(230,230)]:d.ellipse((x-6,y-6,x+6,y+6),fill=(163,174,181),outline=(30,34,38),width=2);d.line((x-3,y,x+3,y),fill=(48,53,58),width=2)
for y in range(100,159,10):d.rounded_rectangle((50,y,206,y+4),2,fill=(17,23,28))
image.save(ROOT/'build/brushed-metal.png');texture(image,OUT/'wall.rgb',256)
env=Image.new('RGB',(128,128))
for y in range(128):
    for x in range(128):
        u=x/127;v=y/127
        band=math.exp(-((v-.27)/.028)**2)*(.4+.6*math.sin(u*math.pi)**2)
        soft=math.exp(-((v-.43)/.15)**2)*.15
        edge=math.exp(-((u-.74)/.055)**2)*math.exp(-((v-.42)/.28)**2)*.6
        env.putpixel((x,y),tuple(round(min(1,max(0,c))*255) for c in (.035+band*.9+soft*.6+edge*.7,.05+band*.96+soft*.82+edge*.8,.075+band+soft+edge)))
env.save(ROOT/'build/metal-reflection.png');texture(env,OUT/'metal.env',128)
gun=Image.new('RGB',(64,64))
for y in range(64):
    for x in range(64):
        brush=(y*17%9)-4;gun.putpixel((x,y),(48+brush,55+brush,61+brush))
texture(gun,OUT/'gun.rgb',64);(OUT/'gun.sr').write_bytes(bytes((0,255))*(64*64))
repaired=ROOT/'build/lythos-repaired/assessment.json'
if repaired.exists():
    item=compile_model(repaired.parent,6,'LYTHOS');catalog=json.loads((ROOT/'build/catalog.json').read_text());catalog[6]=item;(ROOT/'build/catalog.json').write_text(json.dumps(catalog,indent=2))
print('Generated brushed steel and view-dependent reflection lookup; updated repaired Lythos.')
