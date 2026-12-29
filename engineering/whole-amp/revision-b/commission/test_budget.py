"""Compare the saved grid allocation with exact source currents and correlated meter errors."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import pin_budget as budget
import test_pins as source

E=source.E
IDLE=E/'idle-synthetic.json'
GRID=E/'grid-faults.json'


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def common(digest):
    return dict(idle_sha256=digest,source='Synthetic network only',common_basis='Assumed 12 to 13 uA for arithmetic',
      same_interval=True,all_other_paths_bounded=True,includes_common_probe=True,positive_common_uA=[12.,13.])


def sides():
    count=0
    wide=0.
    for r,s,m,b,i,j,h in product([217800,220000,222200],[1485,1515],[1.e7,250.e6,1.e9],
                        [-44.,-38.,-30.],[0.,.02,2.],[0.,1.,2.,5.],[0.,.1]):
        p=source.reading(b,i,j,h,r,s,m)
        for dp,db in product([-.05,.05],repeat=2):
            rec=dict(bus_V=[b+db-.05,b+db+.05],pin_V=[p+dp-.05,p+dp+.05],
                return_ohm=[217800,222200],stop_ohm=[1485,1515],meter_ohm=[m*.99,m*1.01],mask_uA=h+.001)
            bounds,intrinsic,meter=budget.loaded(rec)
            load=-p*1.e6/m
            for real,(lo,hi) in [(i+j+load,bounds),(i+j,intrinsic),(load,meter)]:
                assert float(lo)-1.e-8<=real<=float(hi)+1.e-8,(real,lo,hi)
            wide=max(wide,float(bounds[1])-load-(i+j))
            count+=1
    return count,wide


def boundary():
    n=0
    for limit in [2,16,20]:
        L=Fraction(limit)
        delta=Fraction(1,10**18)
        for a,b,result in [(L,L,'within'),(L,L+delta,'unresolved'),(L-delta,L+delta,'unresolved'),
                             (L+delta,L+2*delta,'above')]:
            v=budget.classify(a,b,limit)
            assert v['comparison']==result
            assert Fraction(v['lower_uA'])<=a and b<=Fraction(v['upper_uA'])
            n+=1
    return n


def faults(idle,meta):
    d=meta['idle_sha256']
    cases=[dict(meta,idle_sha256='1'*64),dict(meta,same_interval=False),dict(meta,all_other_paths_bounded=False),
       dict(meta,includes_common_probe='true'),dict(meta,source='unknown'),dict(meta,common_basis='pending'),
       dict(meta,extra=0)]
    for key in meta:cases.append({k:v for k,v in meta.items() if k!=key})
    for bad in [[-1.,1.],[4.,3.],[True,1.],[3.],None,[float('nan'),5.]]:
        cases.append(dict(meta,positive_common_uA=bad))
    for m in cases:
        try:budget.check(idle,m,d)
        except ValueError:continue
        raise AssertionError(m)
    with TemporaryDirectory() as folder:
        a=Path(folder)/'idle.json'
        b=Path(folder)/'common.json'
        a.write_bytes(IDLE.read_bytes())
        b.write_text(json.dumps(meta))
        valid=budget.read(a,b)
        assert valid['common_sha256']==digest(b)
        b.write_text('{"source":"A","source":"B"}')
        try:budget.read(a,b)
        except ValueError as err:assert 'Repeated field' in str(err)
        else:raise AssertionError('Duplicate key accepted')
        a.write_bytes(IDLE.read_bytes()+b'\n')
        b.write_text(json.dumps(meta))
        try:budget.read(a,b)
        except ValueError as err:assert 'match' in str(err)
        else:raise AssertionError('Wrong source accepted')
    return len(cases)+2


def control(m):
    # No positive leakage. A meter alone draws current on the negative bias system.
    p=source.reading(-38.,0.,0.,0.,220000,1500,m)
    data=dict(bus_V=[-38.,-38.],pin_V=[p-1.e-8,p+1.e-8],return_ohm=[220000]*2,stop_ohm=[1500]*2,
              meter_ohm=[m,m],mask_uA=0.)
    (lo,hi),internal,meter=budget.loaded(data)
    return dict(ohm=m,pin_V=p,probe_uA=float(meter[0]),result=budget.classify(lo,hi,2))


def build():
    idle=json.loads(IDLE.read_text())
    assert idle==source.example()
    grid=json.loads(GRID.read_text())
    assert grid['dose_uA']==[2,2,16] and len(grid['sweep'])==21
    assert grid['release'] is False and grid['hardware_verified'] is False
    info=common(digest(IDLE))
    report=budget.check(idle,info,info['idle_sha256'])
    assert [d['comparison'] for d in report['comparison'].values()]==['within','above','within','within']
    runs=[control(m) for m in (1.e7,1.e8,2.5e8,1.e9)]
    assert [r['result']['comparison'] for r in runs]==['above','within','within','within']
    cases,over=sides()
    sources=[IDLE,GRID,Path(__file__),Path(budget.__file__),Path(budget.pins.__file__),Path(source.__file__)]
    return info,dict(hardware_verified=False,release=False,physical_tests=0,synthetic=True,example=report,probe_only=runs,
        interval_cases=cases,largest_excess_uA=over,boundaries=boundary(),invalid=faults(idle,info),
        hashes={v.name:digest(v) for v in sources})


if __name__=='__main__':
    assert sys.argv[1:] in (['--check'],['--write'])
    info,row=build()
    for p,data in [(E/'common-synthetic.json',info),(E/'grid-budget.json',row)]:
        text=json.dumps(data,indent=1,allow_nan=False)+'\n'
        if sys.argv[1]=='--write':p.write_text(text)
        assert p.read_text()==text
    assert budget.read(IDLE,E/'common-synthetic.json')['comparison']==row['example']['comparison']
    print(row['interval_cases'],row['boundaries'],row['invalid'],row['example']['comparison'])
