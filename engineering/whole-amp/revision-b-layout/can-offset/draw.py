"""Render a dimensioned Power plan with the selected track paths and diode outlines."""
from staging import HERE,read
from fit import ROOM
from separate import GROUPS
from html import escape

E=HERE/'evidence'


def plan(data):
    q=data['geometry']
    base=read(ROOM)
    s=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="152 35 78 56" width="1092" height="784" role="img" aria-labelledby="title desc">',
       '<title id="title">Separate catch diode routes between the two capacitors</title>',
       '<desc id="desc">Scaled plan from the component side. The front of the tray is up. The diode cases are orange. Each dashed gray rectangle marks the prior body. The wider blue band at the rear is the cable sweep.</desc>',
       '<style>text{font-family:Arial,sans-serif;font-weight:600}polyline,line,path{stroke-linejoin:round;stroke-linecap:round}</style>',
       '<defs><clipPath id="site"><rect x="154" y="40" width="74" height="45"/></clipPath></defs>',
       '<rect x="152" y="35" width="78" height="56" fill="#f8fbfe"/>']
    def text(x,y,val,h=1.38,color='#173951',anchor='middle'):
        s.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{h}" text-anchor="{anchor}">{escape(val)}</text>')
    def rect(b,f,c='#b8cbd8',w=.1):
        x,y,u,v=b
        s.append(f'<rect x="{x}" y="{y}" width="{u-x}" height="{v-y}" fill="{f}" stroke="{c}" stroke-width="{w}"/>')
    def land(x,y,w,h,r,c,angle=0):
        s.append(f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx="{r}" fill="#fff" stroke="{c}" stroke-width=".16" transform="rotate({angle} {x} {y})"/>')
    def circle(x,y,r,f,c,w=.12,extra=''):
        s.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{c}" stroke-width="{w}" {extra}/>')
    def line(points,c,w,f='none',extra=''):
        body=' '.join(f'{x:.5f},{y:.5f}' for x,y in points)
        s.append(f'<polyline points="{body}" fill="{f}" stroke="{c}" stroke-width="{w}" {extra}/>')
    raw,screen,ground='#7952a1','#047882','#3c6384'
    text(154,38.5,'POWER   /   D510 + D511',1.75,anchor='start')
    text(228,38.4,'Front ↑    ·    mm',1.35,anchor='end')
    rect((154,40,228,85),'white')
    s.append('<g clip-path="url(#site)">')
    for x in range(155,229,5):line([(x,40),(x,85)],'#e3edf3',.075)
    for y in range(45,85,5):line([(154,y),(228,y)],'#e3edf3',.075)
    for ref in ['J1106','D6','D5','R501','R544','R545','R502']:
        rect(base['boxes'][ref],'#e4edf5')
    text(166.5,43.65,'J1106',1.3)
    text(190.5,42,'D6',1.34)
    text(213.5,42,'D5',1.34)
    rect(q['cable'],'#e0f3fc','#4888a3')
    text(195,80.78,'Rear cable sweep   ·   Ø6   ·   28 above Power',1.48)
    for can,(x,y)in q['same_axis'].items():
        circle(x,y,11.5,'#dcebf4','#1f5174',.18)
        text(x,y+.60,can,2.02)
        text(x,y+9.25,'Ø23 max',1.27)
    colors={'B_RAW':raw,'B_SCREEN':screen,'GND':ground}
    for net,layer,width,old,new in GROUPS:
        for chain in new:line(chain,colors[net],width)
    for pts,c,w in [([(198.125,53.875),(192.5,48.25)],screen,.8),
                    ([(181.5,56.5),(184.625,56.5)],raw,.9),
                    ([(184.6,56.6),(187.4,53.8),(187.4,34.2)],raw,.9),
                    ([(208.5,56.5),(211.5,56.5)],raw,.9),
                    ([(190.25,66.5),(184.625,66.5)],ground,.35),
                    ([(211.25,66.75),(211.5,66.5)],ground,.35)]:line(pts,c,w)
    land(166.5,46.58,3.6,2.1,1.05,screen)
    text(163.25,47.1,'5',1.36,screen)
    text(189.7,45.7,'to J1106.3 ↑',1.2,raw,'start')
    land(158.915,71,2.1,3.6,.25,screen)
    text(158.9,75.3,'J1111.1',1.22)
    for can,(x,y)in q['same_axis'].items():
        for d,c in [(-5,raw),(5,ground)]:
            land(x,y+d,4,4,.25 if d<0 else 2,c)
            text(x,y+d+.54,'+'if d<0 else '−',1.75,c)
    for name,a in q['diode'].items():
        line(a['prior'],'#5b6f80',.16,'none','stroke-dasharray=".4 .26"')
        line(a['pads'],'#925131',.55)
        line(a['body'],'#9e3d19',.16,'#f2834a')
        for (x,y),c in zip(a['pads'],(raw,screen)):
            land(x,y,2.3,2.3,0 if c==raw else 1.15,c,-a['pose'][2])
        x,y=a['pads'][0]
        text(x,y+.4,'K',1.12,raw)
    text(166.5,61.53,'D511',1.35,'#873617')
    text(194.95,72.1,'D510',1.35,'#873617')
    s.append('</g>')
    for x,c,label in [(154,raw,'B_RAW'),(165,screen,'B_SCREEN'),(179.4,ground,'GND'),(189,'#e66f37','Diode body')]:
        line([(x,88),(x+2.3,88)],c,.73)
        text(x+3,88.45,label,1.20,anchor='start')
    line([(215,88),(225,88)],'#173951',.21)
    for x in [215,225]:line([(x,87.55),(x,88.45)],'#173951',.21)
    text(220,87.1,'10 mm',1.1)
    s.append('</svg>')
    return '\n'.join(s)+'\n'


if __name__=='__main__':
    (E/'plan.svg').write_text(plan(read(E/'checks.json')))
