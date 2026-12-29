"""Separate two trial apertures from existing parts, traces and ground-fill boundaries."""
from math import cos,sin,pi
from uuid import uuid5,NAMESPACE_URL
import re

CENTERS={'C29':(184.67,61.50126),'C30':(211.53,61.50126)}
SHIFT={'C10':(180.5,61.7,56.3),'R16':(187.5,62.08,56.68),'C14':(210.6,63.2,56.9)}
DIAMETER=4.
FILL_RADIUS=3.35
SLOTS=64


def name(mark):
    return str(uuid5(NAMESPACE_URL,'renegade/b1/upper-clearance/'+mark))


def fmt(value):
    return f'{value:.6f}'.rstrip('0').rstrip('.')


def coord(point):
    return ' '.join(fmt(x)for x in point)


def holes(label,point):
    x,y=point
    p=[(x+FILL_RADIUS*cos(2*pi*i/SLOTS),y+FILL_RADIUS*sin(2*pi*i/SLOTS))for i in range(SLOTS)]
    window=' '.join('(xy '+coord(u)+')'for u in p)
    circle=f'''\t(gr_circle
        (center {coord(point)}) (end {coord((x+DIAMETER/2,y))})
        (stroke (width 0.05) (type default)) (fill no) (layer "Edge.Cuts")
        (uuid "{name(label)}")
    )
'''
    zone=f'''\t(zone
        (layers "In1.Cu" "In4.Cu")
        (uuid "{name(label+'-pour')}") (name "{label} opening ground setback")
        (hatch edge 0.5)
        (connect_pads (clearance 0))
        (min_thickness 0.25)
        (keepout (tracks allowed) (vias allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))
        (placement (enabled no) (sheetname ""))
        (fill (thermal_gap 0.5) (thermal_bridge_width 0.5) (island_removal_mode 0))
        (polygon (pts {window}))
    )
'''
    return circle,zone


def moved(text):
    for ref,(x,y,to)in SHIFT.items():
        term=f'(at {fmt(x)} {fmt(y)} 90)'
        assert text.count(term)==1
        pos=text.index(term)
        assert f'(property "Reference" "{ref}"'in text[pos:pos+1100]
        text=text.replace(term,f'(at {fmt(x)} {fmt(to)} 90)')
    # Keep the complete reference vertical in the aisle between C14 and C141.
    old='(property "Reference" "C14"\n\t\t\t(at 23.254 0 0)'
    assert text.count(old)==1
    return text.replace(old,old.replace('23.254 0 0','14 6.05 90'))


def lines(text,net,layer,a,b,nodes):
    key=f'(start {coord(a)})\n\t\t(end {coord(b)})'
    assert text.count(key)==1,(net,key,text.count(key))
    start=text.rindex('\t(segment\n',0,text.index(key))
    end=text.index('\n\t)\n',start)+4
    old=text[start:end]
    assert f'(net "{net}")'in old and f'(layer "{layer}")'in old and '(width 0.3)'in old
    id0=re.search(r'\(uuid "([^"]+)"\)',old).group(1)
    new=[]
    for i,(x,y)in enumerate(zip(nodes,nodes[1:])):
        assert x!=y
        r=[abs(round(z-w,6))for z,w in zip(x,y)]
        assert 0 in r or r[0]==r[1],(x,y)
        current=old.replace(key,f'(start {coord(x)})\n\t\t(end {coord(y)})')
        new.append(current if not i else current.replace(id0,name(id0+'-'+str(i))))
    return text[:start]+''.join(new)+text[end:]


def board(text):
    text=moved(text)
    # Keep the 0.30 mm cathode paths paired to the ground planes.
    text=lines(text,'DR_K2','F.Cu',(187.5,62.1),(187.05,61.65),[(187.5,56.7),(187.05,56.25)])
    text=lines(text,'DR_K2','F.Cu',(187.05,61.65),(180.45,61.65),[(187.05,56.25),(180.45,56.25)])
    text=lines(text,'DR_K2','B.Cu',(180.45,69.75),(180.45,61.65),[(180.45,69.75),(180.45,56.25)])
    text=lines(text,'DR_K3','F.Cu',(217.65,67.35),(214.8,67.35),[(217.65,67.35),(217.65,59.85)])
    text=lines(text,'DR_K3','F.Cu',(214.8,67.35),(210.6,63.15),[(217.65,59.85),(214.65,56.85),(210.6,56.85)])
    text=lines(text,'GND','In1.Cu',(180.45,41.7),(180.45,42.),[(180.45,36.3),(180.45,42.)])
    text=lines(text,'GND','In1.Cu',(187.5,51.9),(187.5,51.75),[(187.5,46.5),(187.5,51.75)])
    text=lines(text,'GND','In1.Cu',(210.6,43.2),(210.3,43.2),[(210.6,36.9),(210.6,42.9),(210.3,43.2)])
    circles,zones=zip(*(holes(k,p)for k,p in CENTERS.items()))
    assert '(gr_circle'in ''.join(circles)and '(gr_circle'not in text
    for token,terms in (('\t(gr_line\n',circles),('\t(zone\n',zones)):
        assert token in text
        text=text.replace(token,''.join(terms)+token,1)
    return text
