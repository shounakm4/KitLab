"""Whole-release conceptual Chen/EER design. Does not create Django models.
Run with the bundled Python/Pillow runtime; SVGs remain fully editable.
"""
from pathlib import Path
from html import escape
from PIL import Image, ImageDraw, ImageFont, ImageOps
import json, math

OUT=Path(__file__).resolve().parent
W,H,S=1700,1260,2
INK,MUTED,TEAL='#171717','#5E6462','#1F6F5F'
FONTROOT=Path('/System/Library/Fonts/Supplemental')
CURRENT={'User','Shop','EquipmentType','EquipmentUnit'}
FONTS={}
# reuse fonts instead of loading them for every label
def font(size,bold=False):
    key=(size,bold)
    if key not in FONTS:
        p=FONTROOT/('Arial Bold.ttf' if bold else 'Arial.ttf')
        if not p.exists(): p=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf')
        FONTS[key]=ImageFont.truetype(str(p),size*S)
    return FONTS[key]

# group the shapes and labels for one diagram
class Panel:
    # start a blank diagram with its title and notes
    def __init__(self,slug,title,subtitle,notes):
        self.slug,self.title,self.notes=slug,title,notes
        self.nodes={};self.edges=[];self.attrs=[];self.triangle=None
        self.svg=[]
        self.im=Image.new('RGB',(W*S,H*S),'white');self.d=ImageDraw.Draw(self.im)
        self.text(40,42,title,33,bold=True,anchor='start')
        self.text(40,82,subtitle,21,MUTED,anchor='start')
    # draw a label in the image and svg
    def text(self,x,y,t,size=22,color=INK,bold=False,anchor='middle',under=False,bg=False):
        f=font(size,bold);length=self.d.textlength(t,font=f)/S
        if bg:
            self.svg.append(f'<rect x="{x-length/2-6}" y="{y-size*.65}" width="{length+12}" height="{size*1.3}" fill="white"/>')
            self.d.rectangle(((x-length/2-6)*S,(y-size*.65)*S,(x+length/2+6)*S,(y+size*.65)*S),fill='white')
        self.svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" dominant-baseline="middle" font-family="Arial,Helvetica,sans-serif" font-size="{size}" fill="{color}"'+(' font-weight="600"' if bold else '')+(' text-decoration="underline"' if under else '')+f'>{escape(t)}</text>')
        self.d.text((x*S,y*S),t,font=f,fill=color,anchor='lm' if anchor=='start' else 'mm')
        if under:
            left=x-length/2 if anchor=='middle' else x
            self.d.line([(left*S,(y+size*.48)*S),((left+length)*S,(y+size*.48)*S)],fill=color,width=2*S)
    # draw a line between diagram points
    def line(self,pts,color=INK,width=1.8):
        self.svg.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in pts)+f'" fill="none" stroke="{color}" stroke-width="{width}"/>')
        self.d.line([(round(x*S),round(y*S)) for x,y in pts],fill=color,width=round(width*S))
    # remember an entity and its position
    def node(self,key,x,y,label=None,tag=None):
        self.nodes[key]=(x,y,label or key,tag)
    # remember a relationship and its participation labels
    def rel(self,a,b,verb,center,left='(0,N)',right='(1,1)',via_a=None,via_b=None,cards=None):
        self.edges.append((a,b,verb,center,left,right,via_a or [],via_b or [],cards))
    # remember a field and whether it is a primary key
    def attr(self,key,x,y,label,pk=False,rx=None):
        self.attrs.append((key,x,y,label,pk,rx or max(65,len(label)*6.5+25)))
    # remember how the user splits into different roles
    def isa(self,user,roles,center):self.triangle=(user,roles,center)
    # draw the saved entities, fields and relationships
    def render(self):
        for a,b,v,c,la,lb,va,vb,cards in self.edges:
            pa=self.nodes[a][:2];pb=self.nodes[b][:2]
            self.line([pa]+va+[c]+vb+[pb])
        if self.triangle:
            user,roles,(x,y)=self.triangle
            self.line([self.nodes[user][:2],(x,y-36)])
            for role in roles:self.line([(x,y+36),self.nodes[role][:2]])
        for key,x,y,t,pk,rx in self.attrs:self.line([self.nodes[key][:2],(x,y)],MUTED,1.3)
        # Relationship diamonds and local endpoint participation labels.
        for a,b,v,(x,y),la,lb,va,vb,cards in self.edges:
            rw=max(94,len(v)*6.3+20);rh=33
            pts=[(x,y-rh),(x+rw,y),(x,y+rh),(x-rw,y)]
            self.svg.append('<polygon points="'+' '.join(f'{p},{q}' for p,q in pts)+f'" fill="white" stroke="{INK}" stroke-width="1.8"/>')
            self.d.polygon([(p*S,q*S) for p,q in pts],fill='white',outline=INK,width=3)
            self.text(x,y,v,20)
            if cards is None:
                positions=[]
                for key,via,reverse in [(a,va,False),(b,list(reversed(vb)),True)]:
                    p=self.nodes[key][:2];target=via[0] if via else (x,y)
                    dx,dy=target[0]-p[0],target[1]-p[1];dist=math.hypot(dx,dy)
                    ux,uy=dx/dist,dy/dist
                    label_width=max(224,len(self.nodes[key][2])*14+30)
                    clearance=(label_width/2+40)/max(abs(ux),.01) if abs(dx)>=abs(dy) else 85
                    travel=min(max(clearance,dist*.48),dist*.8)
                    # Horizontal labels above; vertical/diagonal labels to the right.
                    xx=p[0]+ux*travel+(36 if abs(dy)>abs(dx) else 0)
                    yy=p[1]+uy*travel+(-55 if abs(dx)>=abs(dy) else 0)
                    positions.append((xx,yy))
            else:positions=cards
            for pos,label in zip(positions,[la,lb]):
                if label:self.text(*pos,label,20,bold=True,bg=True)
        if self.triangle:
            _,_,(x,y)=self.triangle
            pts=[(x,y-36),(x+57,y+36),(x-57,y+36)]
            self.svg.append('<polygon points="'+' '.join(f'{p},{q}' for p,q in pts)+f'" fill="white" stroke="{INK}" stroke-width="2"/>')
            self.d.polygon([(p*S,q*S) for p,q in pts],fill='white',outline=INK,width=4)
            self.text(x,y+8,'ISA',23,bold=True)
        for key,(x,y,label,tag) in self.nodes.items():
            current=key in CURRENT or label in CURRENT
            width=max(224,len(label)*14+30)
            stroke=TEAL if current else INK
            fill='#F0F6F3' if current else 'white'
            dash='' if current else ' stroke-dasharray="8 5"'
            self.svg.append(f'<rect x="{x-width/2}" y="{y-34}" width="{width}" height="68" fill="{fill}" stroke="{stroke}" stroke-width="2"{dash}/>')
            self.d.rectangle(((x-width/2)*S,(y-34)*S,(x+width/2)*S,(y+34)*S),fill=fill)
            if current:self.d.rectangle(((x-width/2)*S,(y-34)*S,(x+width/2)*S,(y+34)*S),outline=stroke,width=4)
            else:
                # Explicit dashed border distinguishes proposed records in grayscale.
                for xx in range(round(x-width/2),round(x+width/2),13):
                    self.d.line([(xx*S,(y-34)*S),(min(xx+8,x+width/2)*S,(y-34)*S)],fill=stroke,width=4)
                    self.d.line([(xx*S,(y+34)*S),(min(xx+8,x+width/2)*S,(y+34)*S)],fill=stroke,width=4)
                for yy in range(y-34,y+34,13):
                    for xx in [x-width/2,x+width/2]:self.d.line([(xx*S,yy*S),(xx*S,min(yy+8,y+34)*S)],fill=stroke,width=4)
            self.text(x,y-8,label,25,bold=True)
            self.text(x,y+18,tag or ('implemented' if current else 'proposed record'),17,MUTED)
        for key,x,y,t,pk,rx in self.attrs:
            self.svg.append(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="25" fill="white" stroke="{INK}" stroke-width="1.4"/>')
            self.d.ellipse(((x-rx)*S,(y-25)*S,(x+rx)*S,(y+25)*S),fill='white',outline=INK,width=3)
            self.text(x,y,t,21,under=pk)
        self.line([(40,1138),(1660,1138)],'#D8D8D4',1)
        footer_lines=[]
        for note in self.notes:
            words=note.split();current=''
            for word in words:
                candidate=(current+' '+word).strip()
                if self.d.textlength(candidate,font=font(19))/S > W-80:
                    footer_lines.append(current);current=word
                else:current=candidate
            if current:footer_lines.append(current)
        assert len(footer_lines)<=4,(self.slug,footer_lines)
        for i,n in enumerate(footer_lines):self.text(40,1165+i*25,n,19,MUTED,anchor='start')
        body='\n'.join(self.svg)
        full=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><title>{escape(self.title)}</title><rect width="100%" height="100%" fill="white"/>{body}</svg>'
        (OUT/f'KitLab-Chen-{self.slug}.svg').write_text(full)
        self.im.save(OUT/f'KitLab-Chen-{self.slug}.png')
        return body

panels=[]
a=Panel('01-roles','A · User roles, ownership and approval','Extended Chen specialisation: roles inherit User identity; separate subtype tables are not required.',[
 'ISA overlap/disjointness and total/partial rules remain to be agreed; no role constraint is assumed.',
 'Applicant owners may have no Shop yet. Shop uses the existing User owner link; approval decisions are proposed.' ])
for args in [('User',800,220),('Customer',300,510,None,'conceptual role'),('ShopOwner',800,510,'Shop Owner','conceptual role'),('Employee',1300,510,None,'conceptual role'),('Shop',800,820),('ApprovalDecision',1300,820,'ApprovalDecision')]:a.node(*args)
a.isa('User',['Customer','ShopOwner','Employee'],(800,365))
a.attr('User',535,165,'id',True,65);a.attr('User',800,135,'username');a.attr('User',1050,165,'email')
a.rel('ShopOwner','Shop','owns',(800,665),'(0,1)','(1,1)')
a.rel('Employee','ApprovalDecision','records',(1300,665))
a.rel('Shop','ApprovalDecision','has review',(1050,820))
a.attr('Shop',650,1000,'name');a.attr('Shop',950,1000,'approval_status')
a.attr('ApprovalDecision',1250,970,'outcome');a.attr('ApprovalDecision',1460,1060,'reason')
panels.append(a)

b=Panel('02-catalogue','B · Shop inventory, packages and allowed extras','Packages describe requirements; exact physical units are shared across packages.',[
 'Repeated Shop is the same entity. Unit.shop must equal EquipmentType.shop; all catalogue links stay within one shop.',
 'PackageComponent has positive quantity; PackageAddOn uniquely pairs Package + AddOn. AddOn has type, quantity and daily price.',
 'Publication requires an approved shop, a component and positive prices; drafts may have no components yet.' ])
for args in [('Shop',250,240),('Package',820,240),('AddOn',1380,240),('EquipmentType',250,640),('PackageComponent',820,640),('PackageAddOn',1380,640),('EquipmentUnit',250,1010),('ShopRef',820,1010,'Shop','same Shop · reference')]:b.node(*args)
b.rel('Shop','Package','owns kits',(535,240))
b.rel('Shop','EquipmentType','owns types',(250,440))
b.rel('EquipmentType','EquipmentUnit','classifies',(250,825))
b.rel('Package','PackageComponent','contains',(820,440),'(0,N)','(1,1)')
b.rel('EquipmentType','PackageComponent','required by',(535,640))
b.rel('Package','PackageAddOn','permits',(1100,440))
b.rel('AddOn','PackageAddOn','allowed in',(1380,440))
b.rel('ShopRef','EquipmentUnit','owns units',(535,1010))
b.rel('Shop','AddOn','owns extras',(1100,145),via_a=[(250,145)],via_b=[(1380,145)],cards=[(330,172),(1450,180)])
b.rel('EquipmentType','AddOn','needed by',(1000,900),via_a=[(500,740),(500,900)],via_b=[(1560,900),(1560,240)],cards=[(440,710),(1580,330)])
b.attr('PackageComponent',820,770,'quantity')
b.attr('Package',570,350,'daily_price')
b.attr('AddOn',1130,290,'daily_price')
b.attr('EquipmentUnit',250,1100,'state')
panels.append(b)

c=Panel('03-booking','C · Customer bookings, accepted choices and offered candidates','BookingLine preserves the base deal or an extra; requirements preserve accepted equipment quantities.',[
 'Exactly one base line; other lines are add-ons. Line source is Package XOR AddOn. All choices belong to Booking.shop.',
 'BookingAddOnOffer snapshots extras actually offered while eligible; selected labels derive from accepted lines, not future history.' ])
for args in [('Customer',250,240,None,'role · from A'),('Booking',800,240),('Package',1350,240),('BookingLine',250,650),('BookingAddOnOffer',800,650),('Shop',1350,650),('BookingRequirement',250,1010),('EquipmentType',800,1010),('AddOn',1350,1010)]:c.node(*args)
c.rel('Customer','Booking','places',(525,240))
c.rel('Package','Booking','base for',(1075,240))
c.rel('Shop','Booking','fulfils',(1075,440))
c.rel('Booking','BookingLine','contains',(525,440),'(1,N)','(1,1)')
c.rel('Booking','BookingAddOnOffer','records offer',(800,440))
c.rel('BookingLine','BookingRequirement','requires',(250,830),'(1,N)','(1,1)')
c.rel('EquipmentType','BookingRequirement','frozen type',(525,1010))
c.rel('AddOn','BookingAddOnOffer','candidate for',(1075,830))
c.rel('Package','BookingLine','base source',(900,145),'(0,N)','(0,1)',via_a=[(1350,145)],via_b=[(50,145),(50,650)],cards=[(1425,175),(105,585)])
c.rel('AddOn','BookingLine','extra source',(1075,1090),'(0,N)','(0,1)',via_a=[(1350,1090)],via_b=[(940,1090),(940,750),(420,750),(420,650)],cards=[(1420,1065),(425,720)])
# Booking attributes are abbreviated here to keep all source/offer links legible.
c.attr('BookingRequirement',250,1100,'quantity')
panels.append(c)

d=Panel('04-operations','D · Allocations, collection, returns and maintenance','BookingEvent records lifecycle actor/time. ReturnInspection records each allocated unit returned.',[
 'UnitAllocation uniquely pairs Booking + Unit and carries reserved dates. Cancelled reservations remain as history but do not block.',
 'No inspection means still outstanding; Good/Damaged are return results. Repair events restore Active without removing reservations.' ])
for args in [('Booking',250,240),('UnitAllocation',800,240),('EquipmentUnit',1350,240),('BookingEvent',250,650),('ReturnInspection',800,650),('MaintenanceEvent',1350,650),('User',250,1010),('ShopOwner',1350,1010,'Shop Owner','role · from A')]:d.node(*args)
d.rel('Booking','UnitAllocation','reserves',(525,240),'(1,N)','(1,1)')
d.rel('EquipmentUnit','UnitAllocation','allocated as',(1075,240))
d.rel('Booking','BookingEvent','has event',(250,440),'(1,N)','(1,1)')
d.rel('User','BookingEvent','performs',(250,830))
d.rel('UnitAllocation','ReturnInspection','inspected by',(800,440),'(0,1)','(1,1)')
d.rel('EquipmentUnit','MaintenanceEvent','has history',(1350,440))
d.rel('ShopOwner','ReturnInspection','records',(1075,830))
d.rel('ShopOwner','MaintenanceEvent','records',(1350,830))
d.attr('UnitAllocation',660,130,'start_date');d.attr('UnitAllocation',940,130,'end_date')
d.attr('BookingEvent',470,760,'action');d.attr('BookingEvent',470,940,'timestamp')
d.attr('ReturnInspection',800,790,'condition')
d.attr('MaintenanceEvent',1560,750,'action');d.attr('MaintenanceEvent',1540,920,'reason')
panels.append(d)

e=Panel('05-money','E · Extensions, simulated payments, refunds and earnings','Financial records belong to the booking; the booking identifies its customer and shop.',[
 'Each confirmed booking has one initial payment; each accepted extension has one extra payment. Request keys prevent duplicates.',
 'Full refund only for eligible cancellation. One Earning per completed booking; original rates/commission are preserved. No bank payouts.' ])
for args in [('Customer',250,240,None,'role · from A'),('Booking',800,240),('Shop',1350,240),('RentalExtension',250,650),('Payment',800,650),('Earning',1350,650),('Refund',800,1010)]:e.node(*args)
e.rel('Customer','Booking','places',(525,240))
e.rel('Shop','Booking','fulfils',(1075,240))
e.rel('Customer','RentalExtension','requests',(250,440))
e.rel('Booking','RentalExtension','extended by',(525,440))
e.rel('Booking','Payment','has charge',(800,440),'(1,N)','(1,1)')
e.rel('RentalExtension','Payment','charged by',(525,650),'(1,1)','(0,1)')
e.rel('Booking','Earning','earns on finish',(1075,440),'(0,1)','(1,1)')
e.rel('Shop','Earning','receives',(1350,440))
e.rel('Payment','Refund','reversed by',(800,830),'(0,1)','(1,1)')
e.attr('RentalExtension',250,800,'new_end_date');e.attr('RentalExtension',430,980,'charge')
e.attr('Payment',1020,770,'amount');e.attr('Payment',1040,940,'kind')
e.attr('Earning',1220,790,'gross');e.attr('Earning',1460,870,'commission');e.attr('Earning',1490,1040,'partner_amount')
e.attr('Refund',800,1100,'amount')
panels.append(e)

f=Panel('06-support','F · Customer support and platform moderation','Support links to an owned booking; moderation hides listings without deleting rental history.',[
 'Support.customer = Booking.customer. Employee response/resolution carries actor, reason and time; closing a case changes no stock or money.',
 'Employee cancellation uses the same booking/refund operation and BookingEvent history. ML is a service over eligible catalogue + prior history, not a new table.' ])
for args in [('Customer',250,240,None,'role · from A'),('Booking',800,240),('SupportCase',250,650),('Employee',800,650,None,'role · from A'),('Package',1350,650),('ListingModeration',1350,1010)]:f.node(*args)
f.rel('Customer','Booking','places',(525,240))
f.rel('Customer','SupportCase','opens',(250,440))
f.rel('Booking','SupportCase','concerns',(525,440))
f.rel('Employee','SupportCase','responds to',(525,650),'(0,N)','(0,1)')
f.rel('Employee','ListingModeration','records',(1075,830))
f.rel('Package','ListingModeration','has action',(1350,830))
f.attr('SupportCase',150,870,'subject')
f.attr('SupportCase',400,870,'status')
f.attr('SupportCase',250,1010,'response')
f.attr('ListingModeration',1200,1100,'reason');f.attr('ListingModeration',1500,1100,'timestamp')
panels.append(f)

bodies=[p.render() for p in panels]
# One zoomable whole-app diagram, organised into six linked Chen/EER views.
PW,PH=W*2,H*3+190
header=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{PW}" height="{PH}" viewBox="0 0 {PW} {PH}">',
 '<title>KitLab whole-app conceptual Chen ERD</title>', '<rect width="100%" height="100%" fill="white"/>',
 '<text x="40" y="48" font-family="Arial,Helvetica,sans-serif" font-size="40" font-weight="600">KitLab — whole-app conceptual Chen ERD</text>',
 '<text x="40" y="88" font-family="Arial,Helvetica,sans-serif" font-size="24">Solid teal entities: implemented. Dashed entities: proposed records/roles. Repeated names refer to the same entity.</text>',
 '<text x="40" y="128" font-family="Arial,Helvetica,sans-serif" font-size="24">Rectangles = entities · Diamonds = relationships · Ovals = selected attributes · Underline = key · (min,max) = participation · ISA = subtype</text>',
 '<text x="40" y="166" font-family="Arial,Helvetica,sans-serif" font-size="22">Logical areas are not fixed Django app boundaries. Current apps: inventory, storefront and Django auth. This diagram makes no schema changes.</text>']
poster=Image.new('RGB',(PW*S,PH*S),'white');pd=ImageDraw.Draw(poster)
for y,t,sz,bold in [(48,'KitLab — whole-app conceptual Chen ERD',40,True),(88,'Solid teal entities: implemented. Dashed entities: proposed records/roles. Repeated names refer to the same entity.',24,False),(128,'Rectangles = entities · Diamonds = relationships · Ovals = selected attributes · Underline = key · (min,max) = participation · ISA = subtype',24,False),(166,'Logical areas are not fixed Django app boundaries. Current apps: inventory, storefront and Django auth. This diagram makes no schema changes.',22,False)]:
 pd.text((40*S,y*S),t,fill=INK,font=font(sz,bold),anchor='lm')
for i,(p,body) in enumerate(zip(panels,bodies)):
 x=(i%2)*W;y=190+(i//2)*H
 header.append(f'<g transform="translate({x},{y})">{body}</g>')
 poster.paste(p.im,(x*S,y*S))
header.append('</svg>')
(OUT/'KitLab-whole-app-Chen-ERD.svg').write_text('\n'.join(header))
poster.save(OUT/'KitLab-whole-app-Chen-ERD.png')
poster.resize((1700,round(PH/2))).save('/private/tmp/kitlab-whole-chen-review.png')
for p in panels:
 p.im.resize((W,H)).save(f'/private/tmp/kitlab-{p.slug}-review.png')
 ImageOps.grayscale(p.im).resize((W,H)).save(f'/private/tmp/kitlab-{p.slug}-gray.png')
(OUT/'KitLab-whole-app-Chen-ERD.spec.json').write_text(json.dumps({
 'claim':'Whole selected release, distinguishing existing models from proposed roles and records.',
 'sources':['KitLab_PRD.docx v1.2','KitLab_15_Day_Team_Plan.docx v1.1','saved inventory/models.py','PAR02-relationship-sketch.html','user request to add User subtypes and whole-app relationships'],
 'visual_form':'modular extended Chen ERD','metric':None,'unit':None,'direction':None,
 'uncertainty':'proposed schema and role specialisation constraints explicitly unresolved',
 'panels':[p.slug for p in panels],'implemented':['User','Shop','EquipmentType','EquipmentUnit'],
 'target_width':PW,'target_height':PH,'raster_scale':2,
 'notes':['Subtype roles do not imply new database tables','Future app boundaries not fixed','Selected attributes only','Rates and role overlap remain unconfirmed','No public registration can grant Employee role','ML artifact/quote/availability are services, not new persistent entities'],
 'style_references':['OAI-VIS-005','OAI-VIS-105','OAI-VIS-052'],
 'formats':['SVG','2x PNG','Python source']},indent=2))
print('Rendered whole-app poster and six detailed Chen/EER sheets.')
