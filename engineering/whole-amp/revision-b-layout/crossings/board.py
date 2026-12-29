"""Read only the three named KiCad boards. Keep their coordinate frame and recorded copper rules."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import sexpdata
from shapely import LineString, Point, box

HERE=Path(__file__).resolve().parent
L=HERE.parent
W=L.parent
sys.path.append(str(W/'revision-b/rules'))
import spacing
assert Path(spacing.__file__).resolve()==W/'revision-b/rules/spacing.py'

F='F.Cu'
B='B.Cu'
SOURCES={
    'main':('wide-review/main/Main_B','evidence/main-wide-geometry.json'),
    'power':('power-review/power/PowerControl_B','clearance/evidence/power-geometry.json'),
    'reverb':('cad/reverb/Reverb_B','evidence/reverb-geometry.json')}


def read(p):return json.loads(p.read_bytes())


def digest(p):return sha256(p.read_bytes()).hexdigest()


def fields(text,item):
    # Include only first-level records. Skip all footprint graphics.
    pieces=re.findall(r'\n\t\('+item+r'\n.*?\n\t\)',text,re.S)
    assert len(pieces)==text.count('\n\t('+item+'\n')
    for piece in pieces:
        raw=sexpdata.loads(piece.strip())
        yield {str(t[0]):t[1:] for t in raw[1:] if isinstance(t,list)}


@dataclass(frozen=True)
class Shape:
    net:str
    layer:str
    core:object
    radius:float
    name:str
    def edge(self,other):
        return float(self.core.distance(other.core)-self.radius-other.radius)


def rounded(net,where,name,x,y,w,h,r):
    # Shrink each rounded pad to its core. Carry the exact radius into the distance test.
    a,b=(w-2*r)/2,(h-2*r)/2
    assert min(a,b)>=-1.e-7
    if max(a,b)<1.e-7:core=Point(x,y)
    elif min(a,b)<1.e-7:core=LineString([(x-a,y-b),(x+a,y+b)])
    else:core=box(x-a,y-b,x+a,y+b)
    return Shape(net,where,core,r,name)


class Board:
    def __init__(self,tag):
        path,geo=SOURCES[tag]
        pcb=L/(path+'.kicad_pcb')
        pro=pcb.with_suffix('.kicad_pro')
        dru=pcb.with_suffix('.kicad_dru')
        settings=read(pro)
        self.tag=tag
        self.files=[pcb,pro,dru,L/geo]
        self.xy=read(L/geo)
        self.layers=self.xy['layers']
        assert self.xy['pcb_hash']==digest(pcb) and not self.xy['release']
        rules=settings['board']['design_settings']['rules']
        assert rules['min_clearance']==.25 and rules['min_track_width']==.3
        self.level={q['pattern']:q['netclass']for q in settings['net_settings']['netclass_patterns']}
        copper=pcb.read_text()
        assert '\n\t(arc\n' not in copper
        self.tracks=[Shape(t['net'][0],t['layer'][0],LineString([t['start'],t['end']]),
                           float(t['width'][0])/2,t['uuid'][0])for t in fields(copper,'segment')]
        self.vias=[]
        for v in fields(copper,'via'):
            assert v['layers']==[F,B]
            self.vias.append(Shape(v['net'][0],'*',Point(v['at']),float(v['size'][0])/2,v['uuid'][0]))
        self.planes={}
        for z in fields(copper,'zone'):
            layer=z.get('layer',[''])[0]
            if layer.startswith('In')and z.get('net',[''])[0]:
                assert layer not in self.planes and 'filled_polygon'in z
                self.planes[layer]=z['net'][0]
        self.pads=[]
        for ref,p in self.xy['parts'].items():
            for pin,n,x,y,w,h,r,dx,dy,_ in p['pads']:
                self.pads.append(rounded(n,'*' if max(dx,dy)>0 else F,ref+'.'+pin,x,y,w,h,r))
        assert len(self.tracks)==len({q.name for q in self.tracks})
        assert all(t.net in self.level and t.layer in self.layers for t in self.tracks)
        assert {t.layer for t in self.tracks}==set(self.layers)
        raw=re.findall(r'\n\t\t\(pad "[^"]*" .*?\n\t\t\)',copper,re.S)
        assert len(raw)==copper.count('\n\t\t(pad "')
        mask=[re.search(r'\(layers (.*?)\)',p)[1] for p in raw]
        assert all(m.startswith(('"F.Cu"','"*.Cu"')) or m=='"F.Paste"'for m in mask)
        self.paste=mask.count('"F.Paste"')
        assert len(self.pads)==len(raw)-self.paste

    def gap(self,a,b,outer):
        pair=spacing.pair(self.level.get(a,'process'),self.level.get(b,'process'))
        return pair['surface_mm' if outer else 'air_mm']
