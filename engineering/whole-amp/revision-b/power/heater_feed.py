"""Compare 33 and 47 mF per leg. Include both AC and DC series losses.

Only the warm feed is under test. The source is the CB-241 load replay.
"""
import json
import sys
import numpy as np
from pathlib import Path
from hashlib import sha256
from itertools import product
from math import log
from heater_path import PROFILES,LOADS,REV
from check_heater_parts import CAPS
from check_five_volt_heater_feed import LOADS as RAILS, add_heater_feed, rectifier_deck, sp


def fixture(n,line,over,hot,cz,ss,load):
    cu,dcr,cap,esr,temp=hot
    name,leak,limit=CAPS[cz]
    source=json.loads(RAILS.read_text())['rows'][2 if over or line<1 else 0]
    current={k:v['mean_A'] for k,v in source['currents'].items()}
    if over:
        groups=json.loads((REV.parent/'simulation/limited-output-range.json').read_text())['groups']
        w=next(g['rows'][0]['simulation']['final'] for g in groups if g['kind']=='overload'
               and g['nominal_V']==120 and g['rows'][0]['simulation']['pickup_mVpk']==100)
        current.update({k:sum(w[side][k+'_mA'] for side in 'ab')/1000 for k in ('plate','screen')})
    copper=1+.00393*(cu-20)
    deck=rectifier_deck(current,n,line,copper,16577.1484375,'372JX')
    vt=1.05*8.617333262e-5*300.15
    rs=(.14-vt*log(2))/10
    vf={'25C':.60,'cold':.70,'125C':.56}[temp]
    params=(vf-vt*log(2)-5*rs,vf)
    ac,dc=ss
    deck,feed=add_heater_feed(deck,n,True,copper,bank_F=cz/1e6,fast_rectifier=params,
            leakage_A=leak+(.095 if temp=='125C' else .00035),bank_esr=esr,
            turns_factor=.98 if line<1 else 1.02,dcr_factor=dcr,cap_factor=cap,series_ohm=ac*.001)
    keep=next(q for q in deck.splitlines() if q.startswith('Bconverter '))
    raw=feed['input_load_W']*load
    wiring=f'Rdc raw5 port {dc*.001}\n' if dc else ''
    node='port' if dc else 'raw5'
    supply=f'Bconverter {node} 0 I={raw}*min(1,max(0,(time-.1)/.1))/max(7,V({node}))'
    return deck.replace(keep,wiring+supply),node,raw,limit*(.9 if n==120 else .88)


def simulate(a,b,cz,ss,load=1.,dt=2.e-5):
    n,line,over=LOADS[a]
    profile=PROFILES[b]
    deck,node,raw,rating=fixture(n,line,over,profile,cz,ss,load)
    sp.load(deck)
    variables=list(dict.fromkeys(['v(raw5)','v(centre)','v(cup)','v(clo)','i(vsense5)',f'v({node})']))
    sp.cmd('save '+' '.join(variables))
    sp.cmd(f'tran {dt} 1.2 0.99 {dt}')
    t=np.asarray(sp.vector('time'))
    assert len(t) and t[-1]>=1.2-1.e-8,sp.logs[-10:]
    ts=1.1+np.arange(20000)/200000
    v={q:np.interp(ts,t,sp.vector(q)) for q in variables}
    prim=v['i(vsense5)']
    vr=v[f'v({node})']
    before=np.interp(ts-.1,t,sp.vector(f'v({node})'))
    v0,v1,v2,v3=(v[key] for key in variables[:4])
    rms=lambda x:float(np.sqrt(np.mean(x*x)))
    rc=max(rms((v0-v2)/profile[3]),rms((v1-v3)/profile[3]))
    vc=max(max(v2-v1),max(v3))
    r=dict(load=a,profile=b,mains_V=n*line,over=over,cap_uF=cz,ac_mohm=ss[0],dc_mohm=ss[1],
        multiplier=load,input_W=raw,dt_s=dt,trough_V=min(vr),peak_V=max(vr),previous_delta_V=abs(min(before)-min(vr)),
        winding_A=rms(prim),peak_A=max(abs(prim)),ripple_A=rc,ripple_limit_A=rating,leg_high_V=vc,
        dc_A=rms(raw/np.maximum(7,vr)),hash=sha256(deck.encode()).hexdigest())
    r['within']=bool(min(vr)>=9 and max(vr)<=36 and rms(prim)<=4 and rc<=rating and vc<=16)
    sp.cmd('destroy all')
    return r

def run(folder):
    prior=json.loads((REV.parent/'simulation/heater-charge-pulses.json').read_text())['rows']
    controls=[]
    for a,b in ((1,1),(0,0),(3,3)):
        r=simulate(a,b,33000,(33,0))
        v=prior[(4*a+b)*3+1]
        assert abs(r['winding_A']-v['winding_rms_A'])<1e-5 and abs(r['trough_V']-v['converter_raw_min_V'])<1e-5,(v,r)
        controls.append(r)
    print('Matched',len(controls),flush=True)
    states=[]
    for ac,dc in [(36,50),(27,50),(30,75),(40,75),(45,50),(24,25),(33,25),(50,75),(27,100),(38,100)]:
        for cz in [33000,47000]:
            rows=[simulate(i,j,cz,(ac,dc)) for i,j in product(range(4),repeat=2)]
            states+=rows
            print(ac,dc,cz,sum(x['within'] for x in rows),min(x['trough_V'] for x in rows),
                      max(x['winding_A'] for x in rows),max(x['leg_high_V'] for x in rows),flush=True)
            (folder/'test-heater.json').write_text(json.dumps(states))
    out=dict(hardware_verified=False,scope='Replay the four CB-241 loads against the four CB-241 thermal profiles. Add assumed AC and DC series resistance. Keep the warm power at 7.9569 W and assume 80 percent efficiency. No startup proof.',loads=LOADS,profiles=PROFILES,controls=controls,cases=states)
    (REV/'evidence/heater-feed.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
