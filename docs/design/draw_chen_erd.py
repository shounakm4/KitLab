"""Render the current KitLab Chen ERD as SVG and 2x PNG (Pillow required)."""
from pathlib import Path
from html import escape
from PIL import Image, ImageDraw, ImageFont, ImageOps
import json

OUT = Path(__file__).resolve().parent
W, H, SCALE = 1700, 1340, 2
INK, MUTED, TEAL = '#171717', '#5E6462', '#1F6F5F'
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
       '<title>KitLab current Chen ERD</title>',
       '<desc>Implemented Shop, EquipmentType and EquipmentUnit entities in the inventory app, with the Django User entity. Diamonds show ownership and classification; ovals show attributes. Primary keys are underlined.</desc>',
       '<rect width="100%" height="100%" fill="white"/>']
im = Image.new('RGB', (W*SCALE,H*SCALE),'white')
draw = ImageDraw.Draw(im)
fontroot = Path('/System/Library/Fonts/Supplemental')

# choose a readable font for the diagram
def font(size, bold=False):
    path = fontroot / ('Arial Bold.ttf' if bold else 'Arial.ttf')
    if not path.exists():
        path = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf')
    return ImageFont.truetype(str(path), round(size*SCALE))

# draw a connecting line in both image formats
def line(points, color=INK, width=2):
    svg.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in points)+f'" fill="none" stroke="{color}" stroke-width="{width}"/>')
    draw.line([(int(x*SCALE),int(y*SCALE)) for x,y in points],fill=color,width=round(width*SCALE))

# draw a label and underline it when needed
def text(x,y,label,size=24,color=INK,bold=False,anchor='middle',underline=False):
    attrs = f'x="{x}" y="{y}" text-anchor="{anchor}" dominant-baseline="middle" font-family="Arial,Helvetica,sans-serif" font-size="{size}" fill="{color}"'
    if bold: attrs += ' font-weight="600"'
    if underline: attrs += ' text-decoration="underline"'
    svg.append(f'<text {attrs}>{escape(label)}</text>')
    f=font(size,bold)
    draw.text((x*SCALE,y*SCALE),label,font=f,fill=color,anchor='mm' if anchor=='middle' else 'lm')
    if underline:
        length=draw.textlength(label,font=f)
        left=x*SCALE-length/2 if anchor=='middle' else x*SCALE
        draw.line([(left,y*SCALE+size*SCALE*.49),(left+length,y*SCALE+size*SCALE*.49)],fill=color,width=2*SCALE)

# draw a box for a database entity
def entity(x,y,label,app):
    box=(x-120,y-36,x+120,y+36)
    svg.append(f'<rect x="{box[0]}" y="{box[1]}" width="240" height="72" fill="#F0F6F3" stroke="{TEAL}" stroke-width="2.5"/>')
    draw.rectangle(tuple(round(v*SCALE) for v in box),fill='#F0F6F3',outline=TEAL,width=5)
    text(x,y-9,label,28,bold=True)
    text(x,y+19,app,19,MUTED)

# draw a relationship between entities
def diamond(x,y,label):
    points=[(x,y-47),(x+108,y),(x,y+47),(x-108,y)]
    svg.append('<polygon points="'+' '.join(f'{a},{b}' for a,b in points)+f'" fill="white" stroke="{INK}" stroke-width="2"/>')
    draw.polygon([(a*SCALE,b*SCALE) for a,b in points],fill='white',outline=INK,width=4)
    text(x,y,label,23)

# draw an oval for a field or primary key
def attr(x,y,label,rx=95,key=False):
    ry=29
    svg.append(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="white" stroke="{INK}" stroke-width="1.6"/>')
    draw.ellipse(((x-rx)*SCALE,(y-ry)*SCALE,(x+rx)*SCALE,(y+ry)*SCALE),fill='white',outline=INK,width=3)
    text(x,y,label,24,underline=key)

text(50,53,'KitLab — current Chen ERD',40,bold=True,anchor='start')
text(50,98,'Saved Django models · 25 October 2026 · shounak/partner-inventory',24,MUTED,anchor='start')

entities={'User':(350,370),'Shop':(1150,370),'EquipmentType':(350,900),'EquipmentUnit':(1150,900)}
attributes={
 'User':[(200,220,'id',65,True),(460,220,'username',105,False)],
 'Shop':[(820,210,'id',65,True),(1040,180,'name',85,False),(1260,180,'contact',100,False),
         (1490,260,'description',125,False),(1490,380,'collection_address',170,False),
         (1490,500,'collection_area',145,False),(1490,620,'approval_status',150,False)],
 'EquipmentType':[(100,710,'id',65,True),(100,900,'name',85,False),(180,1080,'description',145,False)],
 'EquipmentUnit':[(1490,780,'id',65,True),(1510,900,'code',85,False),(1450,1030,'state',85,False),(1170,1100,'notes',90,False)],
}
for name,attrs in attributes.items():
    for x,y,_,_,_ in attrs: line([entities[name],(x,y)],'#6F7673',1.5)

# Chen relationships are undirected. Min/max participation is shown at each entity end.
for a,b,c in [('User',(750,370),'Shop'),('Shop',(750,610),'EquipmentType'),
              ('Shop',(1150,610),'EquipmentUnit'),('EquipmentType',(750,900),'EquipmentUnit')]:
    line([entities[a],b,entities[c]],INK,2)
for x,y,label in [(525,335,'(0,1)'),(975,335,'(1,1)'),(960,430,'(0,N)'),(450,780,'(1,1)'),
                  (1200,470,'(0,N)'),(1200,804,'(1,1)'),(525,863,'(0,N)'),(975,863,'(1,1)')]:
    text(x,y,label,24,bold=True)
for x,y,label in [(750,370,'owns'),(750,610,'owns types'),(1150,610,'owns units'),(750,900,'classifies')]:
    diamond(x,y,label)
for name,(x,y) in entities.items(): entity(x,y,name,'Django auth' if name=='User' else 'inventory app')
for attrs in attributes.values():
    for x,y,label,rx,key in attrs: attr(x,y,label,rx,key)

line([(50,1168),(1650,1168)],'#D8D8D4',1)
text(50,1200,'Rectangles = entities   •   Diamonds = relationships   •   Ovals = attributes   •   Underline = primary key',23,anchor='start')
text(50,1238,'(min,max): (0,N) means zero or many; (1,1) means exactly one. A user may own zero or one shop.',23,anchor='start')
text(50,1276,'Rules: unit and type belong to the same shop; (shop, code) is unique. FK columns are shown as relationships.',23,anchor='start')
text(50,1314,'User attributes are abbreviated. Storefront has no database models yet; packages/bookings are proposed, not shown as implemented.',21,MUTED,anchor='start')
svg.append('</svg>')
(OUT/'KitLab-current-Chen-ERD.svg').write_text('\n'.join(svg))
im.save(OUT/'KitLab-current-Chen-ERD.png')
ImageOps.grayscale(im).resize((W,H)).save('/private/tmp/kitlab-chen-grayscale.png')
im.resize((W,H)).save('/private/tmp/kitlab-chen-review.png')
(OUT/'KitLab-current-Chen-ERD.spec.json').write_text(json.dumps({
 'claim':'Current inventory records and ownership match the saved Django models.',
 'visual_form':'Chen entity-relationship diagram','source':'kitlab/kitlabproj/inventory/models.py and Django configured auth.User',
 'metric':None,'unit':None,'direction':None,'uncertainty':'not applicable',
 'entities':list(entities),'relationships':['User owns Shop','Shop owns EquipmentType','Shop owns EquipmentUnit','EquipmentType classifies EquipmentUnit'],
 'target_width':W,'target_height':H,'raster_scale':SCALE,
 'exclusions':['Other auth fields omitted for clarity','Future package/booking models not implemented','FK columns represented by diamonds'],
 'style_references':['OAI-VIS-005','OAI-VIS-105','OAI-VIS-052'],'formats':['SVG','PNG','Python source']
},indent=2))
print('Rendered SVG + 2x PNG, editable source and evidence specification.')
