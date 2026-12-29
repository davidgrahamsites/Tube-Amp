"""Keep identical case names distinct across fixed-tone and pairing comparisons."""
from pathlib import Path
import leg_review as trial
from leg_review import v,sha

LEVELS=(0,30,35)


def summary(cases):
    assert len(cases)>0
    rows=[]
    for name,record in cases.items():
        item=trial.check(record)
        assert item['name']==record['case']
        rows.append(dict(item,name=name))
    bill=v.account.budget_cases(rows)
    checks=bill['scenarios']
    assert len(checks)==12 and len({(x['rail_V'],x['right_enabled'],x['unmodeled_W'])for x in checks})==12
    for z in checks:
        vdc=z['rail_V']
        def current(q):
            return z['pvcc_A']+z['analog_and_protection_A']+q['filter_A']+(q['demand_W']+z['unmodeled_W'])/vdc
        peak=max(rows,key=current)
        assert abs(current(peak)-z['peak']['A'])<1.e-11
        assert z['peak']['test']==peak['name']
        z['under']={str(k):sum(current(x)<=bill['available_A']+k*.001 for x in rows)for k in LEVELS}
        assert z['under']['0']==len(rows)-z['over']
    z=max(checks,key=lambda x:x['peak']['A'])
    def conditions(key,operation=max):
        a=operation(rows,key=lambda q:q[key])
        return dict(name=a['name'],value=a[key])
    keys=('demand_W','peak_A','rms_leg_A','coil_W','choke_pair_W','switch_pair_W','error_W')
    return dict(total=len(rows),limits_A={str(k):bill['available_A']+.001*k for k in LEVELS},
        within={str(k):sum(z['under'][str(k)]for z in checks)for k in LEVELS},
        branch_cases=len(rows)*len(checks),worst=z,peaks={k:conditions(k)for k in keys},
        minimum=conditions('margin_V',min),pass_voltage=sum(x['margin_V']>=0 for x in rows),
        budget=bill,inputs={p.name:sha(p)for p in map(Path,[__file__,v.__file__,trial.__file__])})
