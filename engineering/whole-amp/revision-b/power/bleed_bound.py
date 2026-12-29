"""Upper voltage comparison for both monitored rails with no credit for sensor discharge."""
from hashlib import sha256
from itertools import product
from math import log,sqrt,exp
from pathlib import Path
import json
import numpy as np
from bleed_cells import NOM,E
from bleed_tails import LIMIT,BIAS,RS

CAP=np.array([112.,50.])*1.e-6
J=2*BIAS/RS
FAULTS=('intact','string open','one short','link open','246k open','330k open')


def limits(fault):
    assert fault in FAULTS
    n=0 if fault=='string open' else 1/(NOM*(3 if fault=='one short' else 4)*1.08)
    g=n+1/(4*NOM*1.08)
    h=sum(1/(v*1.05) for v,k in [(246000,'246k open'),(330000,'330k open')] if fault!=k)
    k=0 if fault=='link open' else 1/(75*1.05)
    return np.array([g,h]),k


def matrix(d,k):
    return np.diag(d)+k*np.array([[1.,-1.],[-1.,1.]])


def upper(fault,v0):
    d,k=limits(fault)
    # Use the largest injection from up to two powered sensors at each node.
    # Drop all corresponding sinks. This raises the calculated voltage for v >= 0.
    z=max(J/d)
    assert 0<z<LIMIT
    lower=.8*CAP
    higher=1.2*CAP
    # The link term k*difference^2 can only add dissipation.
    g=matrix(d,k)
    root=np.sqrt(higher)
    lam=np.linalg.eigvalsh(g/np.outer(root,root))[0]
    assert 0<lam and np.linalg.eigvalsh(g-lam*np.diag(higher))[0]>-1.e-14
    # Clip v-z at zero. A negative neighbor cannot increase the clipped-state energy.
    scale=sqrt(sum(higher)/min(lower))
    time=log((v0-z)*scale/(LIMIT-z))/lam
    raw_time=log((v0-z)*sqrt(sum(higher)/lower[0])/(LIMIT-z))/lam
    assert abs(z+(v0-z)*scale*exp(-lam*time)-LIMIT)<1.e-10
    isolated=None
    if not k:
        isolated=max(log((v0-J/g0)/(LIMIT-J/g0))*c/g0 for g0,c in zip(d,higher,strict=True))
        assert isolated<time
    return dict(fault=fault,start_V=v0,min_uS=list(1.e6*d),min_link_S=k,offset_V=z,
        lower_rate_per_s=lam,scale=scale,both_upper_s=time,raw_upper_s=raw_time,isolated_direct_s=isolated)


def run():
    earlier=json.loads((E/'bleed-tails.json').read_text())
    assert earlier['min_limit_V']==LIMIT and earlier['bias_V']==BIAS
    q=[upper(f,v) for f,v in product(FAULTS,(480.,600.))]
    for group in earlier['connected']:
        test,=[r for r in q if r['fault']==group['fault'] and r['start_V']==480.]
        assert group['horizon_s'][1]<test['both_upper_s']
        if test['isolated_direct_s']:assert group['horizon_s'][1]<test['isolated_direct_s']
    # Independently solve endpoint circuits with selected sensing loads.
    checked=0
    worst=0.
    for r in q:
        d,k=limits(r['fault'])
        for a,b,t,na,nb in product((.8,1.2),(.8,1.2),(.95,1.05),(0,1,2),(0,1,2)):
            picked=np.array([na,nb])/RS
            c=CAP*np.array([a,b])
            g=matrix(d+picked,k*1.05/t)
            final=np.linalg.solve(g,BIAS*picked)
            rt=np.sqrt(c)
            rates,vectors=np.linalg.eigh(g/np.outer(rt,rt))
            coeff=vectors.T@(rt*(r['start_V']-final))
            limit=r['isolated_direct_s'] or r['both_upper_s']
            check=final+(vectors@(coeff*np.exp(-rates*limit)))/rt
            assert min(check)>=0 and max(check)<LIMIT
            checked+=1
            worst=max(worst,max(check))
    assert checked==864
    return dict(hardware_verified=False,release=False,limit_V=LIMIT,max_sensor_injection_uA=J*1.e6,
        envelope=q,checks=checked,largest_at_bound_V=worst,
        scope='Bound both nodes in the linear passive model. Include 0 to 2 sense inputs per rail. Assume constant positive component values, intact local returns and no other injection. No credit for sense conductance. Count endpoint checks including duplicate open-link settings. These are calculated limits only. Do not set a timer from these values.',
        hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in (Path(__file__),E/'bleed-tails.json',Path(__file__).with_name('bleed_tails.py'))})


if __name__=='__main__':
    result=run()
    (E/'bleed-bound.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(result['checks'],result['largest_at_bound_V'])
    for r in result['envelope']:
        print(r['start_V'],r['fault'],r['offset_V'],r['lower_rate_per_s'],r['both_upper_s'],r['isolated_direct_s'])
