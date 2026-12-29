"""Rebuild only the held T05-G stability comparison."""
import argparse
import json
from itertools import product
from pathlib import Path
import numpy as np
import board
import solver
from analysis import THRESHOLDS, metrics, step

OUT=board.HERE/'evidence/results.json'
RAILS=((11.451,14.25),(15.75,15.72))


def inputs():
    files=[board.E/name for name in ['identity.json','geometry.json','fit.json','fine.json','seal.json']]
    files += [board.G/'board/T05_Return.kicad_pcb',board.G/'transitions/index.html',
              board.WHOLE/'revision-b/return-ripple/evidence/load.json',
              solver.PROBE/'loop_probe.py', board.WHOLE/'tools/spice_runtime.py']
    files += [board.HERE/name for name in ('board.py','solver.py','analysis.py','run_review.py')]
    return {str(p.relative_to(board.WHOLE)):board.digest(p) for p in files}


def run(path):
    print('T05-G stability-review run_review.py', flush=True)
    parts=board.board()
    stray=board.shunts(parts)
    lib,sha=solver.model(path)
    rows=[]
    checks=[]
    audio=[]
    for (va,vp),heavy,src in product(RAILS,(False,True),(100,1000000)):
        base=board.fixture(parts,stray,va,vp,src,heavy)
        key=dict(VA_V=va,VP_V=vp,heavy=heavy,source_ohm=src)
        ref=None
        for variant in ('G','feedback'):
            deck=board.trial(base,vp,variant,heavy)
            f,g=solver.audio(deck,lib)
            if variant=='G':
                ref=g
            else:
                delta=g/ref
                audio.append(dict(**key,points=len(f),
                       max_abs_dB=float(max(abs(20*np.log10(abs(delta))))),
                       max_abs_deg=float(max(abs(np.angle(delta,deg=True))))))
            for which in ('B','A'):
                args=(deck,lib,which)
                freq,z,bias,shift=solver.sweep(*args)
                m=metrics(freq,z)
                t,v,n=solver.transient(*args)
                s=step(t,v[n])
                print(variant,which,key,round(m['minimum_phase_deg'],3),
                      round(m['minimum_gain_dB'],3),round(s['peak_mV'],4),s['settle_us'],flush=True)
                row=dict(**key,variant=variant,unit=which,bias_V=bias,
                         max_DC_probe_shift_V=shift,loop=m,step=s)
                rows.append(row)
                if heavy and va==RAILS[0][0] and src==100:
                    fs,zs,_,_=solver.sweep(*args,ppd=400)
                    fa,za,_,_=solver.sweep(*args,alternate=True)
                    ts,vs,no=solver.transient(*args,step_ns=10)
                    q=step(ts,vs[no])
                    assert np.array_equal(freq,fa)
                    check=dict(**key,variant=variant,unit=which,fine=metrics(fs,zs),
                               inverse_pin=metrics(fa,za),step_10ns=q)
                    checks.append(check)
    bypass=board.trial(board.fixture(parts,stray,*RAILS[0],100,True),RAILS[0][1],'bypass',True)
    f,z,_,_=solver.sweep(bypass,lib,'B')
    return dict(board='T05-G',hold=True,release=False,files=inputs(),
                TI=dict(model='TLV9152 Rev. B',url=solver.URL,sha256=sha),
                method=dict(hz=[10,1e8],points_per_decade=100,temperature_C=25,
                            step_mV=10,edge_ns=20,max_step_ns=40,duration_us=161,
                            C6_pF=20,C9_pF=48,feedback=dict(Rf_ohm=499,Rleg_ohm=499,Cleg_nF=2.2),
                            screens=THRESHOLDS,area_pF=stray),
                rows=rows,checks=checks,audio=audio,bypass_47pF_low_heavy_100ohm=metrics(f,z))


def normalize(x):
    if isinstance(x,dict):
        return {k:normalize(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):
        return [normalize(v) for v in x]
    if isinstance(x,float):
        return float(f'{x:.9g}')
    return x


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--save',action='store_true')
    g.add_argument('--check',action='store_true')
    p.add_argument('--model',type=Path)
    a=p.parse_args()
    data=normalize(run(a.model))
    if a.save:
        OUT.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    else:
        assert data==board.read(OUT),'Rebuilt data differ from the saved comparison'
    print('Completed',len(data['rows']),'loop and step pairs')

