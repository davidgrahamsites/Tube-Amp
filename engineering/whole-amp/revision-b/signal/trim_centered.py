"""Recheck a centered high-frequency pair with the trial return settling path open.

A winding and measured timing pair belong together. Keep the calibration fixed through drift.
"""
import json
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
import fixed_trim as ft
from fixed_trim import rm,joint
import tune

# Reference winding only. Compare 1 nF plus 470 pF with the earlier 1.5 nF.
WINDING=6
C_FB=1470.e-12
C_G=820.e-12


def bridge(base,c,r):
    card,=[x for x in base.splitlines() if x.startswith('Ccouple ')]
    assert card.split()[:3]==['Ccouple','low','acin'] and len(card.split())==4,card
    assert base.count(card+'\n')==1
    assert c>=0 and r>0
    return base.replace(card+'\n',card+'\n'+
                        f'Rsetoff acin eqmid {r:.12g}\nCsetoff acin eqmid {c}p\n')


def small(x,ref):
    gain=rm.trial.low_level_gain(x)*.1/np.sqrt(2)
    trace=tune.transfer(x)
    delta=20.*np.log10(trace/ref)
    return dict(absolute_Vrms_1k=float(gain),normalized_delta_dB=list(map(float,delta)),
                max_normalized_dB=float(max(abs(delta))),change_at_20k_dB=float(delta[-1]),
                hash=rm.fixture_hash(x))


def loss(base):
    # Fit the original trim once. No recalibration while adding or closing the temporary path.
    d,leg,ref=rm.make(base)
    control=tune.transfer(d)
    cases=[]
    for pf,res in [(5,1.e10),(20,1.e10),(40,1.e10),(100,1.e10),(20,1.e7),(20,330)]:
        r=small(bridge(d,pf,res),control)
        print('branch',pf,res,r['absolute_Vrms_1k'],r['max_normalized_dB'],flush=True)
        cases.append(dict(pF=pf,resistance_ohm=res,result=r))
    # A stuck path raises the low cut. It does not force the filter input to zero.
    def ratio(f,r):
        x=2*np.pi*f*2.2e-6*r
        return x/np.hypot(1,x)
    load=1/(1/330.+1/48310.)
    predicted=ratio(1000,load)/ratio(1000,48310.)
    relative=cases[-1]['result']['absolute_Vrms_1k']/ref
    assert abs(relative-predicted)<.01,(relative,predicted)
    assert cases[-1]['result']['normalized_delta_dB'][0]<-6.
    assert max(x['result']['max_normalized_dB'] for x in cases[:-1])<.01
    return dict(start_Vrms=ref,leg_ohm=leg,stuck_ratio_1k=float(predicted),baseline_hash=rm.fixture_hash(d),
        Hz=tune.FREQ.tolist(),loaded=cases),control


def run(folder):
    data,d=ft.fixture(folder,WINDING)
    loading,ref=loss(d)
    base=bridge(d,20,1.e10)
    selected=data['cap_nominal'].copy()
    assert len(selected)==9 and selected[5]==1.5e-9
    selected[5:7]=C_FB,C_G
    deck,leg,vrms=rm.make(base,selected)
    nominal=small(deck,ref)
    print('nominal',leg,vrms,nominal['change_at_20k_dB'],nominal['max_normalized_dB'],flush=True)
    assert abs(vrms-rm.TARGET)<5.e-5
    cases=[]
    for hz,plan in [(20000,'tight'),(20000,'selected'),(20,'tight'),(1000,'tight')]:
        screen=ft.endpoints(selected,hz,ft.PLANS[plan][0])
        for edge,corner in enumerate(screen['extremes']):
            for n in ([1200,2400] if hz==20000 and plan=='tight' else [1200]):
                row=ft.test(folder,data,base,hz,plan,edge,corner,ft.BRIDGE_STEP,n)
                print('center',hz,plan,edge,n,row['result']['signed_margin_V'],flush=True)
                cases.append(row)
    assert len(cases)==10
    out=dict(hardware_verified=False,release=False,winding_index=WINDING,nominal=nominal,
        fixed_leg_ohm=leg,timing_pair_F=[C_FB,C_G],old_filter_connection=loading,
        method='Add an open ACIN to EQMID path with 20 pF and 10 gigohms for the new timing pair. The closed and other capacitance trials keep the original control trim. No proof of switch or capacitor performance.',
        plans=ft.PLANS,bridge_step_dB=ft.BRIDGE_STEP,rows=cases,
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(ft.__file__),
             Path(tune.__file__),Path(joint.__file__),Path(rm.__file__),joint.OUT/'joint-lc-6.json')})
    (joint.OUT/'trim-centered.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
