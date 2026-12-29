"""Check the passive tail after isolation and the DC floor from the sense dividers.
No dynamic choke or active paths. Do not use these calculations as a service wait.
"""
from hashlib import sha256
from itertools import product
from math import log
from pathlib import Path
import json
import numpy as np
import restart_limits as rl

E=rl.E
FLOOR=json.loads((E/'monitor-range.json').read_text())['high']['largest_always_low_positive_V']
PAIRS={
    'bank': ((112,50), (480,480), 75, ((440000,), (246000,330000)),(2,2)),
    'preamp': ((100,50), (270,240), 10000, ((96900,1186200,1186100,2e5/3),()), (2,2)),
    'screen capacitor': ((.1,), (375,), None, ((150704.99+47,),),(2,)),
    'screen monitor': ((.33,), (375,), None, ((4024900,),),(2,)),
}


def network(name,cap_scale,r_scale,branch):
    uf,v0,link,arms,picks=PAIRS[name]
    # Use the upper pedestal, smallest possible sense resistance and no credit for leakage at the high nodes.
    cap=np.array(uf)*1e-6*cap_scale
    imax=np.array(picks)/((rl.old.HIGH+rl.old.LOW)*(1-rl.old.RTOL))
    eq=(rl.old.REF+rl.old.RERR+rl.old.LOW*(1+rl.old.RTOL)*rl.old.LEAK)
    v=np.array(v0,dtype=float)
    if branch=='open link':link=None
    g=np.diag(imax)
    for i,group in enumerate(arms):
        for j,value in enumerate(group):
            if f'open {i}.{j}'!=branch:
                g[i,i]+=1/(value*r_scale)
    if link:
        g+=np.array([[1,-1],[-1,1]])/(link*r_scale)
    final=np.linalg.solve(g,imax*eq)
    assert np.linalg.norm(g@final-imax*eq)<1.e-14
    root=np.sqrt(cap)
    rates,z=np.linalg.eigh((g/root).T/root)
    assert np.min(rates)>0
    amplitudes=z.T@((v-final)*root)
    weights=(z.T/root).T*amplitudes
    def state(t):return final+weights@np.exp(-rates*t)
    assert max(abs(state(0)-v))<1.e-9
    def upper(t):
        return np.abs(final)+np.abs(weights)@np.exp(-rates*t)
    # Bound later times by the nonincreasing sum of absolute modal coefficients.
    horizon=None
    if max(abs(final))<FLOOR:
        lo,hi=0.,1.
        while max(upper(hi))>FLOOR:hi*=2
        for _ in range(50):
            t=(lo+hi)/2
            if max(upper(t))>FLOOR:lo=t
            else:hi=t
        horizon=hi
        assert max(abs(state(hi)))<=FLOOR+1.e-8
    return dict(network=name,cap_scale=cap_scale,r_scale=r_scale,condition=branch,
                assumed_start_V=v.tolist(),capacitors_uF=(cap*1e6).tolist(),start_J=.5*float(cap@(v**2)),
                final_V=final.tolist(),at_four_seconds_V=state(4).tolist(),
                pole_seconds=(1/rates).tolist(),model_envelope_s=horizon)


def run():
    cases=[]
    for name,(u,v,l,a,n) in PAIRS.items():
        branches=['intact']+(['open link'] if l else [])+[f'open {i}.{j}' for i,arm in enumerate(a) for j in range(len(arm))]
        for c,r,b in product((.8,1.2),(.95,1.05),branches):
            cases.append(network(name,c,r,b))
    main=[q for q in cases if q['condition']=='intact']
    assert len(main)==16 and all(r['model_envelope_s'] is not None for r in main)
    assert all(min(r['at_four_seconds_V'])>250 for r in main if r['network']=='bank')
    stranded=sorted(set((q['network'],q['condition']) for q in cases if q['model_envelope_s'] is None))
    assert len(stranded)==3,stranded
    ref=network('screen monitor',1.,1.,'intact')
    rc=(4024900**-1+2/((rl.old.HIGH+rl.old.LOW)*(1-rl.old.RTOL)))**-1*.33e-6
    direct=rc*log((375-ref['final_V'][0])/(FLOOR-ref['final_V'][0]))
    assert abs(direct-ref['model_envelope_s'])<1.e-9
    return dict(scope='Passive decay after sources and active loads are removed. Illustrative correlated capacitance and resistance endpoints. This gives no safe elapsed time.',
      release=False,hardware_verified=False,base=PAIRS,minimum_guaranteed_positive_limit_V=FLOOR,
      conditions_without_guaranteed_reset=stranded,cases=cases,reference_monitor_s=direct,sha={p.name:sha256(p.read_bytes()).hexdigest()
          for p in (Path(__file__),E/'monitor-range.json',Path(rl.__file__))})


if __name__=='__main__':
    doc=run()
    (E/'passive-tail.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    print(len(doc['cases']),doc['conditions_without_guaranteed_reset'])
