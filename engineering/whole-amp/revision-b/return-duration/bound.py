"""Solve the two final 70 µm copper bounds. Both use the same cold path, fitted once per specimen."""
from pathlib import Path
import os
import resource
import json
import sys
from wire import Copper,split,HERE,sha,r,solve,HASH as CODES
from bracket import NOMINAL,UPPER,LOWER

HASH={**CODES,**{p.name:sha(p)for p in (Path(__file__),HERE/'bracket.py')}}


def bracket(q,cold,hot,transient):
    # Freeze the initial cold copper at the same route, independent of the later resistance stress.
    ref=Copper(*NOMINAL,1.)
    initial,_,_=ref(q,cold,hot,transient)
    before=q['copper']
    actual=Copper(*(UPPER if q['side'] else LOWER),1.)
    _,active,d=actual(q,cold,hot,transient)
    final=q['copper']
    for k in ('cold_before_ohm','cold_pair_ohm'):final[k]=before[k]
    final['nominal_at_80C_ohm']=list(NOMINAL)
    return initial,active,d


def run(folder,member):
    tag='bound-low' if member==1 else 'bound-high'
    q,fit,d=r.build(folder,'selected',member,'three',cg=784.,wire=bracket)
    print('bound.py',tag,fit['trim_ohm'],fit['transient'][:15],flush=True)
    obs=solve.measure(d,q,1200,18)
    for row in obs['loads']:split(q,row)
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print('bound.py done',tag,obs['levels'][0]['peak_V'],obs['minimum']['margin_V'],'peak RSS',rss,flush=True)
    assert rss<350000000 and HASH['bound.py']==sha(Path(__file__))
    rec=dict(name=tag,member=member,design='selected',request=q,fit=fit,steps=1200,cycles=18,
        inputs=HASH,results=obs,release=False,hardware_verified=False)
    (HERE/f'{tag}.json').write_text(json.dumps(rec,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':
    assert __debug__ and all(os.environ.get(k)=='1' for k in
       ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'))
    folder,member=sys.argv[1:]
    assert member in ('1','2')
    run(Path(folder),int(member))
