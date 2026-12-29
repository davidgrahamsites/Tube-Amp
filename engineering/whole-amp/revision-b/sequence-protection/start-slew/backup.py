"""Retest only the three failed charged faults with a separate gate shunt and a stuck-high driver."""
import json
from math import log
from isolated import E
from trip import jobs,trial

def proof():
    # A fixed bleed must first allow 5 V with 9.4 V drive and 10 uA adverse leakage.
    minimum=5/((9.4-5)/31500-10e-6)
    slowest_allowed=150e-6/(79.2e-9*log(5/3))
    best=1/(1/minimum+1/28500)
    assert best>slowest_allowed
    # An independent shunt also withstands one shorted charging resistor in this arithmetic.
    injection=11/14250+10e-6
    floor=105*injection
    fall=105*79.2e-9*log((11-floor)/(3-floor))
    extra=10e-9/(3/105-injection)
    assert floor<.1 and fall+extra<12e-6
    return dict(bleed_min_ohm=minimum,parallel_min_ohm=best,needed_max_ohm=slowest_allowed,
                injection_A=injection,floor_V=floor,fall_s=fall,extra_s_typ=extra,
                stored_J=.5*79.2e-9*11**2,shunt_peak_A_envelope=11/95)
def cases():
    for p in jobs():
        if p['fault']=='bothOpen':yield dict(p,backup=True)
if __name__=='__main__':
    rows=[trial(p) for p in cases()]
    print(proof())
    for r in rows:print(r['case']['law'],r['drive_low_to_100uA_us'],r['current_150us_A'],r['switch_peak_W'])
    for r in rows:r['shunt_command_to_100uA_us']=r.pop('drive_low_to_100uA_us')
    (E/'backup.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
