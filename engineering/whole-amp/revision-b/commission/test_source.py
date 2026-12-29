"""Verify shared-sample crossing bounds independently using small exact state sets."""
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import product
from hashlib import sha256
import sys
import json
import bias_source as model

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'


def exhaustive():
    # Scale all integer edges by five. A strict difference can be met with
    # one fifth of a unit to spare for these tests with at most four samples.
    scale=5
    cases=0
    choices=0
    ranges=[(-3,-3),(-3,-2),(-2,-2),(-2,-1),(-1,-1),(-1,0),(0,0)]
    for delay in (1,2,3):
        for intervals in product(ranges,repeat=4):
            first=last=4
            firsts=[]
            for y in product(*(range(a*scale,b*scale+1) for a,b in intervals)):
                i=next((k for k,v in enumerate(y) if v>=0 or (k>=delay and v-y[k-delay]>=scale)),4)
                firsts.append(i)
            choices+=len(firsts)
            first=min(firsts)
            last=max(firsts)
            q=model.first_hit(list(intervals),delay,0,1)
            assert q['possible_index']==(None if first==4 else first)
            assert q['unavoidable_by_index']==(None if last==4 else last)
            cases+=1
    return cases,choices


def sample(nudge=1260000):
    meta=dict(source='Synthetic only',reference='Arithmetic zero',calibration='Synthetic error envelope',
        timing_basis='Test array at 4 kS/s',node='JP027.1',sample_Hz=4000,error_uV=50000,
        range_uV=[-50000000,5000000],synchronized=True,intact=True,within_range=True,settled_history=True)
    uv=[-38000000+(i//800)*nudge for i in range(1602)]
    body=['sample,source_uV']+[f'{k},{v}' for k,v in enumerate(uv)]
    return meta,'\n'.join(body)+'\n'


def invalid():
    meta,data=sample()
    bad=[dict(meta,source='none'),dict(meta,reference=''),dict(meta,error_uV=50001),
         dict(meta,error_uV=True),dict(meta,node='JP027.2'),dict(meta,node='JP027.3'),
         dict(meta,sample_Hz=32000),dict(meta,synchronized='true'),dict(meta,intact=False),
         dict(meta,within_range=False),dict(meta,settled_history=False),dict(meta,extra=0),
         dict(meta,range_uV=[0,-50000000]),dict(meta,range_uV=[-38050000,0])]
    for k in meta:bad.append({n:v for n,v in meta.items() if n!=k})
    for cfg in bad:
        try:model.parse(data,cfg)
        except ValueError:continue
        raise AssertionError(cfg)
    lines=data.splitlines()
    errors=[lines[1:],lines[:801],lines[:51]+lines[52:],lines[:14]+lines[13:],
        lines[:1]+['0,-38000000.1']+lines[2:],lines[:1]+['0,1e6']+lines[2:],lines[:1]+['0,0,0']+lines[2:]]
    for case in errors:
        try:model.parse('\n'.join(case),meta)
        except ValueError:continue
        raise AssertionError(case[:2])
    try:json.loads('{"node":1,"node":2}',object_pairs_hook=model.unique)
    except ValueError:pass
    else:raise AssertionError('Duplicate field accepted')
    return len(bad)+len(errors)+1


def build():
    meta,raw=sample()
    q=model.parse(raw,meta)
    b=q['absolute_or_change']
    assert b['possible_index']==800 and b['unavoidable_by_index']==1600
    assert b['first_certain_pair_or_level'] is None
    assert q['absolute_only']['comparison']=='below'
    with TemporaryDirectory() as directory:
        data=Path(directory)/'sample.csv'
        stamp=Path(directory)/'meta.json'
        data.write_text(raw)
        stamp.write_text(json.dumps(meta))
        check=model.read(data,stamp)
        assert check['capture_sha256']==sha256(data.read_bytes()).hexdigest()
        assert all(check[k]==v for k,v in q.items())
    records=[]
    for rise,expected in [(0,'below'),(1099999,'below'),(1100000,'unresolved'),(1200000,'unresolved'),
                           (1249999,'unresolved'),(1250000,'reached'),(1260000,'reached'),(1300000,'reached')]:
        doc=model.parse(sample(rise)[1],meta)
        assert doc['absolute_or_change']['comparison']==expected,(rise,doc)
        records.append(dict(step_uV=rise,**doc['absolute_or_change']))
    early=model.evaluate([-29950000]+[-38000000]*801)
    assert early['absolute_only']['unavoidable_by_index']==0 and early['request_by_index']==1
    tests,n=exhaustive()
    paths=[Path(__file__),Path(model.__file__)]
    return meta,dict(synthetic=True,hardware_verified=False,release=False,records=records,example=q,
        absolute_before_full_history=early,cases=tests,individual_histories=n,invalid=invalid(),
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in paths})


if __name__=='__main__':
    assert sys.argv[1:] in (['--write'],['--check'])
    meta,doc=build()
    for f,x in [('source-synthetic.json',meta),('source-comparison.json',doc)]:
        p=E/f
        raw=json.dumps(x,indent=1,allow_nan=False)+'\n'
        if sys.argv[1]=='--write':p.write_text(raw)
        assert p.read_text()==raw
    print(doc['cases'],doc['individual_histories'],doc['invalid'],doc['example']['absolute_or_change'])
