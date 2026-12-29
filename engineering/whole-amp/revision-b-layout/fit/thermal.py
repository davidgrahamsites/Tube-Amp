"""Replay the original heat loads against the two tab groupings. No heat sink rating inferred."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import E,R,read,dump,sha

PATH=R/'evidence/aux-limits.json'
GROUPS={'earlier_wiring':['U4'],'aligned_tabs':['U4','U6']}
RIGHT='SK624'
LEFT='SK426'


def case(row,rating,bounds,right,extra):
    r,l,m=rating
    loads=row['upper_W']
    near=sum(v for k,v in loads.items() if k in right)
    far=sum(v for k,v in loads.items() if k not in right)
    base={RIGHT:r*near+m*far,LEFT:l*far+m*near}
    result={}
    room={}
    for part,w in loads.items():
        side=RIGHT if part in right else LEFT
        path=bounds['case_K_W'][part]+bounds['contact_K_W'][part]+extra
        result[part]=bounds['air_C']+base[side]+path*w
        room[part]=(bounds['temperature_limit_C']-result[part])/w
    return dict(index=row['index'],line_V=row['line_V'],mode=row['mode'],power_W=loads,
            bank_W={RIGHT:near,LEFT:far},rise_K=base,junction_C=result,remaining_K_W=room)


def screen(rows,bounds,right,rating,extra=0.,reference=None):
    a=[case(z,rating,bounds,right,extra) for z in rows]
    if reference is not None:
        for row,rec in zip(rows,a):
            for k,v in rec['junction_C'].items():
                assert abs(row['temperatures_C'][reference][k]-v)<1.e-8
    hottest={k:max(a,key=lambda x:x['junction_C'][k]) for k in bounds['case_K_W']}
    margin={k:min(a,key=lambda x:x['remaining_K_W'][k]) for k in hottest}
    limit=bounds['temperature_limit_C']
    peak=max(a,key=lambda x:max(x['junction_C'].values()))
    over=[z['index'] for z in a if max(z['junction_C'].values())>limit]
    return dict(sink_transfer_K_W=rating,extra_per_part_K_W=extra,
           peak_C={k:v['junction_C'][k] for k,v in hottest.items()},
           margin_K_W={k:v['remaining_K_W'][k] for k,v in margin.items()},
           margin_index={k:v['index'] for k,v in margin.items()},
           at_most_air_C=limit+bounds['air_C']-max(peak['junction_C'].values()),peak=peak,
           exceeded_cases=len(over),exceeded_indices=over)


def run():
    data=read(PATH)
    b=data['totals']
    rows=data['rows']
    assert len(rows)==464 and b['air_C']==70 and b['temperature_limit_C']==97
    out=dict(electrical_hash=sha(PATH),rows=len(rows),unique_inputs=b['decks'],
        ambient_C=b['air_C'],limit_C=b['temperature_limit_C'],contact_K_W=b['contact_K_W'],
        junction_to_case_K_W=b['case_K_W'],cases={},hardware_verified=False,release=False)
    for mode,right in GROUPS.items():
        tests={}
        for name,base in b['limits_C'].items():
            s=screen(rows,b,right,base['sink_and_transfer_K_W'],0.,name if mode=='earlier_wiring' else None)
            if mode=='earlier_wiring':assert s['exceeded_cases']==base['above']
            tests[name]=s
        for extra in [.1,.25,.5,1.0]:
            tests['added_'+str(extra)]=screen(rows,b,right,[1,2,.5],extra)
        out['cases'][mode]=dict(SK624=right,SK426=sorted(set(b['case_K_W'])-set(right)),results=tests)
        print(mode,[(k,v['exceeded_cases'],round(max(v['peak_C'].values()),3)) for k,v in tests.items()])
        print('additional K/W',tests['target']['margin_K_W'])
    dump(E/'regulator-heat.json',out)


if __name__=='__main__':run()
