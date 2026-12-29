"""Check the accessible rear band, panel hardware and separate top lamp trial."""
from itertools import combinations
from geometry import grow,gap,closest,spans,inside
from top_checks import to_edge
from math import dist,hypot

JACKS=['in','foot','send','return','jack','exp']
BUTTONS=['SW1','SW2','SW3','expr']

def face(plan,cfg):
    xmin,zmin,xmax,zmax=cfg['access_window']
    assert [xmin,zmin,xmax,zmax]==[42,73,425,181]
    q=plan['boxes']
    assert set(plan['face'])==set(JACKS+BUTTONS+['S3','IEC','break'])
    gauges={}
    edges={}
    for k in plan['face']:
        u,v,w,x,y,z=q[k]
        assert y==149
        a,b,c=spans(q[k])
        pt=[(x+u)/2,(z+w)/2]
        if k in JACKS:
            assert a==c==24 and b>=37
        if k in BUTTONS:
            assert a==c==16 and b>=28
        gauges[k]=dict(center=pt,box=q[k],depth=b,face=[a,c])
        edges[k]=min(u-xmin,xmax-x,w-zmin,zmax-z)-1
    assert min(edges.values())>=5
    pairs={a+'/'+b:gap(grow(q[a]),grow(q[b])) for a,b in combinations(plan['face'],2)}
    assert len(pairs)==78 and min(pairs.values())>=5
    # The two rows at different heights also have to clear unplugging.
    # Cylindrical straight plugs only. Include a 1 mm allowance at each port.
    patch={a+'/'+b:dist(gauges[a]['center'],gauges[b]['center'])-24-2
           for a,b in combinations(JACKS,2)}
    separation={k:gap(grow(q['IEC']),grow(q[k]))for k in JACKS}
    separation.update({'break/'+k:gap(grow(q['break']),grow(q[k])) for k in JACKS})
    assert min(patch.values())>=5
    return dict(parts=gauges,window=cfg['access_window'],min_edge=closest(edges),
                minimum=closest(pairs),comparisons=len(pairs),jack_count=len(JACKS),
                straight_trial_diameter=24,plug_checks=len(patch),plug_gap=closest(patch),
                inlet_group=closest(separation),panel_trial=2,mechanical_only=True,
                measured_window=False,screened_pcb_terminals=False,accessible_mains=False)


def lamp(plan,cfg,top):
    settings=cfg['panel']['pilot']
    center=settings['center']
    u,v=center
    x,y,w,h=top['opening']
    diameter=settings['lens']
    knob={k:dist(center,p)-(13+diameter/2+1) for k,p in top['shafts'].items()}
    lug={f'{k}.{n}':to_edge(u,v,a,b)-diameter/2-4-1 for k,n,a,b in top['lugs']}
    assert v>=y+top['front_radius'] and u<x+w/2
    # The nearest point on the front-left arc is at its left-hand tangent.
    edge=min(u-x,x+w-u,v-y,y+h-v)-diameter/2-.5
    assert min(lug.values())>=5 and min(knob.values())>=5 and edge>=1.5
    b=settings['body']
    assert spans(b)==[13,13,37] and b[5]==381
    assert all((b[k]+b[k+3])/2==center[k] for k in (0,1))
    def under(shift):
        return min(gap(grow([a-(shift if i%3==1 else 0) for i,a in enumerate(b)]),
                       grow(t)) for t in plan['pieces']['Power'])
    assert under(0)>=5 and under(1.5)<5
    return dict(center=center,lens=diameter,holder=b,lug=closest(lug),knob=closest(knob),
                edge=edge,to_power=under(0),failed_1p5_forward=under(1.5),hardware=False)
