"""Evaluate peak-current damping and amplifier logic voltage on the same filtered U5 feed."""
from pathlib import Path
import json
from itertools import product
import sys
import logic_rail as r
from logic_sweep import interrupt,extremes,describe
from reverse import trial


def sweep(m):
    first=[trial(m,'hard',1.,2.,.010,series_R=z) for z in (.003,.1,.15,.22,.27,.33,.39)]
    reverse=[trial(m,kind,rise,leg,load,series_R=ohm,ind=ind) for kind,rise,leg,load,ohm,ind in
         product(('hard','discharge'),(1.,100.,1000.),(.5,2.,10.),(.010,.159),(.30,.36),(300.,564.))]
    def common(ind,ohm,esr,bulk):
        return dict(voltage=5.25,filter_nH=ind,added_esr=esr,lead_nH=3.,cap=.396,
            dc=ohm,bulk=bulk,bulk_esr=.30 if bulk>47 else 1.20)
    print('reverse',max(q['coil_A'] for q in reverse),flush=True)
    faults=[]
    for ind,ohm,esr,bulk,local,load,remote in product((300.,564.),(.30,.36),(.003,.060),(37.6,56.4),(37.6,56.4),(.010,.159),(0.,1.)):
        kw=dict(common(ind,ohm,esr,bulk),load=load,remote=remote)
        faults.append(interrupt(m,local,kw))
        if len(faults)%32==0:print('fault',len(faults),flush=True)
    steps=[]
    for voltage,ind,ohm,remote,load,slew,bulk in product((4.75,4.85,4.90,5.10,5.15,5.25),(300.,564.),(.30,.36),(0.,1.),(.010,.159),(.1,10.),(37.6,56.4)):
        kw=dict(common(ind,ohm,.060,bulk),load=load,load2=.169-load,voltage=voltage,remote=remote,slew_us=slew,bus=11.4,feed=r.HI,drop=.25)
        steps.append(r.simulate(m,'step',37.6,**kw))
        if len(steps)%64==0:print('step',len(steps),flush=True)
    stress=[]
    for slope,dc,cap,settle in product((.25,.125),(.30,.36),(37.6,56.4),(10.,25.,50.,100.)):
        base=dict(common(300.,dc,.060,37.6),step=slope)
        stress.append(interrupt(m,cap,base,settle,max(25.,2*settle)))
    return dict(early=first,reverse=reverse,faults=faults,steps=steps,delay=stress)


def run(path):
    data=sweep(r.nd.card(path))
    data.update(hardware_verified=False,
       method='Use total series R of 0.30 to 0.36 ohm through the inductor. Extend the low inductance corner to 300 nH for bias. Retain separate terminal and remote loads. Use the original 0.6 ohm bulk ESR for reverse pulses. For steps and pass shorts pair 37.6 uF at 1.20 ohm and 56.4 uF at 0.30 ohm. No inductor saturation model.')
    summary=dict(reversed={k:max(q[k] for q in data['reverse']) for k in ('junction_A','junction_V','junction_uJ','bus_A','external_A','coil_A','pulse_uJ')},
       limited=describe([q['limited'] for q in data['faults']]),
       uncontrolled=describe([q['uncontrolled'] for q in data['faults']]),
       steps={str(v):describe([q for q in data['steps'] if q['inputs']['voltage']==v]) for v in sorted(set(q['inputs']['voltage'] for q in data['steps']))},
       delay={str(z):describe([q['limited'] for q in data['delay'] if abs(q['limited']['inputs']['command']['clamp_us']-q['uncontrolled']['qualified_us']-z)<1e-5]) for z in (10,25,50,100)})
    data['summary']=summary
    (r.OUTPUT/'damped.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    print(summary['reversed'],summary['limited'])
    for name,s in summary['steps'].items():
        print(name,s['min_V'],s['peak_V'],s['op_range_misses'])
    for name,s in summary['delay'].items():
        print(name,s['peak_V'])


if __name__=='__main__':
    run(Path(sys.argv[1]))
