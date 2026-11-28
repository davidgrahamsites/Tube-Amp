"""CB-101. Join the first surviving detector to a bounded current interruption and tail."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from math import expm1, log
import json

from raw_surge_sensor import measures
from output_thermal_budget import RESULTS, read


def charged(initial,raw,time_s,cap,resistance=855):
    return initial+(raw-initial)*(-expm1(-time_s/(resistance*cap)))


def check(args,resistance=855):
    raw,initial,source,start,delay_ms,tail_ms,cap=args
    conduct_s=(delay_ms+.1*tail_ms)*.001
    zero_s=(delay_ms+tail_ms)*.001
    deck=f"""PA charging after first latched veto
Vraw raw 0 {raw}
Vgain gain 0 PWL(0 1 {delay_ms}m 1 {delay_ms+.00001}m {0.1 if tail_ms else 0}
+ {delay_ms+tail_ms+.00002}m {0.1 if tail_ms else 0} {delay_ms+tail_ms+.00003}m 0)
Bfeed raw pin I=V(gain)*max(0,V(raw,pin)/{resistance})
Cbank pin 0 {cap} IC={start}
Roff pin 0 1e12
.tran 0 {zero_s+.001} 0 1u uic
.meas tran peak MAX V(pin)
.meas tran tail_charge INTEG I(Bfeed) FROM={delay_ms+.00001}m TO={zero_s+.0002}
.meas tran offcurrent FIND I(Bfeed) AT={zero_s+.0005}
"""
    v=measures(deck,('peak','tail_charge','offcurrent'))
    limit_s=resistance*cap*log((raw-start)/(raw-350))
    at_knee=charged(start,raw,delay_ms*.001,cap,resistance)
    return dict(raw_V=raw,initial_V=initial,detector=source,pin_at_veto_bound_V=start,
                delay_ms=delay_ms,tail_ms=tail_ms,latest_equivalent_full_current_s=limit_s,
                charge_room_after_delay_C=(350-at_knee)*cap,analytic_V=charged(start,raw,conduct_s,cap,resistance),**v)


if __name__=='__main__':
    remote=read('raw-surge-sensor')['timing']
    local=read('pin-surge-detector')['rows']
    cap=read('tight-cutoff')['rows'][0]['surviving_uF']*1e-6
    jobs=[]
    for raw,initial in product((440,475,550),(310,320)):
        # These are upper envelopes over all tested edge rates and parasitics.
        pin=max(r['PA_at_detect_V'] for r in local if (r['raw_V'],r['initial_V'])==(raw,initial))
        available={'PA pin only':pin}
        if raw>440:
            slow=max(r['since_edge_s'] for r in remote if r['final_V']==raw)
            available['raw only']=charged(initial,raw,slow,cap)
        available['both']=min(available.values())
        for (path,start),delay,tail in product(available.items(),(.5,2,10),(0,5)):
            jobs.append((raw,initial,path,start,delay,tail,cap))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(check,jobs))
    (RESULTS/'interruption-charge.json').write_text(json.dumps(dict(surviving_F=cap,rows=rows),indent=1)+'\n')
