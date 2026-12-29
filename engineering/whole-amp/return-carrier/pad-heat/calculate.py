"""Compare the selected pattern with four reference treatments. One thread. No board generation or installed temperature."""
import os
for name in ('OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import hashlib
import json
from pathlib import Path
import sys
import network
import patterns

HERE=Path(__file__).resolve().parent
PLAN=HERE/'options.json'
OUT=HERE/'evidence/results.json'


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def compare():
    assert __debug__
    inputs=[PLAN,Path(__file__),Path(patterns.__file__),Path(network.__file__)]
    signatures=lambda:{p.name:digest(p)for p in inputs}
    refs=signatures()
    d=json.loads(PLAN.read_text())
    layouts=dict(patterns.layouts(d))
    geo={k:patterns.dimensions(d,v)for k,v in layouts.items()}
    cases={}
    for test,option in d['tests'].items():
        config={**d['base'],**option}
        cases[test]={k:network.response(d,t,config)for k,t in layouts.items()}
        r={key:v['local_K_W']for key,v in cases[test].items()}
        print(test,' '.join(f'{a:.4f}'for a in r.values()),flush=True)
        assert r['ti_cap']<r['ends_32']<r['ends_16']
        assert r['ti_cap']<r['selected']<r['ends_16']
    diff=[abs(cases['fine'][n]['local_K_W']-cases['normal'][n]['local_K_W'])for n in layouts]
    assert max(diff)<.12 and refs==signatures()
    return dict(inputs=refs,release=False,hardware_verified=False,scope='T05 U2 local conduction only',
        geometry=geo,cases=cases,max_mesh_change_K_W=max(diff),full_power_W=1.,
        order=list(layouts),note='Results apply to drawing variants. Use footprint.py to identify the live source.')


def match(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k,v in a.items():match(v,b[k])
    elif isinstance(a,list):
        for x,y in zip(a,b,strict=True):match(x,y)
    elif isinstance(a,float):assert abs(a-b)<1.e-7,(a,b)
    else:assert a==b


if __name__=='__main__':
    data=compare()
    if '--save'in sys.argv:
        OUT.write_text(json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+'\n')
    match(data,json.loads(OUT.read_text()))
