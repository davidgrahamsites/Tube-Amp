"""Report three frequencies with independently selected component endpoints and held trim."""
import json
import sys
from pathlib import Path
from itertools import product
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'signal'))
import leg_review as review

FREQ=(20,1000,20000)
DATA=review.FULL
OUT=HERE/'audio.json'


def group(rows):
    def span(k):
        z=[r[k]for r in rows]
        return [min(z),max(z)]
    return dict(tests=len(rows),passed=sum(x['margin_V']>=0 for x in rows),
                weakest=min(rows,key=lambda r:r['margin_V'])['name'],
                **{key:span(key)for key in ('voltage_Vpk','margin_V','trim_ohm','coil_W','choke_pair_W',
                'switch_pair_W','demand_W','rms_leg_A','peak_A','filter_A','error_W','final_cycle_change_V')})


def compute():
    data=review.read(DATA)
    assert not data['release'] and not data['hardware_verified']
    assert data['generator']==review.v.inputs()
    rows=data['cases']
    assert review.summary(rows)==data['values']
    values=data['values']
    requests={r['case']:r['request']for r in rows}
    expected=set(product(FREQ,(.5,.6,.7),(0,500,1000),(0,1)))
    assert len(rows)==len(expected)
    assert {(r['hz'],r['low'],r['pf'],r['side'])for r in requests.values()}==expected
    assert len({r['fit']['final']for r in rows})==54
    for r in rows:
        q=r['request']
        assert q['steps']==(2400 if q['hz']==20000 else 1200)
        assert r['limits_V']==data['limits_V'][str(q['hz'])]
    items=values['loads']
    grid={str(hz):group([r for r in items if requests[r['name']]['hz']==hz])for hz in FREQ}
    budget=values['budget']
    limit=budget['available_A']
    results=[]
    for setting in budget['scenarios']:
        rail=setting['rail_V']
        fixed=setting['pvcc_A']+setting['analog_and_protection_A']
        cases={r['name']:fixed+r['filter_A']+(r['demand_W']+setting['unmodeled_W'])/rail for r in items}
        assert abs(max(cases.values())-setting['peak']['A'])<1.e-12
        def over(step):return [k for k,v in cases.items()if v>limit+step*.001]
        assert len(over(0))==setting['over'] and len(over(30))==setting['over_plus_30mA']
        results.append(dict(rail_V=rail,other=setting['right_enabled'],extra_W=setting['unmodeled_W'],
              max_A=max(cases.values()),over={str(m):over(m)for m in [0,30,35]},
              current_A=cases,margin_35_A=limit+.035-max(cases.values())))
    assert len(results)==12
    trips=sum(len(t['over']['30'])for t in results)
    print('audio.py',sum(g['passed']for g in grid.values()),'voltage passes',trips,'above +30 mA',
          sum(len(t['over']['35'])for t in results),'above +35 mA')
    return dict(source_sha256=review.sha(DATA),reader=review.sha(Path(__file__)),
        groups=grid,limits_V=data['limits_V'],initial_A=limit,scenarios=results,release=False,
        hardware_verified=False,method='Separate endpoint selections per frequency. The transients use 1.35 V peak at the pedal and the same nominal 15 V averaged bridge. Vary the budget voltage only. Omit carrier power, heater or cabinet effects and device tolerances outside the stated cases.')


if __name__=='__main__':
    d=compute()
    if '--check'in sys.argv:assert d==json.loads(OUT.read_text())
    else:OUT.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
