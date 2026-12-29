"""Size the independent raw monitor feed and replay the powered trip and reset."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from check_preamp_local_cut import SIM

HD=SIM.parents[1]/'component-selection/heater-divider-rating'
sys.path.insert(0,str(HD/'tools'))
import reset_recovery as reset


def monitor_wave(vin,resistance,step):
    circuit,end=reset.deck('trip')
    assert circuit.count('VIN IN 0 320\n')==1
    circuit=circuit.replace('VIN IN 0 320\n',f'VIN IN 0 {vin}\n')
    for ref,nodes in [('RFEED1','IN FEED1'),('RFEED2','FEED1 FEED2'),('RFEED3','FEED2 MON')]:
        old=f'{ref} {nodes} 22000\n'
        assert circuit.count(old)==1
        circuit=circuit.replace(old,f'{ref} {nodes} {resistance:.8g}\n')
    sp=reset.sp
    sp.cmd('set ngbehavior=psa')
    sp.load(circuit)
    sp.cmd('save v(out) v(mon) v(vr) i(vled)')
    sp.cmd(f'tran {step} {end} 0 {step}')
    t=np.asarray(sp.vector('time'))
    result=dict(input_V=vin,each_feed_ohm=resistance,step_s=step,deck_sha256=sha256(circuit.encode()).hexdigest(),
                full_transient=bool(len(t) and t[-1]>=end-1e-9))
    if result['full_transient']:
        out,mon,ref,led=[np.asarray(sp.vector(key)) for key in ('v(out)','v(mon)','v(vr)','i(vled)')]
        assert all(np.isfinite(x).all() for x in (t,out,mon,ref,led))
        active=led>=.0005
        rising=np.flatnonzero(active[1:]&~active[:-1])+1
        falling=np.flatnonzero(~active[1:]&active[:-1])+1
        result.update(trip_output_V=out[rising].tolist(),reset_output_V=out[falling].tolist(),
                      min_monitor_V=float(min(mon)),min_ref_V=float(min(ref)),peak_LED_A=float(max(led)))
    else:
        result['last_time_s']=float(t[-1]) if len(t) else 0.
    sp.cmd('destroy all')
    return result


def main():
    budget=json.loads((HD/'results/monitor-budget.json').read_text())
    required=budget['fixed_load_bound_A']+budget['LED_max_A']+.000095
    rlo,rhi=27000*.95,27000*1.05
    corners=[]
    for count in (2,3):
        for resistors in product((rlo,rhi),repeat=count):
            current=(550.-8.)/sum(resistors)
            corners.append(dict(working_resistors=count,ohms=resistors,current_A=current,
                peak_each_W=max(current**2*r for r in resistors),
                peak_each_V=max(current*r for r in resistors)))
    by_count={str(n):{key:max(r[key] for r in corners if r['working_resistors']==n)
                      for key in ('current_A','peak_each_W','peak_each_V')} for n in (2,3)}
    minimum=(320.-8.4)/(3*rhi)
    floor=8.4+required*3*rhi
    assert floor<300 and minimum>required and by_count['2']['current_A']<.015
    assert by_count['2']['peak_each_W']<3 and by_count['3']['peak_each_W']<1.5
    cases=[(320,22000,20e-6)]
    cases.extend((v,r,s) for v,r in ((300,rhi),(320,rhi),(550,rlo)) for s in (20e-6,5e-6))
    waves=[monitor_wave(*case) for case in cases]
    baseline=json.loads((HD/'results/reset-trip.json').read_text())
    assert abs(waves[0]['trip_output_V'][0]-baseline['trip'][0]['output_V'])<.01
    result=dict(checkpoint='CB-343',hardware_verified=False,
        part_family='Vishay CPF3, 27.0 kohm, 0.1%, 25 ppm/K',part='CPF327K000BEE14',
        minimum_all_loads_A=required,minimum_feed_320_A=minimum,
        minimum_intact_string_ohm=3*rlo,monitor_lower_allocation_V=8.,
        surplus_over_required_at_320_A=minimum-required,minimum_raw_for_full_allocation_V=floor,
        surplus_over_required_at_300_A=(300-8.4)/(3*rhi)-required,
        maximums=by_count,maximum_shunt_550_W=8.4*by_count['3']['current_A'],
        assumed_ambient_C=70,rated_each_at_70_W=3,
        maximum_element_temperature_estimate_C=70+50*by_count['2']['peak_each_W'],
        open_feed_A=0,waves=waves,
        part_catalog_url='https://www.mouser.co.uk/en/ProductDetail/Vishay-Dale/CPF327K000BEE14?qs=sGAEpiMZZMsPqMdJzcrNwoMVoLRhO46JqSpb3736a8vox%252B3VRSNNSw%3D%3D',
        sources=['https://www.vishay.com/docs/31021/cpf.pdf','https://www.ti.com/lit/ds/symlink/lm4040-n.pdf'],
        scope='Five percent total installed resistance allowance, including initial tolerance, temperature and drift. '
              'Current endpoint comparisons include fixed, LED and minimum shunt currents simultaneously. '
              'The open string removes this monitor. CB-338 has independent 24 V power and a separate series switch. '
              'A failed-open part and its pads can see the full raw voltage. The resistor appears in the distributor catalog and its code matches '
              'the manufacturer coding table. Domestic supply and mounted dissipation remain open. '
              'The imposed output ramp starts with a powered monitor. It tests logic transitions, not power-up or a protected output.')
    (SIM/'preamp-monitor-feed.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
