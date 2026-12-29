"""Reuse the five resistor drift profiles and audit control loading against the 4.75 V floor."""
from itertools import product
from math import log
import sys

import limits
import rearm

saved=sys.path[:]
try:
    sys.path.insert(0,str(limits.ROOT.parent))
    import envelope
finally:
    sys.path[:]=saved


def profiles():
    d=rearm.DEC['divider']
    req=rearm.DEC['requirements']
    t=rearm.DEC['carrier']['device_thresholds_V']
    delta=max(abs(T-d['reference_temperature_C']) for T in d['film_screen_C'])
    counts={}
    for name,(frac,fixed) in d['profile_additive_drift_fraction_and_ohm'].items():
        def resistors(side):
            r=d[side+'_ohm']
            tol=d['initial_tolerance_each_fraction']+delta*1e-6*d[side+'_TCR_ppm_per_K']+frac
            return [r+s*(tol*r+fixed) for s in (-1,1)]
        f,r=[],[]
        for a,b,e,i in product(resistors('top'),resistors('bottom'),(-.01,.01),d['sense_current_A']):
            f.append(t['fall']*(1+e)*(1+a/b)+i*a)
            r.append(t['rise']*(1+e)*(1+a/b)+i*a)
        saved=d['profile_results'][name]
        assert abs(min(f)-saved['falling_min_V'])<1e-12
        assert abs(max(r)-saved['rising_max_V'])<1e-12
        assert req['minimum_falling_trip_V']<min(f)<max(r)<req['maximum_rising_release_V']
        counts[name]=dict(corners=len(f),min_fall_V=min(f),max_rise_V=max(r),
                          max_tap_mA=5250/(min(resistors('top'))+min(resistors('bottom'))))
    return counts


def branches():
    old=envelope.PORTS[-1]
    new=(old[0],26100.,*old[2:])
    chain=envelope.stages()['active_us']
    fast=list(envelope.runs(new,envelope.reference(),chain))
    slow,=limits.sweep(hold=True)
    # Preserve the original high-threshold time test. Change only the endpoint
    # when calculating the added tests at the real control-logic floor.
    high=[dict(rail_V=v,pass_full=slow['full']>=v) for v in (4.743,4.557,4.52,4.5)]
    ramps=[]
    for stop,gbw,rate in product((4.52,4.50),(10.,1.,.01),(.1,1.,5.,20.)):
        row=dict(slow,old_max=stop,lead_V=slow['full']-stop)
        sample=limits.dynamics(row,gbw,rate)
        sample['stop_at_V']=stop
        sample['lead_after_20mV_us']=sample['bound_us']-20/rate
        ramps.append(sample)
    fast_ready=max(r['healthy_V'] for r in fast)
    assert fast_ready<4.73 and slow['ready']<4.73 and slow['full']>4.52
    assert all(r['lead_after_20mV_us']>0 for r in ramps if r['GBW_MHz']>=1.)
    assert high[0]['pass_full'] is False and all(r['pass_full'] for r in high[1:])
    assert max(r['permit_us'] for r in fast)<10
    return dict(direct=dict(top_ohm=26100,ready_V=fast_ready,
                min_full_V=min(r['full_OD_V'] for r in fast),step_V=fast[0]['step_V'],
                cases=len(fast),step_to_clear_us=max(r['permit_us'] for r in fast)),
                precision=slow,static_crossing=high,ramps=ramps)


def release():
    # V = I*t/C. Retain an explicit timing-capacitor leakage budget.
    delays=[cap*level/(amps+leak) for cap,level,amps,leak in
            product((15.2,16.8),(1.17,1.29),(.90,1.35),(-.05,.05))]
    # Explicit pulse width and static voltage checks on the RESET pull-up.
    pull=10200*1.01
    sink=5.25/(10200*.99)+30e-6
    source=(4.75/pull-30e-6)/(1/pull+1/99000)
    rise_us=50e-12/(1/pull+1/99000)*log(source/(source-3.675))*1e6
    assert sink<.002 and .25<.7 and source>3.675
    assert 12<min(delays)<max(delays)+.025+rise_us/1000<28
    return dict(CT_cases=len(delays),delay_ms=[min(delays),max(delays)],source_min_V=source,
                sink_max_mA=sink*1000,open_drain_rise_us=rise_us)
