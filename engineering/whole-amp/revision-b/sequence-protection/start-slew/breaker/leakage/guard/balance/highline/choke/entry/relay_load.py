"""Add one bypass relay to the existing LMZ14201H rail and LRS-75-24 budget."""
from pathlib import Path
from hashlib import sha256
import json
from math import isclose

HERE=Path(__file__).resolve().parent
AMP=next(p for p in HERE.parents if p.name=='whole-amp')
SLEW=next(p for p in HERE.parents if p.name=='start-slew')
RIDE=SLEW/'supervisor/duplex/ride'
FEED=AMP/'aux-supply/results/primary-coil-budget.json'
CONTROL=AMP/'revision-b/evidence/control-24.json'
LIGHT=AMP/'simulation/return-contact-drive.json'

def read(path):
    return json.loads(path.read_bytes())

def budget():
    history=read(FEED)
    saved=read(RIDE/'evidence/power.json')
    load=read(CONTROL)
    lo,hi=history['reed_feed_V']
    assert history['buck']=='TI LMZ14201H' and history['checkpoint']=='CB-291'
    def cold(r):
        return r*.90*(1-.00393*25)
    base=sum(hi/cold(r) for r in (150,150,500))
    assert isclose(base,history['reed_coils_A'])
    one=hi/cold(150)
    power=hi*one
    supply=power/.8
    margin=lo-.30-9*(1+.004*60)
    assert isclose(margin,history['hot_pickup_margin_V'])
    assert margin>.40
    nominal=next(row for row in load['scenarios'] if row['name']=='input allowance')['states']
    assert len(saved['states'])==len(nominal)==6
    watts,amps=saved['planning_limits_W_A'][1]
    assert abs(watts-30.72)<1e-6 and abs(amps-1.28)<1e-6
    states=[]
    for row,initial in zip(saved['states'],nominal):
        v=row['V']
        assert isclose(row['base_W'],initial['total_W'])
        old=row['third_drive']
        assert isclose(old['W'],v*old['A'])
        total=old['W']+.020*v+supply
        states.append(dict(V=v,contactors=row['contactors'],before_W=old['W'],pilot_W=.020*v,
                           added_W=supply,total_W=total,total_A=total/v,
                           spare_W=watts-total,spare_A=amps-total/v))
    assert min(v['spare_A'] for v in states)>.10
    assert min(v['spare_W'] for v in states)>2
    light=read(LIGHT)['dc']['additional_source_W']
    # Assign the whole input allowance for the dry audio contacts to output.
    # This intentionally overstates their demand on the buck converter.
    upper=history['output_W']+light+power
    paths=[FEED,CONTROL,LIGHT,RIDE/'evidence/power.json']
    return dict(sources={str(p.relative_to(AMP)):sha256(p.read_bytes()).hexdigest() for p in paths},
                new_reserve_A=.020,pickup_margin_V=margin,rail=[lo,hi],new_coil_A=one,
                cold_ohm=cold(150),coil_W=power,added_W=supply,
                buck_A=upper/lo,buck_W=upper,buck_loss_W=upper*.25,
                prior_W=max(r['before_W']for r in states),new_W=max(r['total_W']for r in states),
                max_A=max(r['total_A']for r in states),min_spare_A=min(r['spare_A']for r in states),
                min_spare_W=min(r['spare_W']for r in states),states=states,
                thermal_verified=False,drive_verified=False,hardware=False)
