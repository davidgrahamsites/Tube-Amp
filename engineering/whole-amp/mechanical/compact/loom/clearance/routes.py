"""Build cubic spans from the two route sources. Never use a solver's own gap scores."""
from surfaces import HERE,LOOM,load_space,read
from exits import exit_at
import numpy as np
from bends import split
from raceways import paths
from curves import contain,spline,bends

HEAT={'heat6':'H1','filament6':'H2','filament5':'H3'}


def flexible(k,spec,wire,pitch):
    nodes=np.array(wire['points'],dtype=float)
    d=spec['outside_mm']
    assert len(wire['faces'])==2 and nodes.shape[0]>=3
    ends=[exit_at(v,w,d/2+.5,z) for v,w,z in
        zip(spec['sides'],(nodes[0],nodes[-1]),wire['faces'])]
    c,lo,hi=contain(spline(nodes),pitch)
    need=max(2.5*d,3.6*(spec['individual_mm'] or d))
    return dict(key=k,c=c,r=d/2+.5,lo=lo,hi=hi,need=need,
         bound=bends(c,need),sides=ends,group=spec['group'],leads=spec['leads'])


def load(pitch=.55,trunk=None):
    cfg,p,term,links=load_space()
    wires=read(HERE/'controls.json')
    assert len(wires)==144 and set(links)==set(wires)|set(HEAT)
    table=[flexible(k,links[k],w,pitch)for k,w in sorted(wires.items())]
    spec=read(LOOM.parent/'trunks.json')if trunk is None else trunk
    fixed=paths(spec)
    assert len(fixed)==8 and len(set(wires)&set(fixed))==0
    for k,(v,r,hosts) in fixed.items():
        c,lo,hi=contain(np.array(split(v,.5)),pitch)
        table.append(dict(key=k,c=c,r=r+.5,lo=lo,hi=hi,group='fixed',hosts=hosts))
    return cfg,p,term,table
