"""Bound discharges after isolation. No service time or automatic restart follows from this model."""
from hashlib import sha256
from itertools import product
from math import log,isclose
from pathlib import Path
from unittest.mock import patch
import json
import numpy as np
from scipy.linalg import expm
import passive_tail as tail
from bleed_cells import NOM,ARMS,E

SENSE=tail.rl.old
RS=(SENSE.HIGH+SENSE.LOW)*(1-SENSE.RTOL)
BIAS=SENSE.REF+SENSE.RERR+SENSE.LOW*(1+SENSE.RTOL)*SENSE.LEAK
LIMIT=tail.FLOOR


def solo(c,r,v,picks):
    g=picks/RS
    if r is None and not picks:
        return dict(resistance_ohm=None,pickups=picks,final_V=v,at_4s_V=v,horizon_s=None)
    re=1/(g+(1/r if r else 0.))
    final=re*g*BIAS
    tau=re*c
    horizon=None if final>=LIMIT else tau*log((v-final)/(LIMIT-final))
    return dict(resistance_ohm=r,pickups=picks,final_V=final,
                at_4s_V=final+(v-final)*np.exp(-4/tau),horizon_s=horizon)


def model(c1,c2,link,ra,rb,rs,rt):
    arms=tuple(r for r in (ra,rb) if r)
    other=tuple(r for r in (rs,rt) if r)
    code='two strings'
    with patch.dict(tail.PAIRS,{code:((c1,c2),(480,480),link,(arms,other),(2,2))}):
        q=tail.network(code,1.,1.,'intact')
    # Check the four-second state by a matrix exponential in the original coordinates.
    c=np.diag([c1*1.e-6,c2*1.e-6])
    g=np.diag([2/RS+sum(1/r for r in group) for group in (arms,other)])
    if link:g+=np.array([[1.,-1.],[-1.,1.]])/link
    v=np.linalg.solve(g,np.full(2,2*BIAS/RS))
    rates=np.linalg.solve(c,g)
    exact=v+expm(-4*rates)@(np.full(2,480.)-v)
    assert np.max(abs(exact-np.array(q['at_four_seconds_V'])))<1.e-7
    if q['model_envelope_s'] is not None:
        h=q['model_envelope_s']
        assert np.max(abs(v+expm(-h*rates)@(np.full(2,480.)-v)))<LIMIT+1.e-7
    return q


def range_cases(fault):
    # Four end resistors represent the two complete strings and two independent screen loads.
    # Common start voltages match the earlier passive model. Choose each endpoint independently.
    examples=[]
    for cap_a,cap_b,cap_s,link_tol,a,b,s,t in product((.8,1.2),(.8,1.2),(.8,1.2),(.95,1.05),
                           (.92,1.08),(.92,1.08),(.95,1.05),(.95,1.05)):
        r1=None if fault=='string open' else (3 if fault=='one short' else 4)*a*NOM
        r2=4*b*NOM
        r3=None if fault=='246k open' else 246000*s
        r4=None if fault=='330k open' else 330000*t
        link=None if fault=='link open' else 75*link_tol
        q=model(56*(cap_a+cap_b),50*cap_s,link,r1,r2,r3,r4)
        assert q['model_envelope_s'] is not None
        examples.append(dict(caps_uF=[56*cap_a,56*cap_b,50*cap_s],ohm=[link,r1,r2,r3,r4],
             at_4s_V=q['at_four_seconds_V'],bound_s=q['model_envelope_s'],floor_V=q['final_V']))
    unique={tuple(x['caps_uF']+x['ohm']):x for x in examples}.values()
    def span(k):return [min(k(q) for q in unique),max(k(q) for q in unique)]
    return dict(fault=fault,distinct=len(unique),B_RAW_4s_V=span(lambda q:q['at_4s_V'][0]),
           B_SCREEN_4s_V=span(lambda q:q['at_4s_V'][1]),horizon_s=span(lambda q:q['bound_s']),
           largest=max(unique,key=lambda q:q['bound_s']))


def run():
    for a,b in product((.8,1.2),(.95,1.05)):
        old=tail.network('bank',a,b,'intact')
        q=model(112*a,50*a,75*b,880000*b,880000*b,246000*b,330000*b)
        assert isclose(q['model_envelope_s'],old['model_envelope_s'],abs_tol=1.e-7)
    groups=[range_cases(f) for f in ('intact','string open','one short','link open','246k open','330k open')]
    for q in groups:assert q['B_RAW_4s_V'][0]>250.
    cases=[]
    for u,v in product((67.2,134.4),(480.,600.)):
        # No credit for the choke, screen branch or leakage. The pickup is an imposed source.
        for setting,r,count in [('local string only',4*1.08*NOM,0),('one sense lane',4*1.08*NOM,1),
              ('two sense lanes',4*1.08*NOM,2),('discharge open',None,1),('both absent',None,0)]:
            ex=solo(u*1.e-6,r,v,count)
            assert (ex['horizon_s'] is None)==(r is None)
            cases.append(dict(uF=u,start_V=v,setting=setting,**ex))
    return dict(hardware_verified=False,release=False,arms=ARMS,min_limit_V=LIMIT,Rsense_min_ohm=RS,bias_V=BIAS,
        connected=groups,distinct=sum(q['distinct'] for q in groups),isolated=cases,
        scope='Use the connected matrix only with both capacitor returns intact. Treat the 134.4 uF single-string case as a separate stress. Resistors, leads and contacts can fail. The sensing input is a source. No service wait or restart command.',
        hashes={q.name:sha256(q.read_bytes()).hexdigest() for q in
                 (Path(__file__),Path(tail.__file__),E/'bleed-cells.json',E/'monitor-range.json',E/'passive-tail.json')})


if __name__=='__main__':
    result=run()
    (E/'bleed-tails.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print(result['distinct'],[(q['fault'],q['horizon_s']) for q in result['connected']])
    print([(q['start_V'],q['uF'],q['horizon_s']) for q in result['isolated'] if q['setting']=='local string only'])
