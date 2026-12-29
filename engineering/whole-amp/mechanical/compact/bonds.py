"""Hold separate wire spaces for J7.3 to JPE1 and the supply FG to the frame."""
from geometry import inside,grow,gap,offset
from bends import envelopes,clear
from itertools import combinations

def paths(spec):
    return {'PE':(spec['pe'],2.25,['IEC','PE']),
            'FG':(spec['fg'],2.25,['LRS'])}

def check(cfg,plan,terminal,spec):
    import raceways
    all_routes={**raceways.original(spec),**paths(spec)}
    new=paths(spec)
    sections={}
    report={}
    case=grow(cfg['lrs_control'])
    bound=plan['boxes']
    fixture=[412,138,11,426,148,25]
    assert inside(grow(fixture),cfg['lrs_guard'][1])
    for name,(track,r,hosts)in all_routes.items():
        seg,limits=envelopes(track,.4)
        sections[name]=seg
        if name!='FG':
            assert min(gap(s,grow(fixture))-r-.5 for s in seg)>=5
        if name not in new:
            continue
        near=clear(seg,r,plan,cfg['speaker'],terminal,hosts)
        first=next(iter(near))
        assert near[first][0]>=5 and limits['radius_lower']>=18
        assert limits['length_max']-limits['length_min']<.01
        a,b=track[0][0],track[-1][-1]
        if name=='PE':
            assert inside(grow(a+a,r+.5),bound['IEC'])
            assert inside(grow(b+b,r+.5),bound['PE'])
            # An earlier arc at Z 126 mm clips the T1 envelope.
            lower=[offset(s,dz=-9.5)for s in seg]
            denied=min(gap(u,grow(bound['T1']))-r-.5 for u in lower)
            assert denied<0
        else:
            assert inside(grow(a+a,r+.5),cfg['lrs_guard'][0])
            assert min(gap(s,case)-r-.5 for s in seg)>=5
            assert inside(b+b,fixture)
        report[name]=dict(ends=[a,b],hosts=hosts,radius=r,limit=first,
            nearest=near[first][0],length_upper=limits['length_max'],
            length_lower=limits['length_min'],sections=limits['count'],
            bend_radius_lower=limits['radius_lower'] if len(track)>1 else None)
    cross={}
    for a,b in combinations(all_routes,2):
        if a not in new and b not in new:
            continue
        pair=raceways.minimum(sections[a],sections[b])
        gap_mm=pair['distance']-all_routes[a][1]-all_routes[b][1]-1
        assert gap_mm>=5
        cross[a+'/'+b]=dict(lower_mm=gap_mm,sections=pair['covered'])
    assert len(cross)==7
    return dict(routes=report,cross=cross,failed_T1_gap=denied,
            inlet='SCHURTER 6100.3300',inlet_trial_y=149-23.5,
            depth_left=149-23.5-bound['IEC'][1],fixture=fixture,
            FG_terminal=3,ends_qualified=False,bond_resistance_known=False,
            all_exposed_metal=False,hardware=False)
