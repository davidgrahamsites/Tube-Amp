"""Estimate controls only from the installed KiCad library. No component placement or board edit."""
from pathlib import Path
from hashlib import sha256
from math import hypot,ceil
import re
from records import W
ROOT=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')
BOARD=W/'return-carrier/revision-f/board/T05_Return.kicad_pcb'
LIB={
 'TSSOP-14':'Package_SO.pretty/TSSOP-14_4.4x5mm_P0.65mm',
 'SOT-223-3':'Package_TO_SOT_SMD.pretty/SOT-223-3_TabPin2',
 'SOT-23-6':'Package_TO_SOT_SMD.pretty/SOT-23-6',
 'SOT-23-5':'Package_TO_SOT_SMD.pretty/SOT-23-5',
 'SOT-23':'Package_TO_SOT_SMD.pretty/SOT-23',
 '0603':'Resistor_SMD.pretty/R_0603_1608Metric',
 '0805':'Capacitor_SMD.pretty/C_0805_2012Metric',
 '1206':'Capacitor_SMD.pretty/C_1206_3216Metric',
 '1210':'Capacitor_SMD.pretty/C_1210_3225Metric',
 'radial':'Capacitor_THT.pretty/CP_Radial_D8.0mm_P3.50mm'}

def pairs(q):
    return [(float(a),float(b))for a,b in re.findall(r'\((?:start|end|center) ([-.0-9]+) ([-.0-9]+)\)',q)]

def boxes():
    out={}
    for key,path in LIB.items():
        item=ROOT/(path+'.kicad_mod')
        raw=item.read_bytes()
        points=[]
        for block in raw.decode().split('(fp_')[1:]:
            if '(layer "F.CrtYd")'not in block:continue
            edge=pairs(block.split('(layer "F.CrtYd")')[0])
            if block.startswith('circle'):
                (x,y),(a,b)=edge
                r=hypot(a-x,b-y)
                edge=[(x-r,y-r),(x+r,y+r)]
            points+=edge
        xs,ys=zip(*points)
        w,h=max(xs)-min(xs),max(ys)-min(ys)
        assert w>0 and h>0
        out[key]=dict(file=path,sha256=sha256(raw).hexdigest(),w_mm=w,h_mm=h,box_mm2=w*h)
    return out

def reference():
    raw=BOARD.read_bytes()
    edges=[pairs(b.split('(stroke')[0])for b in raw.decode().split('(gr_line')[1:]
           if '(layer "Edge.Cuts")'in b.split('(uuid')[0]]
    assert len(edges)==8
    # Segment orientation in the drawing is arbitrary. Sort the eight convex vertices.
    from math import atan2
    verts=sorted({p for x in edges for p in x},key=lambda a:atan2(a[1]-97,a[0]-144))
    assert all([x,y]in edges or[y,x]in edges for x,y in zip(verts,verts[1:]+verts[:1]))
    area=abs(sum(x*v-y*u for (x,y),(u,v)in zip(verts,verts[1:]+verts[:1])))/2
    assert area==6904.
    return dict(vertices_mm=verts,reference_mm2=area,sha256=sha256(raw).hexdigest())

def fit(items,library):
    groups={}
    for row in items:
        name=row['package']
        if row['tag']=='switch':continue # Three off-board contact inputs.
        if row['tag']=='100u':name='radial'
        if row['tag']=='monitor':name='SOT-23-6'
        assert name in library,name
        groups[name]=groups.get(name,0)+row['count']
    a=sum(n*library[key]['box_mm2']for key,n in groups.items())
    return dict(groups=groups,boxes_mm2=a,per_6904_pct=100*a/6904,
        occupancy_at_60x50_pct=100*a/3000,
        length_at_50mm_width_mm={str(f):ceil(a/(f*50))for f in (.35,.45,.55)})
