"""CB-030. Increase reserve trip voltage and include passive temperature drift."""
from functools import partial
from itertools import product
import json
import multiprocessing
import sys

from charge_ready import gain, measure, window, OPTIONS, DIODE_SHA, MODEL_SHA


def cases(sic, diode):
    # Include ±1% initial tolerance and an expanded drift allowance for the −25 to +85 °C fault sweep.
    for cap, bleed, bias, level, load in product(
            (552.7,567.3), (4559,4841), (2.04,2.1), (.135,4.27,13.5,22,42.7,85,135), (False,True)):
        yield sic,diode,'audio',None,cap,bleed,('tone',level,load,bias,bias,None,0,False)
    for temp,sign,phase,cap in product((-25,85),(-1,1),(90,270),(552.7,567.3)):
        yield sic,diode,'finite',temp,cap,4841,(sign,phase)
    for temp,leg,sign,phase in product((-25,85),'AB',(-1,1),(0,90,180,270)):
        a,b=(1.94,0) if leg=='A' else (0,1.94)
        yield sic,diode,'playing',temp,567.3,4559,('playing',phase,sign,a,b,leg,20,False)
    for a,b in ((2.1,2.1),(0,2.1),(2.1,0)):
        for delay in (100,1000,10000):
            yield sic,diode,'burst',None,552.7,4841,(135,delay,a,b)
    for temp,leg,sign,k in product((-25,85),'AB',(-1,1),(-.25,.25)):
        yield sic,diode,'charged',temp,552.7,4841,(leg,'quiet',sign,None,30,k,1)


def run(spec):
    attempts=[]
    for solver in ('', OPTIONS, '.options itl4=180 gmin=3e-12', '.options itl4=220 gmin=3e-13'):
        row=measure(spec,solver=solver,top_ohm=40400,finite_start=1.94)
        if row['completed']:
            break
        attempts.append(dict(options=solver,stopped=row.get('stopped',[])))
    row['attempts_before_completion' if row['completed'] else 'attempts']=attempts
    return row


if __name__=='__main__':
    work=list(cases(*sys.argv[1:3]))
    if '--resume' in sys.argv:
        rows=json.loads((gain.MODULE/'results/ready-margin.json').read_text())['rows']
        assert len(work)==len(rows)
    else:
        with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=1) as pool:
            rows=pool.map(run,work,chunksize=1)
    for settings in ('.options itl4=350 gmin=1e-10', '.options itl4=350 gmin=1e-12 reltol=.0015',
                     '.options itl4=350 gmin=3e-11', '.options itl4=350 gmin=2e-12 trtol=4'):
        missing=[i for i,row in enumerate(rows) if not row['completed']]
        if not missing:
            break
        with multiprocessing.get_context('spawn').Pool(min(5,len(missing)), maxtasksperchild=1) as pool:
            repeat=partial(measure,solver=settings,top_ohm=40400,finite_start=1.94)
            updated=pool.map(repeat,[work[i] for i in missing],chunksize=1)
        for i,row in zip(missing,updated):
            row['attempts']=rows[i].get('attempts',[])
            row['attempts'].append(dict(options=settings,stopped=row.get('stopped',[])))
            rows[i]=row
    out=dict(diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,window_V=window(40400),
             test_start_V=1.94,assumed_extra_isolation_pF=2,rows=rows)
    (gain.MODULE/'results/ready-margin.json').write_text(json.dumps(out,indent=1,default=float)+'\n')
