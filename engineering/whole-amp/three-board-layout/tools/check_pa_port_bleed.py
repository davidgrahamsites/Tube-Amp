"""Separate the monitor's DC bias from rail-loss motion and test the native R927 bleed."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
from unittest.mock import patch

from check_pa_mute_edges import measure
import check_pa_tracking_clamp as tracking


def fault(job):
    models, bleed, ref, collapse, delay, sign, stop, step = job
    row = measure((models,sign,collapse,delay,.1,0,stop,step),
                  port_bleed_ohm=bleed,sense_ref_V=ref)
    return dict(bleed_ohm=bleed, sense_ref_V=ref, **row)


def audio(job):
    models, nominal, hz, sign, cap = job
    pa = tracking.pa
    bleed = nominal*(1+.02*sign)
    def corner(*args):
        deck = tracking.circuit(tracking.feedback(*args),'tracking',models,130)
        return pa.replace_line(deck,'RBLEED port 0 1meg',f'RBLEED port 0 {bleed}')
    with patch.object(pa,'capacitor_corner',corner):
        row = pa.measure((*models[:3],True,2,'both',300,hz),capacitor=(10,sign,cap,267,.02515))
    return {**row, "nominal_ohm": nominal, "actual_ohm": bleed, "frequency_Hz": hz, "corner": sign, "cap_uF": cap}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav199','pnp'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    models=(args.sic,args.us1g,args.bav199,args.pnp)
    jobs=[(models,1e6,v,collapse,0,1,1.2,.05) for v,collapse in product((0,2.5),(False,True))]
    # Resistance on its high side gives less DC return to ground. The two
    # feedback extremes are independent of the bleed tolerance in this check.
    jobs += [(models,nom*1.02,2.5,True,delay,sign,1.2,.05)
             for nom,delay,sign in product((820000,680000,470000),(0,.5,2),(-1,1))]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(fault,jobs))
    eligible=[r['bleed_ohm'] for r in rows if r['bleed_ohm']<1e6 and
              max(x['receiver_peak_V'] for x in rows if x['bleed_ohm']==r['bleed_ohm']
                  and x['command_delay_us']<=.5)<.7]
    if not eligible:
        raise ValueError('No candidate met the modeled onset and 0.5 us controls')
    # Keep the least loading among trial values that have at least 10 mV of
    # numerical guardband. Report every result against the original 0.700 V limit.
    candidates=sorted(set(eligible),reverse=True)
    chosen=next((val for val in candidates if max(r['receiver_peak_V'] for r in rows
                 if r['bleed_ohm']==val and r['command_delay_us']<=.5)<=.69),min(candidates))
    nominal=round(chosen/1.02)
    with ProcessPoolExecutor(max_workers=3) as pool:
        refined=list(pool.map(fault,[(models,chosen,2.5,True,delay,sign,8,.025)
                                    for delay,sign in product((0,.5,2),(-1,1))]))
        tones=list(pool.map(audio,product([models],[nominal],(20,1000,20000),(-1,1),(11.25,13.75))))
    receipt=dict(checkpoint='CB-216',selected_for_test_ohm=nominal,rows=rows,refined=refined,tones=tones,
                 physical_detector_timing_verified=False,layout_adopted=False)
    (Path(__file__).resolve().parents[2]/'simulation/pa-port-bleed.json').write_text(json.dumps(receipt,indent=1)+'\n')
