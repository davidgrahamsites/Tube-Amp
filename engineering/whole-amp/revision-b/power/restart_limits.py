"""Quantify pickup error, open contacts and the proposed independent return converter."""
from itertools import product
import json
from hashlib import sha256
from pathlib import Path
import pickup_check as paths
import restart

E=paths.E
old=restart.old
HIGH_LIMIT=1.50
RETURN_LIMIT=.90
NOM=1.65
CHIPS=('ADS131M06','ADS131M08')
BUDGET=10.
FS=4000


def indicated(v,corner):
    return NOM+old.K*old.adc_for_rail(v,corner)


def band(samples):
    values=list(samples)
    return min(values),max(values)


def corners(limit):
    cases=list(old.corners())
    assert len(cases)==64 and old.REF==NOM
    bounds=band(old.rail_from_indication(y,t) for t in cases for y in [-limit,limit])
    quiet=band(indicated(0,t) for t in cases)
    opened=band(NOM+old.K*(vo-leak*rl*gain) for rh,rl,gain,ref,vo,leak in cases)
    differential=band(old.adc_for_rail(y,t) for t in cases for y in [-550,550])
    assert -1.2<differential[0]<differential[1]<1.2
    assert max(map(abs,quiet))<limit
    # True zero must pass even under opposing errors. A broken cable can read as the pedestal.
    possible=band(old.rail_from_indication(limit,t) for t in cases)
    return dict(limit_V=limit,zero_V=quiet,open_V=opened,open_can_look_low=opened[0]<=limit,
                endpoints_V=bounds,largest_always_low_positive_V=possible[0],adc_extremes_V=differential)


def power():
    supply=json.loads((E/'restart.json').read_text())['supply']
    vin=supply['raw_min_V']
    assert abs(vin-16.03285811716554)<1e-9
    # TI ADS131M06 and ADS131M08 section 6.5. Use maximum tabulated currents.
    # SPI idle, oscillator disabled. Extra reference, interface, clock and supervisor budget is assumed.
    six={'high':5.9+.70,'low':3.1+.36}
    eight={'high':7.7+.9,'low':4.1+.47}
    rows=[]
    for mode in ('all high','mixed','all low'):
        rail='high' if mode=='all high' else 'low'
        bias='low' if mode=='all low' else 'high'
        parts={'rail_pair':2*six[rail],'return_watch':eight[rail],'bias':six[bias],
               'rail_buffers':20*.028,'bias_buffers':5*1.50,'other_allowance':5.}
        amps=sum(parts.values())
        watts=amps*3.3/1000
        current=amps*3.3/(.75*vin)+.4
        rows.append(dict(mode=mode,parts_mA=parts,sum_mA=amps,estimate_W=watts,input_mA=current,
                         min_efficiency=watts*1000/((BUDGET-.4)*vin),spare_mA=BUDGET-current,
                         additional_3V3_mA=(BUDGET-current)*.75*vin/3.3))
    assert rows[0]['spare_mA']<0<rows[1]['spare_mA']
    clock=4096000
    fs=clock/2/512
    assert fs==8192000/2/1024==FS
    # 24 bit word assumption. Status + one word per channel + one integrity word.
    bits=24*(3*(2+6)+2+8)
    return dict(min_source_V=vin,nominal_V=3.3,current_budget_mA=BUDGET,rows=rows,frame_bits=bits,
               ideal_bits_per_s=bits*fs,us_at_8192k=bits/8.192,period_us=1e6/fs,
               high_start_us=2648/8.192,low_start_us=1624/4.096)


def cuts(proposal):
    # Observe storage returns directly against a separate, monitored system reference.
    # No assumption that the other end of the broken power lead remains at ground.
    net={**proposal['edges'],'return watch reference':('W0','RETURN')}
    for p in paths.CAPS:
        net['sense '+p+'.2']=(p+'.2','W'+p)
    singles=[[k] for k in net]
    plugs=[r['open'] for r in proposal['tests'] if len(r['open'])>1]
    plugs.append(['sense '+p+'.2' for p in paths.CAPS])
    detail=[]
    for opened in singles+plugs:
        blind=paths.lost(net,opened)
        unguarded=[]
        for p in blind:
            lo=paths.reachable(net,p+'.2',opened)
            reference=paths.reachable(net,'RETURN',opened)
            bank=next(n for n,g in enumerate(paths.STORAGE,1) if p in g)
            hi=paths.reachable(net,p+'.1',opened)
            high_seen=any(lane+str(bank) in hi and lane+'0' in reference for lane in ('A','B'))
            if not ('W'+p in lo and high_seen and 'W0' in reference):
                unguarded.append(p)
        assert not unguarded,(opened,unguarded)
        detail.append(dict(open=opened,needs_separate_return=blind,unobserved=unguarded))
    # A single physical incident that removes BOTH the power and the sense path at the capacitor body.
    # Its sensing lead can still reach RETURN. A lead check cannot see behind an inaccessible terminal.
    excluded=[dict(cap=p,example='Common end breaks behind both contacts. External return remains grounded.')
              for p in paths.CAPS]
    return dict(single=len(singles),group=len(plugs),cases=detail,common_end_exclusions=excluded)


def run():
    proposal=json.loads((E/'monitor-paths.json').read_text())['proposal']
    high=corners(HIGH_LIMIT)
    low=corners(RETURN_LIMIT)
    assert high['open_can_look_low'] and not low['open_can_look_low']
    h,l=high['endpoints_V'],low['endpoints_V']
    vmax=max(abs(h[0]-l[1]),abs(h[1]-l[0]))
    assert vmax<5
    # A counterexample to keeping the old 4 V allowance at BOTH terminals.
    old_span=corners(4)['endpoints_V']
    assert old_span[1]-old_span[0]>5
    return dict(hardware_verified=False,release=False,limits_V=[HIGH_LIMIT,RETURN_LIMIT],high=high,low=low,
        prior_double_window_V=old_span[1]-old_span[0],max_between_endpoints_V=vmax,
        counts=cuts(proposal),budget=power(),sources=json.loads((old.SIM/'residual-monitor.json').read_text())['manufacturer_sources'],
        assumptions='Common reference integrity, independent terminals, full configuration checks, DC measurement and valid settled frames. No proof of an internal contact, divider fault withstand or isolation.',
        digests={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),E/'monitor-paths.json',
             E/'restart.json',Path(old.__file__),Path(paths.__file__)]})


if __name__=='__main__':
    x=run()
    (E/'monitor-range.json').write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
    print(x['max_between_endpoints_V'],x['counts']['single'],x['budget']['rows'][1]['input_mA'])
