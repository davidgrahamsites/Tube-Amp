"""Reuse independent source solutions from the other end of the saved board order. Scratch cache only."""
from pathlib import Path
from time import process_time
from platform import machine
import sys
import numpy as np
from influence import HERE,E,sha,read,dump,Model,Conditions,check,pads


def compare(x,y):
    assert x['tag']==y['tag'] and x['ref']==y['ref'] and x['heat_at']==y['heat_at']
    assert abs(x['balance_W'])<2.e-8 and x['residual']<1.e-8
    assert max(abs(np.asarray(x['lands_K_W'])-y['lands_K_W']))<1.e-5
    for key in x['board']:
        ref=x['board'][key]
        other=y['board'][key]
        assert ref['patch_shape']==other['patch_shape']
        assert abs(ref['max_K_W']-other['max_K_W'])<1.e-6
        assert max(abs(np.array(ref['patch_K_W'])-other['patch_K_W']))<2.e-5
    for target in ('sink_K_W','chip_K_W'):
        assert max(abs(x[target][k]-v) for k,v in y[target].items())<1.e-6


def run(folder):
    path=folder/'influence'
    files=[HERE/f for f in ['mesh.py','solid.py','exchange.py','assembly.py','influence.py']]
    files.extend([E/'fit.json',E/'thermal-stack.json',E/'regulator-heat.json'])
    keys={p.name:sha(p) for p in files}
    model=Model(folder,1.,Conditions())
    names,probe=pads(model)
    paths=[path/(tag+'-'+ref+'.json') for tag,ref in names]
    assert len(names)==430 and len(set(paths))==len(names)
    first=next(i for i,p in enumerate(paths) if not p.exists())
    assert first>=20
    started=process_time()
    for i in [0,first//2,first-3]:
        source=read(paths[i])
        assert source['inputs']==keys
        q=check(model,*names[i],probe)
        q['board']={k:dict(r,patch_shape=list(r['patch_shape'])) for k,r in q['board'].items()}
        compare(q,source['result'])
        print('response_jobs.py',machine(),'match',names[i],process_time()-started,flush=True)
    count=0
    for i in reversed(range(first+10,len(paths))):
        p=paths[i]
        if p.is_file():continue
        # Avoid the active forward writer. The normal solve verifies the full reciprocity matrix.
        if paths[i-10].is_file():break
        result=check(model,*names[i],probe)
        extra=dict(machine=machine(),index=i,source=sha(Path(__file__)))
        assert keys=={x.name:sha(x) for x in files}
        tmp=p.with_suffix('.partial')
        dump(tmp,dict(inputs=keys,result=result,cache=extra))
        assert not p.exists()
        tmp.replace(p)
        count+=1
        if count%10==1:print('response_jobs.py',count,names[i],process_time()-started,flush=True)
    print('response_jobs.py finished',count,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
