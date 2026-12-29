"""Check two protected spaces. These curves never assign an electrical net."""
from math import hypot
from geometry import inside, gap, grow, closest, bounding, offset
from bends import envelopes,clear


def minimum(a,b):
    """Compare every pair of convex-hull boxes, skipping by strict lower bound."""
    aa,bb=(list(chunks(v)) for v in (a,b))
    best=float('inf')
    tested=0
    for outer,left in aa:
        for inner,right in bb:
            if gap(outer,inner)>=best:
                continue
            for u in left:
                if gap(u,inner)>=best:
                    continue
                best=min(best,min(gap(u,v) for v in right))
                tested+=len(right)
    return dict(distance=best,covered=len(a)*len(b),direct=tested)


def chunks(boxes):
    for i in range(0,len(boxes),24):
        sub=boxes[i:i+24]
        yield bounding(sub),sub


def translated(curve,shift):
    return [[[x+shift,y-shift,z]for x,y,z in pts]for pts in curve]


def paths(spec):
    import bonds,heater_run
    return {**original(spec),**bonds.paths(spec),**heater_run.paths(spec)}


def original(spec):
    return {'AC':(spec['ac'],5.,['LRS','branch']),
            'DC1':(translated(spec['dc'],-2.25),2.25,['LRS','proof']),
            'DC2':(translated(spec['dc'],2.25),2.25,['LRS','proof'])}


def check(cfg,p,terminal,spec):
    parts=original(spec)
    result={}
    sections={}
    case=grow(cfg['lrs_control'])
    first,last=cfg['lrs_guard']
    assert first[4]==last[1] and first[3]>last[3]
    assert all(first[i]==last[i] for i in (0,2,5))
    guard=first[:3]+last[3:]
    for k,(controls,r,hosts) in parts.items():
        segs,detail=envelopes(controls,.4)
        sections[k]=segs
        assert detail['length_max']-detail['length_min']<.02
        assert detail['radius_lower']>=(21 if k=='AC' else 19)
        min_case=min(gap(b,case)-r-.5 for b in segs)
        assert min_case>=5
        clearances=clear(segs,r,p,cfg['speaker'],terminal,hosts)
        a,b=detail['path'][0],detail['path'][-1]
        if k=='AC':
            bay=p['boxes']['branch'][:]
            bay[5]-=63.5
            assert inside(grow(a+a,r+.5),bay)
            assert inside(grow(b+b,r+.5),guard)
        else:
            assert inside(grow(a+a,r+.5),guard)
            assert inside(grow(b+b,r+.5),p['boxes']['proof'])
        first=next(iter(clearances))
        assert clearances[first][0]>=5-1.e-7,(k,first,clearances[first])
        result[k]=dict(**{a:v for a,v in detail.items()if a!='path'},radius=r,
                       limiting=first,near={n:q for n,q in clearances.items() if q[0]<=15},
                       case=min_case,hosts=hosts,from_xyz=a,to_xyz=b)
    # Center spacing is at least 4.5 along the whole paired trunk. Both X and Y
    # decrease or stay constant. Opposite offsets of 4.5 cannot cancel on both.
    for row in spec['dc']:
        for p0,p1 in zip(row,row[1:]):
            assert all(p0[j]>=p1[j] for j in (0,1))
    cross={}
    for k in ('DC1','DC2'):
        pair=minimum(sections['AC'],sections[k])
        pair['outer_gap']=pair['distance']-5-2.25-1
        assert pair['outer_gap']>=5
        cross[k]=pair
    # Apply the prior 12 mm width in the same cross section. A wider replacement fails.
    large_ac=result['AC']['near'][result['AC']['limiting']][0]-1
    large_dc=result['DC1']['near'][result['DC1']['limiting']][0]-(10-4.5)/2
    assert large_ac<5 and large_dc<5
    return dict(routes=result,cross=cross,wide_failure=dict(ac=large_ac,dc=large_dc),
                DC_common_support=True,DC_centers_min=4.5,wire_selected=False,
                PE_verified=False,wall_thickness_qualified=False,includes_lead_ends=False)
