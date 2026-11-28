"""CB-035. Screen the larger output-voltage interval of the LT1763 trial."""
from itertools import product
import json
import multiprocessing
import sys

from charge_ready import measure, gain, OPTIONS, DIODE_SHA, MODEL_SHA


def cases(sic, diode):
    for cap,bleed,v,h in product((552.7,567.3),(4559,4841),(.135,4.27,13.5,22,42.7,85,135),(False,True)):
        yield sic,diode,'audio',None,cap,bleed,('tone',v,h,2.16,2.16,None,0,False)
    for bank,s,t,k in product('AB',(-1,1),(-25,85),(-.25,.25)):
        yield sic,diode,'charged',t,552.7,4841,(bank,'quiet',s,None,30,k,1)
    for a,b,q in product((0,2.16),(0,2.16),(100,1000,10000)):
        if a or b:
            yield sic,diode,'burst',None,552.7,4841,(135,q,a,b)


def case(spec):
    previous=[]
    for option in ('',OPTIONS,'.options itl4=180 gmin=3e-12','.options itl4=350 gmin=1e-10',
                   '.options itl4=350 gmin=1e-12 reltol=.0015','.options itl4=350 gmin=3e-11'):
        row=measure(spec,solver=option,top_ohm=40400,charged_start=2.16)
        if row['completed']:
            break
        previous.append(dict(solver=option,diagnostics=row.get('stopped',[])))
    row['prior_incomplete_attempts']=previous
    return row


if __name__=='__main__':
    with multiprocessing.get_context('spawn').Pool(4,maxtasksperchild=1) as pool:
        rows=pool.map(case,cases(*sys.argv[1:3]),chunksize=1)
    result=dict(bias_V=2.16,diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,rows=rows)
    (gain.MODULE/'results/regulator-bias.json').write_text(json.dumps(result,indent=1,default=float)+'\n')
