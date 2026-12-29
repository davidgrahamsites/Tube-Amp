"""Check the short 6.3 V path from T1 through the local bypass to both EL34 sockets."""
import json
from geometry import inside,spans,grow,gap
from bends import envelopes,clear
from itertools import combinations
from sources import B,digest

def paths(spec):
    return {'H1':(spec['H1'],4.5,['T1','ballast']),
            'H2':(spec['H2'],4.5,['ballast','V6']),
            'H3':(spec['H3'],4.5,['V5','V6'])}

def harness(plan,cfg,term,spec):
    import raceways
    all_paths=raceways.paths(spec)
    route=paths(spec)
    q=plan['boxes']
    paths_mm={}
    shapes={}
    for k,(controls,r,hosts)in all_paths.items():
        s,detail=envelopes(controls,.4)
        shapes[k]=s
        if k not in route:
            continue
        near=clear(s,r,plan,cfg['speaker'],term,hosts)
        key=next(iter(near))
        assert near[key][0]>=5,(k,key,near[key])
        assert detail['radius_lower']>=23 and detail['length_max']-detail['length_min']<.01
        a,b=controls[0][0],controls[-1][-1]
        if k=='H1':
            assert not inside(grow([13,118,117]*2,r+.5),q['T1'])
            assert inside(grow(a+a,r+.5),q['T1']) and inside(grow(b+b,r+.5),q['ballast'])
        elif k=='H2':
            assert inside(grow(a+a,r+.5),q['ballast'])
        for pt,v in [(a,'V6'),(b,'V5')]if k=='H3'else [(b,'V6')]if k=='H2'else []:
            pad=q[v]
            assert all(pad[i]+r+.5<=pt[i]<=pad[i+3]-r-.5 for i in [0,1])
            assert 0<pt[2]-pad[5]<=r
        paths_mm[k]=dict(from_xyz=a,to_xyz=b,min_length=detail['length_min'],
                max_length=detail['length_max'],limiting=key,gap=near[key][0],
                bend=detail['radius_lower']if len(controls)>1 else None)
    pairs={}
    for a,b in combinations(all_paths,2):
        if a not in route and b not in route:continue
        pair=raceways.minimum(shapes[a],shapes[b])
        space=pair['distance']-all_paths[a][1]-all_paths[b][1]-1
        assert space>=5,(a,b,space)
        pairs[a+'/'+b]=space
    assert len(pairs)==18
    return paths_mm,pairs

def check(plan,cfg,term,spec):
    route,pairs=harness(plan,cfg,term,spec)
    source=B/'evidence/heater-data.js'
    text=source.read_text()
    hot=json.JSONDecoder().raw_decode(text[text.index('{'):])[0]
    assert hot['limit']==20 and hot['r20']['coated']['2.5']==8.21
    length=sum(v['max_length']for v in route.values())
    # Reserve 100 mm total for transformer exit, local board and socket ends.
    # Add 62 mm for lead dressing. Neither figure is a lead-cut length.
    extra=162.
    required=length+extra
    assert required<400.
    rate=hot['r20']['coated']['2.5']*(1+hot['alpha']*(80-20))
    copper=2*required*rate/1000
    joints=6.
    remaining=hot['limit']-copper-joints
    assert remaining>5 and 2*.6*rate+joints<20
    amps=hot['amps']
    shortfall=2*.6*hot['r20']['coated']['1.5']*(1+.00393*60)-20
    assert shortfall>0
    return dict(source=digest(source),routes=route,cross=pairs,diameter_mm=9.,
            path_mm=length,added_mm=extra,per_leg_mm=required,rate_mohm_m=rate,
            area_mm2=2.5,copper_mohm=copper,example_mohm=joints,remaining_mohm=remaining,
            joint_limit_mohm=hot['limit']-copper,limit_mohm=hot['limit'],amps=amps,
            drop_mV=amps*(copper+joints),loss_W=amps**2*(copper+joints)*.001,
            thin_long_deficit_mohm=shortfall,actual_joint_test=False,
            valve_temperatures=False,turns_to_lugs=False,controller_fit=False)
