"""Replay warm CB-198 average loads through a coupled 372FX reference supply."""
from typing import NamedTuple
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from math import sqrt
from pathlib import Path
import subprocess
import sys

import numpy as np

import spice_runtime as sp

AMP=Path(__file__).resolve().parents[1]
LOADS=AMP/'simulation/audio-rail-currents.json'
WARM_HEATER_A=4.3815
# CB-008 allowances for four PA-bank divider chains and four capacitor leakages.
# VREC already supplies the 470k + 470k PA input divider.
BANK_OVERHEAD_A=310*sum(1/r for r in (360000,324490,308490,309690))+.000604*4


class Winding(NamedTuple):
    pri1_ohm: float
    pri2_ohm: float
    ht_full_ohm: float
    heater_ohm: float
    ht_half_noload_V: float
    bias_noload_V: float
    heater_noload_V: float
    ht_rated_A: float


# Manufacturer factory electrical drawings. Resistance is specified at 20 °C.
WINDINGS = {
    '372FX': Winding(4.541,4.902,116.4,.054,320.5,50.13,6.835,.173),
    '372HX': Winding(3.652,3.968,77.16,.046,325.4,50.00,6.923,.230),
    '372JX': Winding(1.957,2.141,49.74,.037,314.6,52.17,6.782,.288),
}


def rectifier_deck(currents, nominal, scale, rscale, trim, model="372FX"):
    hz=60 if nominal==120 else 50
    peak=nominal*scale*sqrt(2)
    # Hammond gives full 120 V primary winding resistances. Scale each to 110/120
    # turns for the 220 V series configuration. DCR of those taps is unpublished.
    w=WINDINGS[model]
    primary=(w.pri1_ohm*w.pri2_ohm/(w.pri1_ohm+w.pri2_ohm) if nominal==120
             else (w.pri1_ohm+w.pri2_ohm)*110/120)
    half=w.ht_full_ohm/2
    tap_fraction=w.bias_noload_V/w.ht_half_noload_V
    leg=[('t','p_tap','0','bias_tap',w.bias_noload_V,half*tap_fraction),
         ('a','p_high','bias_tap','hv_a',w.ht_half_noload_V-w.bias_noload_V,half*(1-tap_fraction)),
         ('b','p_low','0','hv_b',-w.ht_half_noload_V,half),
         ('h','p_heat','0','heater',w.heater_noload_V,w.heater_ohm)]
    net=f"""CB-198 warm main supply
.options method=gear maxord=2 reltol=.0002 abstol=1n
Vline line 0 DC {-peak} SIN(0 {peak} {hz} 0 0 -90)
Rprimary line core {primary*rscale}
"""
    for key,out,ref,node,rating,dcr in leg:
        ratio=rating/nominal
        net+=f'E{key} {out} {ref} core 0 {ratio}\nV{key} {out} s_{key} 0\n'
        net+=f'R{key} s_{key} {node} {dcr*rscale}\nF{key} core 0 V{key} {ratio}\n'
    net+=f"""Rheater heater 0 {6.3/WARM_HEATER_A}
.model hvrect D(Is=5n Rs=.05 N=1.8 Bv=1000 Ibv=5u Cjo=15p Tt=2u)
D3 hv_a da hvrect
D4 da main hvrect
D5 hv_b db hvrect
D6 db main hvrect
C29 main mid 220u
C30 mid 0 220u
R501 main mid 220k
R502 mid 0 220k
Rch main choke 75
Lch choke screen 8
C26 screen 0 50u
R35 screen pre 10k
C25 pre 0 50u
C13 pre 0 50u
R17 pre early 10k
C12 early 0 50u
R506 screen href 220k
R507 href 0 39k
C505 href 0 47u
R40 bias_tap bias_k 1k
D7 bias_raw bias_k hvrect
C28 bias_raw 0 10u
R39 bias_raw bias_filter 4.7k
C27 bias_filter 0 10u
R38 bias_filter bias 22k
Rtrim bias bias_min {max(.001,trim)}
R503 bias_min 0 33k
"""
    # Grid-source current is signed: positive I delivered from bias supply
    # means current leaves BIAS_OUT to supply the driven grid-return network.
    for source,rail,i in [('plate','main',currents['plate']),('screen','screen',currents['screen']),
                          ('pre','pre',currents['pre']),('bank','main',currents['pa']+BANK_OVERHEAD_A),
                          ('grid','bias',currents['bias'])]:
        net+=f'I{source} {rail} 0 {i}\n'
    return net+'.end\n'


def solve(job):
    index,nominal,scale,rscale,trim,maxstep,*model=job
    case=json.loads(LOADS.read_text())['rows'][index]
    currents={k:v['mean_A'] for k,v in case['currents'].items()}
    text=rectifier_deck(currents,nominal,scale,rscale,trim,*model)
    sp.load(text)
    nodes=['v(main)','v(screen)','v(pre)','v(bias)','v(heater)','v(href)','i(va)','i(vb)','i(vt)','i(vline)','v(core)','i(lch)']
    sp.cmd('save '+' '.join(nodes))
    # Start from the negative-peak DC operating point. Allow the warm bias and
    # preamp filters to settle. This is not the physical turn-on sequence.
    sp.cmd(f'tran {maxstep} 12.0 11.7 {maxstep}')
    t=np.asarray(sp.vector('time'))
    if t[-1]<12-1e-9:
        raise ValueError(('truncated',job,t[-1],sp.logs[-4:]))
    g=11.90+np.arange(20000)/200000
    results={}
    rms=lambda a:float(np.sqrt(np.mean(a*a)))
    for n in nodes:
        w=sp.vector(n)
        a=np.interp(g,t,w)
        prior=np.interp(g-.1,t,w)
        results[n]=dict(mean=float(np.mean(a)),minimum=float(min(a)),maximum=float(max(a)),
                        rms=rms(a),previous_mean_delta=float(a.mean()-prior.mean()))
    current=-np.interp(g,t,sp.vector('i(vline)'))
    hz=60 if nominal==120 else 50
    volts=nominal*scale*sqrt(2)*np.sin(2*np.pi*hz*g-np.pi/2)
    return dict(audio_index=index,mains_V=nominal,hz=hz,line_fraction=scale,
                copper_multiplier=rscale,trim_ohm=trim,max_step_s=maxstep,signals=results,
                primary_real_W=float(np.mean(volts*current)),primary_VA=nominal*scale*rms(current))


def child(job):
    proc=subprocess.run([sys.executable,__file__,'--one',json.dumps(job)],capture_output=True,text=True,timeout=90)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-1200:])
    return json.loads(proc.stdout.splitlines()[-1])


def main():
    # Adjust once at idle and nominal 120 V. Preserve that pot setting for every
    # subsequent operating point, frequency, winding resistance and line case.
    low=0.; high=50000.
    ends=[child([0,120,1,1,r,4e-5]) for r in (low,high)]
    if not ends[0]['signals']['v(bias)']['mean']>-40>ends[1]['signals']['v(bias)']['mean']:
        raise ValueError('Grid bias outside trim span')
    for _ in range(10):
        mid=(low+high)/2
        if child([0,120,1,1,mid,4e-5])['signals']['v(bias)']['mean']>-40:
            low=mid
        else:
            high=mid
    trim=(low+high)/2
    hot=1+.00393*(80-20)
    jobs=[[i,m,s,r,trim,4e-5] for i,m,s,r in product(range(4),(120,220),(.90,1.,1.10),(1.,hot))]
    jobs += [[1,m,1.,1.,trim,2e-5] for m in (120,220)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(child,jobs))
    (AMP/'simulation/main-winding-supply.json').write_text(json.dumps(dict(
        checkpoint='CB-198',heater_nominal_A=WARM_HEATER_A,bank_overhead_A=BANK_OVERHEAD_A,
        trim_endpoints=ends,rows=rows,physical_verified=False),indent=1)+'\n')


if __name__=='__main__':
    if sys.argv[1:2]==['--one']:
        print(json.dumps(solve(json.loads(sys.argv[2])),allow_nan=False))
    else:
        main()
