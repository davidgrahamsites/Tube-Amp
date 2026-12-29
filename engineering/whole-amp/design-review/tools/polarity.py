"""Separate the loose loaded winding from the assembled model. Reverse one model winding."""
from cmath import phase
from math import pi,degrees,sqrt
from pathlib import Path
import json
import sys

from cb495_fixture import calibration_base,trial,fixture_hash
from native_checks import OUT

POINTS=(82.4,440,1000,5000,10000,20000)
NODES=('pedal','tip','low','fp','fn','ex','induced','fx_return','mix_out','speaker','ot_4','nfb_node')


def evaluate(deck):
    sp=trial.sp
    sp.load(deck)
    try:
        sp.cmd('op')
        sp.cmd('save '+' '.join(f'v({key})' for key in NODES))
        response={}
        for hz in POINTS:
            sp.cmd(f'ac lin 1 {hz} {hz}')
            rec={name:complex(sp.vector(f'v({name})')[-1]) for name in NODES}
            assert abs(rec['pedal']-1)<1e-9
            rec['primary']=rec['fp']-rec['fn']
            rec['core']=rec['ex']-rec['fn']
            response[hz]=rec
        return response
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def compare(base,leg):
    signal=trial.set_gain(base,leg,20)
    # Reverse only the high side in the controlled-source representation.
    # The voltage and current equations must use the same signed coefficient for energy balance.
    reversed_deck=signal
    for tag in ('Eturns','Fload'):
        old,=[s for s in signal.splitlines() if s.startswith(tag+' ')]
        name,n=old.rsplit(' ',1)
        assert float(n)>0
        reversed_deck=trial.change(reversed_deck,old,name+' -'+n)
    normal=evaluate(signal)
    reverse=evaluate(reversed_deck)
    data=[]
    for hz in POINTS:
        left,right=normal[hz],reverse[hz]
        pair={}
        for key in ('low','primary','core','induced','fx_return','mix_out','speaker','ot_4','nfb_node'):
            ratio=right[key]/left[key]
            pair[key]=dict(magnitude_per_V=abs(left[key]),phase_deg=degrees(phase(left[key])),
                      reverse_to_normal=abs(ratio),phase_change_deg=degrees(phase(ratio)),
                      residual_fraction=abs(ratio-(1 if key in ('low','primary','core') else -1)))
        data.append(dict(Hz=hz,nodes=pair))
    return dict(normal_sha256=fixture_hash(signal),reversed_sha256=fixture_hash(reversed_deck),
                method='Reverse the sign of the high winding once in the ideal transformer representation. Keep voltage and reflected current consistent. Hold the speaker winding and global feedback fixed.',
                rows=data)


def loose(w,hz,probe_pf=0,probe_ohm=None):
    s=2j*pi*hz
    n=w['ratio']
    zl=1/(1/50000+s*(2.7e-9+probe_pf*1e-12)+(1/probe_ohm if probe_ohm else 0))
    reflected=(zl+w['high_r_ohm'])/n**2
    core=1/(1/(s*w['assumed_low_H'])+1/reflected)
    driven=core+w['low_r_ohm']+s*w['leakage_low_uH']*1e-6
    h=n*core/driven*zl/(zl+w['high_r_ohm'])
    # Independent current-balance check at the voltage across the magnetizing branch.
    emf=core/driven
    assert abs(1/driven-(emf/(s*w['assumed_low_H'])+n*h/zl))<1e-10
    return dict(Hz=hz,probe_pF=probe_pf,probe_ohm=probe_ohm,terminal_Vrms=.100,
                loaded_Vrms=.100*abs(h),terminal_gain=abs(h),model_phase_deg=degrees(phase(h)),
                driven_current_mArms=100/abs(driven),input_impedance_ohm=[driven.real,driven.imag],
                reflected_load_ohm=[zl.real/n**2,zl.imag/n**2])


def main(sic,tlv):
    base,source=calibration_base(sic,tlv)
    trial_data=json.loads((trial.SIM/'mable-filter-trial.json').read_text())
    winding=trial_data['winding']
    assert abs(sqrt(8000/8)/2-winding['ratio'])<1e-8
    result=compare(base,4990+trial_data['rows']['one_stage']['trimmer_ohm'])
    largest={name:max(row['nodes'][name]['residual_fraction'] for row in result['rows'])
             for name in result['rows'][0]['nodes']}
    print('Sign residuals',largest)
    result['max_relative_residual']=largest
    loading=[loose(winding,hz,pf,r) for hz in POINTS for pf,r in [(0,None),(12,1e7),(100,1e6)]]
    print('Loaded estimate',next(k for k in loading if k['Hz']==1000 and not k['probe_pF']))
    report=dict(hardware_verified=False,winding=winding,source=source,sign_control=result,
        loose=dict(load_ohm=50000,parallel_nF=2.7,points=loading),
        limits='Separate linear fixtures. Fixed 100 mV RMS terminal reference for the loose model. Hypothetical probe loads. No source capability, saturation, measured phasing or high-voltage probe approval. Sign control uses the old mixer and fixed global feedback.')
    (OUT/'polarity.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
