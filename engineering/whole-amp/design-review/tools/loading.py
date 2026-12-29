"""Scan possible extra high-winding capacitance. Do not assign an unknown terminal pair."""
from cmath import phase
from math import log10,degrees
from pathlib import Path
import json
import sys

from cb495_fixture import trial,fixture_hash,calibration_base
from native_checks import OUT


def sweep(deck):
    ac=trial.simulate((deck,((991,1000,100000),)))
    assert len(ac)==991 and all(k in ac for k in [1000,5000,10000,20000,100000])
    return {float(k):complex(v) for k,v in ac.items()}


def summary(d,original,cap,state):
    samples=sweep(d)
    normalized={f:20*log10(abs(v/original[f])/abs(samples[1000]/original[1000])) for f,v in samples.items()}
    worst=max(normalized,key=lambda hz:abs(normalized[hz]))
    return dict(added_pF=cap,spring=state,deck_sha256=fixture_hash(d),relative_1k_dB=20*log10(abs(samples[1000]/original[1000])),
        points=[dict(Hz=f,relative_dB=20*log10(abs(samples[f]/original[f])),
             normalized_to_1k_dB=normalized[f],phase_delta_deg=degrees(phase(samples[f]/original[f]))) for f in [1000,5000,10000,20000]],
        worst_absolute_normalized_at_Hz=worst,signed_change_at_worst_dB=normalized[worst])


def main(sic,tlv):
    base,source=calibration_base(sic,tlv)
    leg=json.loads((OUT/'return.json').read_text())['one_stage_leg_ohm']
    d=trial.set_gain(base,leg,20)
    d=trial.change(d,'R616 OUT_BUF OUT_AC 100.0','R616 OUT_BUF OUT_AC 560.0')
    ref=sweep(d)
    rows=[]
    for state,base in [('active',d),('muted',trial.muted(d))]:
        for cap in (0,100,500,1000,3000):
            test=base if not cap else trial.change(base,'.end',f'Ctrial port 0 {cap}p\n.end')
            r=summary(test,ref,cap,state)
            print(state,cap,[round(p['normalized_to_1k_dB'],4) for p in r['points']],round(r['signed_change_at_worst_dB'],3),flush=True)
            rows.append(r)
    result=dict(hardware_verified=False,model=source,
       method='991 points from 1 to 100 kHz at 100 Hz intervals. Compare JR1 per volt at J4 with active legacy spring and no added capacitor. Leave R909 fixed. R616 is 560 ohm throughout. Normalization subtracts only the 1 kHz change.',
       limits='An added lumped shunt from port to reference is a sensitivity test. It is not a measured capacitor across P to B. No internal capacitance network, saturation, clipping, wiring field coupling, expression control or PWM.',
       cases=rows)
    (OUT/'loading.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
