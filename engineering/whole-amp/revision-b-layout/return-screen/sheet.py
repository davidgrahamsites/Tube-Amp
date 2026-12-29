"""Load only the filled, mated B1 boards. Reconstruct each ground sheet in millimeters."""
from pathlib import Path
import sys,json
from hashlib import sha256
from collections import Counter
from shapely import union_all, Point, get_parts
from loopviz.io.base import load_board

HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(L/'current'))
from adapter import version

def digest(p):
    return sha256(p.read_bytes()).hexdigest()

def read(k):
    target,=(L/'mated-review'/k).glob('*.kicad_pcb')
    h=digest(target)
    assert h==json.loads((L/'build-review/evidence/profiles.json').read_bytes())[k]['hash']
    b=load_board(target)
    assert not b.warnings and not b.arcs and not b.stackup.defaults_used
    assert len(b.copper_layers)==dict(main=6,power=8,reverb=4)[k]
    assert digest(target)==h
    return b,h

def lands(b):
    pins={}
    for p in b.pads():
        if p.net!='GND':continue
        key=f'{p.ref}.{p.number}'
        while key in pins:
            key+="'"
        pins[key]=p
    assert len(pins)==sum(p.net=='GND' for p in b.pads())
    vias={f'via-{n}':v for n,v in enumerate(b.vias)if v.net=='GND'}
    return {**pins,**vias}

def planes(b):
    layers=[x for x in b.copper_layers if any(x in z.fills and z.net=='GND'for z in b.zones)]
    parts=list(lands(b).values())
    shapes={}
    for layer in layers:
        fills=[z.fills[layer]for z in b.zones if z.net=='GND' and layer in z.fills]
        copper=union_all(fills+[t.geom for t in b.tracks if t.layer==layer and t.net=='GND']+
                         [v.geom for v in parts if layer in v.layers])
        # Round plated holes on these boards only. No pad outline qualifies as a signal return.
        holes=union_all([Point(v.x,v.y).buffer(v.drill/2,quad_segs=24)
                             for v in parts if v.drill and layer in v.layers])
        plane=copper.difference(holes).intersection(b.edge)
        assert plane.is_valid
        shapes[layer]=plane
    return shapes

if __name__=='__main__':
    print(version())
    for tag in ('main','power','reverb'):
        b,h=read(tag)
        qs=lands(b)
        print([k for k in qs if "'" in k]);print(tag,len(qs),sum(x.net=='GND' and x.layer.startswith('In')for x in b.tracks))
        for k,p in planes(b).items():
            print(k,round(p.area,1),len(get_parts(p)),sorted([round(q.area,3)for q in get_parts(p)],reverse=True)[:12])
            print(Counter((q.net)for q in b.tracks if q.layer==k).most_common(14))
