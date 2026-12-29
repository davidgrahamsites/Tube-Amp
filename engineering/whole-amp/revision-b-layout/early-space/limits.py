"""Compare actual stages and quantify tolerances without assigning production capability."""
from math import hypot
import json
import sys
import overlap
import panel as p


def read(key):
    return json.loads((p.D/(key+'.json')).read_bytes())


def derive():
    old,first,final=(read(k)for k in ('parent','first','guard'))
    gaps=final['rule_gaps']
    critical=gaps['flat_challenges'][0]
    assert (critical['a']['feature'],critical['b']['feature'])==('R551.2','R521.2')
    def around(x,y):
        return hypot(x-30.14,y-70.10)+hypot(x-32.92,y-77.40)-1.7
    assert abs(critical['minimum_path_mm']-around(34.4,72.7))<1e-7
    left,right=6.90+1.20,21.75-2.
    corridor=[]
    for w in (.50,.60):
        lo,hi=left+5.5+w/2,right-5.5-w/2
        corridor.append(dict(width_mm=w,allowed_x_mm=[lo,hi],
            room_each_mm=(hi-lo)/2,gap_if_shift_0p05_mm=5.5+(hi-lo)/2-.05))
    mounts={}
    for key in p.MOUNTS:
        q=final['mounts'][key]['high']
        mounts[key]=dict(margin_with_0p10_shift_mm=q['spare_over_8_mm']-.10,
                         margin_with_0p15_shift_mm=q['spare_over_8_mm']-.15)
    positions={k:v['yard']['bounds_mm']for k,v in final['front']['components'].items()}
    fixed=final['slots'][0]
    slot_edge=fixed['y']-fixed['r']
    return dict(summary='Sensitivity only. No manufacturing tolerance, service interval or release.',
        release=False,hardware_verified=False,operation_authorized=False,
        versions=[o['pcb']for o in (old,first,final)],corridor=corridor,
        slot_edge_y_mm=slot_edge,slot_to_nearest_yard_mm=slot_edge-positions['R551'][3],
        slot_to_land_mm=slot_edge-70.1-.9,slot_to_max_body_mm=slot_edge-70.1-1.3,
        slot_to_land_with_0p06_shift_mm=slot_edge-70.1-.9-.06,
        straight_bound_mm=around(34.4,72.7),mounts=mounts,
        plan_changes=overlap.changes(old['overlap'],final['overlap']),
        body_height_limit_mm=64.4-1.6-3.-12.6-5.5,tail_to_floor_mm=12.6-1.6-3.-2.,
        hashes={q.name:p.sha(q)for q in sorted([*p.D.glob('*.py'),
          *(p.D/(k+'.json')for k in ('parent','first','guard')),p.D/'guard.svg',
          p.L/'early-feed/evidence/identity.json',p.L/'early-feed/evidence/three-path.json',
          p.L/'evidence/b1-positions.csv',p.L/'fit.html'])})


if __name__=='__main__':
    obj=derive()
    path=p.D/'limits.json'
    if sys.argv[1:]==['--write']:
        path.write_text(json.dumps(obj,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
    assert json.loads(path.read_bytes())==json.loads(json.dumps(obj,allow_nan=False))
    print('limits.py',len(obj['plan_changes']),'projection pairs changed')
