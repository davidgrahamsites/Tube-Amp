"""Check the stepped Power outline, sinks, vent axes, shaft spacing and selector."""
from math import dist, hypot
from itertools import combinations
from geometry import bounding, inside, gap, grow, block, closest, spans, offset
from sources import FILES, digest


def to_edge(x, y, a, b):
    d=[b[0]-a[0],b[1]-a[1]]
    t=max(0,min(1,((x-a[0])*d[0]+(y-a[1])*d[1])/sum(i*i for i in d)))
    return hypot(x-a[0]-d[0]*t,y-a[1]-d[1]*t)


def outline_gap(outline,box):
    # The sinks face the board from higher Y. Check every step and vertical edge.
    def nearest(a):
        return hypot(max(0,box[0]-a[0],a[0]-box[3]),max(0,box[1]-a[1],a[1]-box[4]))
    assert all(max(a[1],b[1])<box[1] for a,b in zip(outline,outline[1:])
               if min(a[0],b[0])<=box[3] and max(a[0],b[0])>=box[0])
    return min(*map(nearest,outline),*(to_edge(x,y,a,b)
        for a,b in zip(outline,outline[1:]) for x in (box[0],box[3]) for y in (box[1],box[4])))


def mounting(plan,cfg,data):
    q=plan['boxes']
    board=plan['boards']['Power']
    dx,dy,dz=[n-i for n,i in zip(board['origin'], data['fit']['power'])]
    blocks={}
    x=cfg['sink_shift_mm']
    for key,(a,b,c,d) in data['tray']['tray']['blocks'].items():
        blocks[key]=offset([a,b,277,c,d,352],dx+x[key],dy)
    assert max(abs(a-b) for a,b in zip(bounding(blocks.values()),q['fins']))<1e-6
    board_gap={k:outline_gap(board['outline'],b) for k,b in blocks.items()}
    assert min(board_gap.values())>=1.25-1e-7
    assert gap(*blocks.values())>=3.0
    plugs={a+'/'+k:gap(t,s)for a,s in blocks.items()for k,t in board['ports'].items()}
    assert len(plugs)==52 and min(plugs.values())>=7
    tabs={}
    for key,refs in data['fit']['sink_assignment'].items():
        start,front,low,end,back,top=blocks[key]
        for ref in refs:
            item=data['power_now']['parts'][ref]
            ox,oy,oz=board['origin']
            a,b,c,d=item['box']
            assert item['origin'][2]==180
            center=ox+item['pads'][3 if ref in ('U4','U6') else 1][2]
            row=oy+max(t[3] for t in item['pads'])
            side=min(ox+a-start,end-ox-c)
            assert side>0 and front-oy-d>0 and 5<front-row<7
            tabs[ref]=dict(sink=key,x=center,case_to_face=front-d-oy,
                           rear_row_to_face=front-row,side=side,
                           hole_z_verified=False,axis_above_base_trial=[oz+10-low,oz+16-low])
    assert len(tabs)==4
    return dict(blocks=blocks,plug_checks=len(plugs),nearest_plug=closest(plugs),
                between_sinks=gap(*blocks.values()),edge=board_gap,tabs=tabs)


def panel(plan,cfg,data):
    v=plan['panel']
    x,y,w,d=cfg['panel']['opening']
    assert data['tails']['panel_sha256']==digest(FILES['panels'])
    tail,=[t for t in data['tails']['sensitivity'] if
           (t['angle_deg'],t['length_mm'],t['sleeve_mm'],t['aim_error_deg'])==(30,4,4,5)]
    bad,=[t for t in data['tails']['sensitivity'] if
           (t['angle_deg'],t['length_mm'],t['sleeve_mm'],t['aim_error_deg'])==(30,6,5,5)]
    assert tail['min_mm']>.5 and bad['min_mm']<0
    centers=v['shafts']
    knobs=min(dist(a,b)-26-1 for a,b in combinations(centers.values(),2))
    assert abs(knobs-v['gaps']['knob_gap'])<1e-6
    trial=data['panels']['grid']['0-4']['best']
    segments=[(k,i,[a+x,b+y],[c+x,f+y]) for k,i,(a,b),(c,f) in trial['segments']]
    assert len(segments)==30 and len(centers)==10
    # Use the maker drawing corner radius at both handle-side corners.
    radius=31.
    def inner(u,v):
        if v>=y+radius or x+radius<=u<=x+w-radius:
            return min(u-x,x+w-u,v-y,y+d-v)
        a=x+radius if u<x+radius else x+w-radius
        return min(y+d-v,radius-hypot(u-a,v-y-radius))
    edges={ref:inner(a,b)-13-.5 for ref,(a,b) in centers.items()}
    assert min(edges.values())>=1.49
    return dict(**v,opening=[x,y,w,d],lugs=segments,nearest_lug=v['gaps']['lug_to_body'],
                front_radius=radius,knob_edge=closest(edges),knob_gap=knobs,
                thread_beyond_plate=6.5-2,tip_beyond_plate=15-2,
                tail_allowance=tail,failed_tail=bad,max_wire_projection=4)


def vents(plan,data):
    pcb=plan['boards']['Power']
    out={}
    for ref,c in pcb['cans'].items():
        # A solid lid at the lower panel surface is deliberately pessimistic.
        z=plan['panel']['plate_z'][0]
        entry=z-c[5]-2
        gap_xy=gap(grow(c),grow(plan['boxes']['controls']))
        assert entry>=3 and gap_xy>=5 and max(spans(c)[:2])<=23.000001
        out[ref]=dict(center=[(c[i]+c[i+3])/2 for i in range(2)],top=c[5],
                      guarded_headroom=entry,required=3,panel_gap=gap_xy)
    risks=data['power']['film_below_recommendation']
    assert set(risks)==set(pcb['film']) and data['power']['film_recommendation_mm']==10
    return dict(parts=out,film_below_10=risks,hot_clearance_qualified=False,
                J1109_trial=data['power']['J1109'])


def selector(plan,data):
    s=plan['boxes']['selector']
    a,b,c=spans(s)
    d=data['selector']['dimensions_mm']
    assert d['panel_to_rear_end']==102.7
    x=(s[0]+s[3])/2
    z=(s[2]+s[5])/2
    face=s[1]+108
    f=d['face_square']
    body=d['body_width_B']
    segments=dict(front=[x-f/2,face-2,z-f/2,x+f/2,face,z+f/2],
                  stages=[x-body/2,face-102.7,z-body/2,x+body/2,face-2,z+body/2])
    assert all(inside(part,s)for part in segments.values())
    return dict(parts=segments,available_stem=s[4]-face,
                body_side=(a-body)/2,body_vertical=(c-body)/2,rear=face-102.7-s[1],
                handle_wires_guard_verified=False)


def check(plan,cfg,data):
    return dict(sinks=mounting(plan,cfg,data),controls=panel(plan,cfg,data),
                vents=vents(plan,data),selector=selector(plan,data))
