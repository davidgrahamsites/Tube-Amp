"""Make the two cabinet projections from the signed-clearance record. Units are mm."""
import json
from cabinet_data import E
from html import escape

PAPER='#f6f9fc'
INK='#122f46'
SLATE='#3a5870'
TEAL='#006d77'
RED='#ae3f2b'
AMBER='#8f4a10'


def start(title,detail,w,h):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w*2}" height="{h*2}" viewBox="0 0 {w} {h}" role="img">',
        '<title>'+escape(title)+'</title><desc>'+escape(detail)+'</desc>',
        f'<rect width="100%" height="100%" fill="{PAPER}"/>',
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,Arial,sans-serif} .n{font-variant-numeric:tabular-nums}</style>']


def label(x,y,s,size=10,color=INK,bold=False,align='start'):
    return f'<text x="{x}" y="{y}" font-weight="{650 if bold else 450}" text-anchor="{align}" fill="{color}" font-size="{size}">{escape(s)}</text>'


def rect(x,y,w,h,fill,edge,a=1,dash=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" fill-opacity="{a}" stroke="{edge}" stroke-width=".9" stroke-dasharray="{dash or "none"}"/>'


def line(x,y,u,v,color=SLATE,dash='',wide=1):
    return f'<path d="M{x},{y} L{u},{v}" stroke="{color}" stroke-width="{wide}" stroke-dasharray="{dash or "none"}"/>'


def save(name,r):
    (E/(name+'.svg')).write_text('\n'.join(r+['</svg>'])+'\n')


def back(data):
    r=start('Rear projection','Check the new side carriers against both speaker frames. The rear supply sits behind the speaker.',548,504)
    r+=[label(16,22,'Rear view  /  Speaker and equipment',15,INK,True),
        label(16,39,'Drawing datums in mm. The wood cover carries no load.',10,SLATE)]
    r.append('<g transform="translate(37,57)">')
    r.append(rect(0,0,468,380,'white',SLATE))
    for z in (0,100,190,295,380):
        r+=[line(-4,380-z,0,380-z),label(-8,383-z,str(z),9,SLATE,False,'end')]
    for x in (0,100,200,264,350,468):
        r+=[line(x,380,x,385),label(x,396,str(x),9,SLATE,False,'middle')]
    g=data['Cajun109']['tuned']['solid']
    def part(k,name,c=INK,fill='#deebf4',extra='',dash='',font=10):
        x,y,z,b,v,t=g[k]
        u=(x+b)/2
        h=380-(z+t)/2
        r.append(rect(x,380-t,b-x,t-z,fill,c,.95,dash))
        r.append(label(u,h-2 if extra else h+3,name,font,c,True,'middle'))
        if extra:r.append(label(u,h+11,extra,8.7,c,False,'middle'))
    for tag,fc,stroke,dash in [('Seventy80','none',AMBER,'5 4'),('Cajun109','#d8f3f3',TEAL,'none')]:
        x,z,a,*_=data[tag]['speaker']
        r.append(f'<circle cx="{x}" cy="{380-z}" r="{a}" fill="{fc}" fill-opacity=".53" stroke="{stroke}" stroke-width="1.3" stroke-dasharray="{dash}"/>')
    part('tray','Upper tray   440 × 130 × 85',INK,'#d6e2ed')
    # Only show the intersection in front projection, not a claim of metal contact.
    r+=['<defs><clipPath id="lip"><rect x="14" y="0" width="440" height="85"/></clipPath></defs>',
        '<g clip-path="url(#lip)"><circle cx="264" cy="190" r="128.4" fill="#ffd1c3" stroke="#ae3f2b" stroke-width="1.2"/></g>',
        line(190.1,85,337.9,85,RED,wide=1.5),label(264,80,'147.8',9,RED,True,'middle')]
    part('T1','T1',extra='372JX')
    part('AUX','AUX',extra='VPT30')
    part('OT','OT',extra='1650HA')
    part('Mable','Return',extra='Mable')
    part('canLow','C−',extra='47 mF')
    part('canHigh','C+',extra='47 mF')
    part('fuse','Fuses',extra='4 poles')
    part('tank','M8EB2C1B',TEAL,'#cdedef')
    part('control24','24 V',SLATE,'#ecf0f4','Behind speaker','3 3')
    r+=[line(250,190,278,190,TEAL),line(264,176,264,204,TEAL),
        label(255,144,'Ragin Cajun',12,TEAL,True,'middle'),label(255,157,'256.8 mm',10,TEAL,False,'middle'),
        label(265,115,'Tray overlap',11,RED,True,'middle'),line(264,88,264,103,RED),
        line(250,332,250,353,AMBER),label(248,366,'Seventy 80',10,AMBER,True,'middle'),
        label(280,214,'',9,SLATE),'</g>',
        label(16,477,'Check the shaded overlap against the actual basket and adapter.',10.5,INK,True),
        label(16,492,'Envelope study only. Keep all dimensions out of hole patterns.',10,SLATE)]
    save('cabinet-rear',r)


def depth(data):
    r=start('Depth requirements','Separate trials show the upper rear guard, the supply behind the speaker, and tank cable space.',550,318)
    r+=[label(16,22,'Depth  /  Check each height separately',15,INK,True),
        label(16,39,'Measure from the rear face of the baffle. All values in mm.',10,SLATE)]
    x0=20
    k=3.0
    def bar(a,b,y,s,fc,edge=INK):
        r.append(rect(x0+k*a,y,k*(b-a),24,fc,edge))
        if s:r.append(label(x0+k*(a+b)/2,y+16,s,10,edge,True,'middle'))
    def mark(n,y,t,shift=0):
        x=x0+k*n
        r.append(line(x,y-3,x,y+30,RED,wide=1.2))
        r.append(label(x+shift,y+43,t,9.5,RED,True,'end'))
    r.append(label(20,62,'Upper guard at the 15 mm step',11,INK,True))
    y=72
    bar(0,6,y,'','#f8d7c7',RED)
    bar(6,10.12,y,'','#fff4ee',RED)
    bar(10.12,125.12,y,'Tray at rear limit  /  115', '#dbe9f4')
    bar(125.12,150,y,'24.88','#fbdaca',RED)
    bar(150,155,y,'','#c5e9f1',TEAL)
    r.append(label(20,115,'6 adapter  +  4.12 front gap',10,RED,True))
    mark(155,y,'155 at cover',18)
    y=150
    r.append(label(20,y-9,'24 V supply behind the deeper Ragin Cajun',11,INK,True))
    bar(0,6,y,'','#f8d7c7',RED)
    bar(6,115.2,y,'109.2 speaker  +  6 adapter','#d8f3f3',TEAL)
    bar(115.2,120.2,y,'','#f5f8fa',SLATE)
    bar(120.2,151.2,y,'31 supply','#dbe9f4')
    bar(151.2,156.2,y,'','#f5f8fa',SLATE)
    mark(156.2,y,'156.2 required',17)
    r.append(label(20,193,'Include 5 on each side of the supply.',10,SLATE))
    y=226
    r.append(label(20,y-9,'Tank across the floor  /  RCA cables face the rear',11,INK,True))
    bar(5,65,y,'Tank  60','#d8f3f3',TEAL)
    bar(65,105,y,'Plug trial  40','#dbe9f4')
    bar(105,160,y,'55 to edge','#fff','#45647a')
    mark(160,y,'160 to edge',10)
    r.append(label(20,298,'The 160 mm edge measurement cannot establish cover clearance.',10,INK,True))
    save('cabinet-depth',r)


if __name__=='__main__':
    data=json.loads((E/'cabinet.json').read_text())['speakers']
    back(data)
    depth(data)
