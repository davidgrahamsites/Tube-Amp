"""Screen this one branch against every nearby copper and drilled feature."""
from bank import *


def screen(b):
    L=LineString(path())
    half=W/2
    s=[]
    def add(g,tag,net,layer,rule=5.5):
        spare=L.distance(g)-half-rule
        s.append((round(spare,6),tag,net,layer,round(spare+rule,6)))
    for p in b.pads():
        if p.id in ('C30.1','R546.1'):continue
        if p.kind=='np_thru_hole':
            add(p.geom,p.id,'cut','all',1.)
        elif 'In3.Cu'in p.layers:add(p.geom,p.id,p.net,'pads',.25 if p.net=='B_RAW'else 5.5)
    for t in b.tracks:
        if t.layer=='In3.Cu':
            if t.net=='B_RAW'and set([t.start,t.end])&set(path()):continue
            add(t.geom,str(t.start),t.net,t.layer,.25 if t.net=='B_RAW'else 5.5)
    for v in b.vias:
        if 'In3.Cu'in v.layers:add(v.geom,'via',v.net,'all')
    for z in b.zones:
        if 'In3.Cu'in z.fills:add(z.fills['In3.Cu'],z.name,z.net,'In3.Cu')
    print('nearest',sorted(s)[:10],flush=True)
    print('length',L.length,flush=True)
    print('edges',b.edge.bounds,flush=True)
    assert min(s)[0]>0
