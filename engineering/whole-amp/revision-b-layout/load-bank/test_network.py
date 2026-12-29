"""Cross-check series strings with direct currents. Count endpoint classes without permutations."""
from itertools import combinations_with_replacement
from math import isclose
import json
import numpy as np
from fixture import make,OUT


def endpoint(row):
    n=row['series']
    m=row['parallel']
    state=row['state']
    a,b=row['per_part_min_ohm'],row['per_part_max_ohm']
    intact=m-(state!='intact')
    short=n-1 if state=='short' else None
    regular=np.array([i*b+(n-i)*a for i in range(n+1)])
    faults=[0.]if not short else [1/(i*b+(short-i)*a)for i in range(short+1)]
    # Test the shortened string and every intact string. Permutations have identical current.
    count=0
    maximum=np.zeros(4)
    for target in ([n,short]if short else [n]):
        rest=intact-int(target==n)
        cases=combinations_with_replacement(regular,rest)
        groups=np.fromiter((sum(1/r for r in p)for p in cases),float)
        if target==n:
            groups=np.add.outer(groups,faults).ravel()
        for high in range(target):
            for r in [a,b]:
                branch=high*b+(target-1-high)*a+r
                v=np.sqrt(row['held_W']/(groups+1/branch))
                current=v/branch
                other=groups*v
                assert np.max(np.abs(v*(current+other)-row['held_W']))<1.e-10
                amps=row['held_V']/branch
                maximum=np.maximum(maximum,[current.max()**2*r,amps**2*r,current.max()*r,amps*r])
                count+=len(groups)
    for key,v in zip(('held_W_part_W','held_V_part_W','held_W_part_V','held_V_part_V'),maximum):
        assert isclose(row[key],v,rel_tol=1.e-11)
    return count


def interior(row):
    rng=np.random.default_rng(6012)
    a,b=row['per_part_min_ohm'],row['per_part_max_ohm']
    m,n=row['parallel'],row['series']
    x=rng.uniform(a,b,(1000,m,n))
    x[0,:,:]=a
    x[1,:,:]=b
    if row['state']=='short':x[:,0,0]=0.
    elif row['state']=='open':x=x[:,1:,:]
    branch=x.sum(axis=2,keepdims=True)
    load=1/(1/branch).sum(axis=1,keepdims=True)
    assert np.isclose(load.min(),row['min_ohm']) and np.isclose(load.max(),row['max_ohm'])
    for mode,volts in [('held_W',np.sqrt(load*row['held_W'])),('held_V',row['held_V'])]:
        heat=(volts/branch)**2*x
        assert np.max(heat)<=row[mode+'_part_W']+1.e-10
        assert np.allclose(heat.sum(axis=(1,2),keepdims=True),volts**2/load,atol=1e-9,rtol=0)
        assert np.max(volts*x/branch)<=row[mode+'_part_V']+1.e-10
    return len(x)


if __name__=='__main__':
    d=make()
    assert d==json.loads(OUT.read_text())
    fixed=[q for q in d['comparisons'] if q['held_W']==60]
    counts=[endpoint(q) for q in fixed]
    print('test_network.py',len(fixed),sum(counts),'endpoint classes',
          sum(map(interior,d['comparisons'])),'mixed trials',flush=True)
