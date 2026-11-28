"""CB-040. Screen the capacitance of the regulated RECOM charger at the mixer."""
from itertools import product
import json
import multiprocessing
import sys

from charge_ready import measure, gain, OPTIONS, MODEL_SHA, DIODE_SHA


def cases(sic,diode):
    # A near-zero isolation corner supplies a sensitivity endpoint. The data sheet
    # specifies a maximum and typical value but no guaranteed minimum.
    for caps in ((.1,.1),(.1,20),(20,.1),(20,20)):
        for v,hot in product((.135,4.27,13.5,22,42.7,85,135),(False,True)):
            yield caps,(sic,diode,'audio',None,567.3,4559,('tone',v,hot,2.16,2.16,None,0,False))
        for t,s in product((-25,85),(-1,1)):
            for phase in (90,270):
                yield caps,(sic,diode,'finite',t,552.7,4841,(s,phase))
            for leg,coupling in product('AB',(-.25,.25)):
                yield caps,(sic,diode,'charged',t,552.7,4841,(leg,'quiet',s,None,30,coupling,1))
        for a,b in ((0,2.16),(2.16,0),(2.16,2.16)):
            yield caps,(sic,diode,'burst',None,552.7,4841,(135,100,a,b))


def run(job):
    caps,spec=job
    attempts=[]
    for solver in ('',OPTIONS,'.options itl4=180 gmin=3e-12','.options itl4=350 gmin=1e-10',
                   '.options itl4=350 gmin=1e-12 reltol=.0015','.options itl4=350 gmin=3e-11'):
        r=measure(spec,solver=solver,top_ohm=40400,finite_start=1.94,charged_start=2.16,charger_pf=caps)
        if r['completed']:
            break
        attempts.append(dict(solver=solver,diagnostics=r.get('stopped',[])))
    return dict(r,charger_pair_pF=caps,prior_attempts=attempts)


if __name__=='__main__':
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=1) as pool:
        rows=pool.map(run,cases(*sys.argv[1:3]),chunksize=1)
    data=dict(part='REM2A-123.3S',diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,rows=rows)
    (gain.MODULE/'results/regulated-island.json').write_text(json.dumps(data,indent=1,default=float)+'\n')
