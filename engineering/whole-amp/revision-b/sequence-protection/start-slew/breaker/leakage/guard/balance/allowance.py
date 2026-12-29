"""Recalculate both 24 V limits with the pilot and bound threshold and timing errors."""
from pathlib import Path
from math import log,log10
import json
HERE=Path(__file__).resolve().parent
def costs():
    parent=json.loads((HERE/'../../../../supervisor/duplex/ride/evidence/power.json').read_text())
    watts,amps=parent['planning_limits_W_A'][1]
    rows=[]
    for row in parent['states']:
        v=row['V']
        def add(tag,ma):
            current=row[tag]['A']+ma/1000
            power=current*v
            return dict(A=current,W=power,spare_W=watts-power,spare_A=amps-current,ok=power<watts and current<amps)
        rows.append(dict(V=v,contactors=row['contactors'],run=add('third_drive',20),
                         cold=add('revised_trial',0),early=add('revised_trial',20)))
    assert len(rows)==6 and all(x[k]['ok']for x in rows for k in ('run','cold'))
    assert not all(x['early']['ok'] for x in rows)
    # Require the pilot to be off until bank charging is proved complete.
    held=18.508106-1-1.2-(150*.020+.5)/4.7
    ma=26
    demand=3.3*ma # typical primary current example, not a maximum
    remaining=held*20*.7-demand
    q=43e-9
    switching=q*10*1e6/39
    pulse_A=.029
    power=pulse_A**2*105
    drop=22.8*.020
    low=95*.20/25.2
    high=2*.029
    timing=[-93.1*rf*cf*log(1-threshold) for rf,cf,threshold in [(.99,.9,.48),(1.01,1.1,.52)]]
    assert 52<min(timing)<max(timing)<77
    return dict(states=rows,held_V=held,typical_gate_input_mW=demand,other_mW=remaining,
                peak_gate_example_mW=switching*1000,dc_gate_ohm=100000,extra_gate_mW=1.,
                illustrative_dV=q/110e-9,normal_high_W=power,low_drop_V=high,high_drop_V=low,
                timeout_us=timing,criterion_us=[52.,77.],dominant_period_us=41,
                hold_pC_per_mV=1.,max_nA_per_mV=1e3/15,common_mode_dB=20*log10(2.6/.001),
                carrier_orders=[dict(period_us=p,order=n,bridge_Hz=f,beat_Hz=abs(f-n*1e6/p))for p in (39,40,41)for f in (376000,400000,424000) for n in range(14,19)],
                held_error_V=drop*.007,period_us=40,minimum_input_W=held*.020)
if __name__=='__main__':print(json.dumps(costs(),indent=1))
