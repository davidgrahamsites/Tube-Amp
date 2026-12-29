"""Check starting phase, bypass, and duty for the isolated heater supply.

Use the archived warm output, not an assumed cold-tube law. Apply no real power.
"""
from itertools import product
from pathlib import Path
from hashlib import sha256
from math import sqrt,log
import json
import sys
import numpy as np
from heater_feed import RAILS, CAPS, REV, add_heater_feed, rectifier_deck, sp


def deck_for(n,line,angle,uf,ac,dc,pre,delay,state):
    source=json.loads(RAILS.read_text())['rows'][0]
    current={k:v['mean_A'] for k,v in source['currents'].items()}
    deck=rectifier_deck(current,n,line,1.,16577.1484375,'372JX')
    old=next(s for s in deck.splitlines() if s.startswith('Vline '))
    deck=deck.replace(old,f'Vline line 0 DC 0 SIN(0 {n*line*sqrt(2)} {60 if n==120 else 50} 0 0 {angle})')
    vt=1.05*8.617333262e-5*300.15
    r=(.14-vt*log(2))/10
    # Upper turns, low DCR and ESR, capacitors 20% high.
    deck,_=add_heater_feed(deck,n,True,1.,bank_F=uf/1e6,
         fast_rectifier=(.6-vt*log(2)-5*r,.6),leakage_A=.00035+CAPS[uf][1],
         bank_esr=.003,turns_factor=1.02,dcr_factor=.8,cap_factor=1.2,series_ohm=ac*.001)
    old=next(s for s in deck.splitlines() if s.startswith('Rfil '))
    closed=int(state=='weld')
    t=delay if state=='normal' else 2
    path=old.replace(' fwire fac ',' fwire pre_switch ')+f"""
Rprecharge pre_switch fac {pre}
Sbypass pre_switch fac gate 0 preswitch
.model preswitch SW(Ron=.003 Roff=1e9 Vt=.5 Vh=.1)
Vgate gate 0 PULSE({closed} 1 {t} .00001 .00001 1 3)"""
    deck=deck.replace(old+'\n',path+'\n').replace('(time-.1)/.1',f'(time-{delay+.025})/.1')
    if dc:
        load=next(s for s in deck.splitlines() if s.startswith('Bconverter '))
        deck=deck.replace(load,f'Rdc raw5 port {dc*.001}\n'+load.replace('raw5','port'))
    return deck


def surge(n,line,angle,uf,ac,dc,pre,delay,state='normal',dt=1e-5):
    deck=deck_for(n,line,angle,uf,ac,dc,pre,delay,state)
    end=max(.65,delay+.45)
    sp.load(deck)
    node='v(port)' if dc else 'v(raw5)'
    sp.cmd('save i(vsense5) v(raw5) v(centre) v(fac) v(pre_switch) v(cup) v(clo)'+(' v(port)' if dc else ''))
    sp.cmd(f'tran {dt} {end} 0 {dt} uic')
    get=lambda k:np.asarray(sp.vector(k))
    t,i,v=get('time'),get('i(vsense5)'),get(node)
    assert t[-1]>end-1e-8,sp.logs[-10:]
    vp=get('v(pre_switch)')-get('v(fac)')
    p=vp**2/pre
    z=t<delay+.025
    closing=(t>=delay)&(t<=delay+.02)
    final=t>=end-.1
    result=dict(mains_V=n*line,phase_deg=angle,cap_uF=uf,ac_before_switch_mohm=ac,dc_mohm=dc,
        pre_ohm=pre,delay_s=delay,state=state,step_s=dt,peak_A=max(abs(i)),
        peak_at_command_A=max(abs(i[closing])),pre_peak_W=max(p),pre_J=np.trapezoid(p[z],t[z]),
        pre_running_W=np.trapezoid(p[final],t[final])/(t[final][-1]-t[final][0]),
        ac_J=np.trapezoid(i[z]**2*ac*.001,t[z]),i2t_100ms=np.trapezoid(i[t<=.1]**2,t[t<=.1]),
        cap_V=max(max(get('v(cup)')-get('v(centre)')),max(get('v(clo)'))),
        before_bypass_min_V=min(v[(t>=delay-.02)&(t<delay)]),
        running_trough_V=min(v[final]),running_peak_V=max(v[final]),hash=sha256(deck.encode()).hexdigest())
    sp.cmd('destroy all')
    return result

def run(folder):
    old=json.loads((REV.parent/'simulation/heater-precharge.json').read_text())['rows']
    x=next(r for r in old if r['mains_V']==132 and r['phase_deg']==0 and r['closing_s']==.5)
    seed=surge(120,1.1,0,33000,32.67,0,.68,.5)
    assert abs(x['peak_all_A']-seed['peak_A'])<.005 and abs(x['precharge_J_to_loading']-seed['pre_J'])<.002,(seed,x)
    print('CB-244 duplicate',seed['peak_A'],seed['pre_J'],flush=True)
    data=[]
    for uf in [47000,33000]:
        for wait,res,ac in [(.5,.68,33),(.45,.646,27),(.45,.714,27),(.7,.714,27)]:
            a=[surge(n,line,angle,uf,ac,50,res,wait) for (n,line),angle in
                   product([(120,1.1),(220,1.1),(220,.9)],range(0,180,30))]
            print(uf,wait,res,max(x['peak_A'] for x in a),max(x['peak_at_command_A'] for x in a),
                  max(x['pre_J'] for x in a),max(x['pre_peak_W'] for x in a),flush=True)
            data.extend(a)
            (folder/'precharge-trials.json').write_text(json.dumps(data))
    extra=[surge(n,line,angle,cz,27,50,.68,.5,f) for cz,f,(n,line),angle in
           product((33000,47000),('weld','open'),[(120,1.1),(220,.9)],[0,90])]
    selected=[]
    for v in (data,extra):
        for key in ('peak_A','peak_at_command_A','pre_J'):
            r=max(v,key=lambda x:x[key])
            if r not in selected:selected.append(r)
    rerun=[]
    for a in selected:
        n=120 if a['mains_V']<150 else 220
        x=surge(n,a['mains_V']/n,a['phase_deg'],a['cap_uF'],a['ac_before_switch_mohm'],a['dc_mohm'],
           a['pre_ohm'],a['delay_s'],a['state'],2e-6)
        rerun.append(dict(base=a,refined=x))
    report=dict(hardware_verified=False,scope='Stress cases for charge and bypass. Warm tubes after the command. Upper turns, +20 percent capacitors, low ESR, no saturation and ideal bypass control. Faults deliberately force the load even if the proposed interlock should inhibit it. Do not treat the constant-power approximation below 9 V as converter behavior.',
        duplicate=seed,healthy=data,faults=extra,refined=rerun)
    (REV/'evidence/heater-inrush.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print(len(data),len(extra),len(rerun),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
