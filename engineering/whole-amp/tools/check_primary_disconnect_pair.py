"""Trip two series primary actuators under bypass faults, including welded main contacts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
import numpy as np

from check_bypass_short_outage import LOSS
from check_ht_precharge import AMP, simulate
from check_screen_start_clamp import SHA, read_model

SIM=AMP/'simulation'
# Effective AC interruption after a trip. These include an assumed control
# delay, contact parting and the residual arc interval. They are not nameplate times.
DELAYS={'healthy':(.012,.020),'K1_weld':(None,.020),'K2_weld':(.012,None),
        'slow_survivor':(None,.040),'both_weld':(None,None)}


def replay(nominal,phase,warm,model,limit,loads,trip=None,mode='both_weld',offsets=None):
    hz=60 if nominal==120 else 50
    restored=LOSS+.050 if warm else 0
    end=restored+.16
    if offsets is None:
        offsets=DELAYS[mode]
    start=restored+trip if trip is not None else None
    opened=[start+x for x in offsets if x is not None] if start is not None else []
    def contacts(deck):
        old='Rprimary '+('switched' if warm else 'line')+' core '
        assert deck.count(old)==1
        feed=old.split()[1]
        extra=''
        for idx,(src,dst,offset) in enumerate(((feed,'break1',offsets[0]),('break1','break2',offsets[1]))):
            at=start+offset if start is not None and offset is not None else None
            drive='1' if at is None else f'PWL(0 1 {at} 1 {at+.0001} 0)'
            extra+=f'Vkc{idx} kc{idx} 0 {drive}\nSk{idx} {src} {dst} kc{idx} 0 mains_contact\n'
        # A welded final HT bypass stays closed across the whole warm interruption.
        if warm:
            import re
            deck,n=re.subn(r'^Vallow command 0 .*$', 'Vallow command 0 1',deck,flags=re.M)
            assert n==1
        extra+='.model mains_contact SW(Ron=.030 Roff=1G Vt=.5 Vh=.03)\n'
        return deck.replace(old,'Rprimary break2 core ').replace('.end',extra+'.end')
    def measure(t,i,f):
        after=t>=restored
        cut=min(opened) if opened else None
        recent=(t>=cut-1/f)&(t<cut) if cut is not None else after
        return dict(max_A=float(max(abs(i[after]))),last_cycle_A=float(max(abs(i[t>end-1/f]))),
                    peak_prior_cycle_A=float(max(abs(i[recent]))),
                    i2t_A2s=float(np.trapezoid(i[after]**2,t[after])))
    d=simulate((nominal,phase,680.,3.,'closed'),end=end,guard_model=model,winding_trip_A=limit,
               restart=dict(lost_s=LOSS,restore_s=restored,load_ohm=loads) if warm else None,
               bank_factor=1.2,film_factor=1.1,line_scale=1.1,contact_ohm=.5,
               supply_change=contacts,primary_probe=measure)
    return dict(trip_after_return_s=d['winding_trip_s'],effective_cut_after_return_s=
                min(opened)-restored if opened else None,winding_Arms=d['max_1cycle_A'],
                main_final_V=d['main_final_V'],screen_peak_V=d['screen_max_V'],primary=d['primary'])


def case(job,model,limit,loads):
    nominal,phase,warm=job
    free=replay(nominal,phase,warm,model,limit,loads)
    trip=free['trip_after_return_s']
    assert trip is not None
    modes={mode:replay(nominal,phase,warm,model,limit,loads,trip,mode)
           for mode in DELAYS if mode!='both_weld'}
    modes['both_weld']=free
    for mode,v in modes.items():
        assert (v['primary']['last_cycle_A']<1e-5)==(mode!='both_weld')
    return dict(mains_V=nominal,phase_deg=phase,warm=warm,modes=modes)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model')
    model=read_model(p.parse_args().model)
    limit=json.loads((SIM/'short-outage-trip.json').read_text())['effective_late_Arms']
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']['playing_load']
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(partial(case,model=model,limit=limit,loads=loads),
                           product((120,220),(0,90),(False,True))))
    (SIM/'primary-disconnect-pair.json').write_text(json.dumps(dict(checkpoint='CB-292',
        late_winding_Arms=limit,actuation_s=DELAYS,model_sha256=SHA,rows=rows,
        scope='Loaded ideal-switch interruption timing, CB-283 transformer. Core saturation, coil kinetics, arcing and restrike are excluded.',
        hardware_verified=False),indent=1)+'\n')
