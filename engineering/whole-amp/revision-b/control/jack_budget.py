"""Keep three trial loads separate. Compare both U5 tolerance corners before applying the selected pair."""
from pathlib import Path
import sys
import json
from hashlib import sha256
from unittest.mock import patch

import pickup_budget as budget
from pickup_budget import E,feed,trial,feeds

JACK_A=.012
PICKUP_A=budget.RAW_A
CONTROL_A=budget.LOGIC_A
BASE=feed.reservoir_delivery.compare


def sha(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def fixed(folder,i):
    # Record the unrounded current for both U5 resistor tolerances in the legacy model.
    # Move no raw load onto the regulator or onto the winding return.
    checks=[]
    def read(case,*,u5_feed_ohm):
        v=BASE(case,u5_feed_ohm=u5_feed_ohm)
        assert u5_feed_ohm==18.2
        by={r['tolerance']:r for r in v['rows']}
        assert set(by)=={.05,.08}
        ip=[(11.4-r['U5_input_min_V'])/(20*(1+tol)) for tol,r in sorted(by.items())]
        vo=[r['present']['U5_input_min_V'] for tol,r in sorted(by.items())]
        assert abs(ip[1]-ip[0])<1.e-10 and vo[1]<vo[0]
        checks.append(dict(current_A=ip,legacy_input_V=vo))
        return v

    def add(*args,**kw):
        kw['raw_positive_A']+=PICKUP_A+JACK_A
        return budget.BASE(*args,**kw)

    row=trial.DATA[i]
    proof=folder/f'current-{i}.json'
    # The solver contract includes a result cache. Recover the matching current proof on replay.
    work=folder/str(i)
    if not proof.exists() and work.exists():
        for p in work.glob('bank-*.json'):p.unlink()
    work.mkdir(exist_ok=True)
    with patch.object(feed,'revised',add),patch.object(feed.reservoir_delivery,'compare',read):
        data=trial.run_case(row,work,esr=.120,inc=CONTROL_A)
    z=data['row']
    if checks:
        proof.write_text(json.dumps(dict(deck=z['digest'],checks=checks[-1]),allow_nan=False))
    measure=json.loads(proof.read_text())
    assert measure['deck']==z['digest']
    u=measure['checks']
    assert abs(u['legacy_input_V'][1]-z['U5_input_V'])<1.e-10
    assert z['raw_A']==row['raw_A'] and z['added_A']==row['added_A']==CONTROL_A
    assert z['digest']!=row['digest'] and z['KCL_A']<1.e-5
    return dict(z,prior_raw_A=z['raw_A'],index=i,raw_A=z['raw_A']+PICKUP_A+JACK_A,
        pickup_raw_A=PICKUP_A,jack_raw_A=JACK_A,original=row['digest'],esr=data['load']['after'][3],
        U5_reconstruction=u,delivered_load=data['load']['demand'])


def run(folder):
    sources=[__file__,budget.__file__,trial.__file__,trial.a.__file__,trial.a.bridge.__file__,
        feed.__file__,feed.reservoir_delivery.__file__,feeds.__file__,trial.SRC,E/'bank-screen.json']
    hashes={Path(p).name:sha(p) for p in sources}
    cache=folder/('jack-budget-'+sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()[:16])
    cache.mkdir(exist_ok=True)
    old=json.loads((E/'bank-screen.json').read_text())['cases']
    assert len(old)==len(trial.DATA)==464
    order=sorted(range(len(old)),key=lambda i:old[i]['row']['pos_V'][0])
    records={}
    for ix,i in enumerate(order):
        assert old[i]['old']==trial.DATA[i]['digest']
        z=fixed(cache,i)
        assert old[i]['esr']==z['esr']
        records[i]=z
        if ix%32==0 or ix==len(order)-1:
            print('jack',ix+1,min(r['pos_V'][0] for r in records.values()),
                max(r['rms_A'] for r in records.values()),sum(not r['checks']['positive_voltage'] for r in records.values()),flush=True)
    rows=[records[i] for i in range(len(old))]
    out=feeds.sweep(rows)
    s=out['snapshots'][15]
    assert s['pair']=='3.00 screened' and s['U5']=='8.2 screened'
    assert all(abs(r['U5_reconstruction']['current_A'][1]-b['logic_A'])<1.e-10
               for r,b in zip(rows,out['selected'],strict=True))
    receipt=dict(hardware_verified=False,release=False,hashes=hashes,rows=rows,regulated=out['selected'],selection=s,
        method='Apply 12 mA on the positive raw rail for J4 in addition to 10 mA for restart. Preserve the extra 10 mA through U5 for the controller and protection. Keep the previous clock allowance. Recompute the two legacy U5 currents and require agreement with the reconstruction from minimum headroom. No startup, converter ripple, enable or fault sequence.')
    (E/'jack-budget.json').write_text(json.dumps(receipt,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
