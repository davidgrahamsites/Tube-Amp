"""Test whether an independent return to the upstream supply is needed on the 5 V logic branch."""
import json,sys
from pathlib import Path
from itertools import product
import reverse as v
import logic_rail as r
from logic_sweep import interrupt,extremes,describe


def run(folder):
    model=r.nd.card(folder)
    returns=[]
    for kind,restore,rise,load,leg in product(('discharge','hard'),(None,2.,25.,150.),(1.,100.,1000.),(.010,.159),(.5,2.,10.)):
        if kind=='hard' and restore is not None:continue
        q=v.trial(model,kind,rise,leg,load,series_R=.30,ind=300.,bus_R=None,restore=restore)
        returns.append(q)
    coord=dict(voltage=5.25,filter_nH=300.,dc=.30,cap=.396,added_esr=.060,lead_nH=3.,upstream=False)
    print('removed',len(returns),flush=True)
    alts=[]
    for kind,voltage,bus,load in product(('d209a','d209b','step'),(4.90,5.10),(11.4,13.2),(.010,.159)):
        kw=dict(coord,voltage=voltage,bus=bus,load=load,remote=1.,drop=.25,feed=r.HI,bulk=37.6,bulk_esr=1.20,dc=.36)
        if kind=='step':
            kw.update(load2=.169-load,slew_us=.1)
        alts.append(r.simulate(model,kind,37.6,**kw))
    print('single',len(alts),flush=True)
    faults=[]
    for ind,ohm,esr,bulk,local,load,remote in product((300.,564.),(.30,.36),(.003,.060),(37.6,56.4),(37.6,56.4),(.010,.159),(0.,1.)):
        kw=dict(coord,filter_nH=ind,added_esr=esr,dc=ohm,bulk=bulk,bulk_esr=.30 if bulk>47 else 1.20,load=load,remote=remote)
        faults.append(interrupt(model,local,kw))
        if len(faults)%32==0:print('fault',len(faults),flush=True)
    steps=[]
    for voltage,ind,ohm,remote,load,slew,bulk in product((4.90,5.10),(300.,564.),(.30,.36),(0.,1.),(.010,.159),(.1,10.),(37.6,56.4)):
        kw=dict(coord,filter_nH=ind,dc=ohm,bulk=bulk,bulk_esr=.30 if bulk>47 else 1.20,load=load,
           load2=.169-load,voltage=voltage,remote=remote,slew_us=slew,bus=11.4,feed=r.HI,drop=.25)
        steps.append(r.simulate(model,'step',37.6,**kw))
    delay=[interrupt(model,37.6,dict(coord,bulk=37.6,bulk_esr=1.20),delta,max(25.,2*delta)) for delta in (10.,25.,50.,100.)]
    summary={mode:{k:max(q[k] for q in returns if q['condition']==mode) for k in ('pin_V','coil_A','junction_A','junction_V','junction_uJ','external_A','logic_V','far_V','pulse_uJ')} for mode in ('discharge','hard')}
    summary.update(limited=describe([q['limited'] for q in faults]),unprotected=describe([q['uncontrolled'] for q in faults]),
         selected=describe(steps),others=describe(alts),delay_max_V=[extremes(q['limited'])[1] for q in delay])
    print(summary)
    (r.OUTPUT/'local-only.json').write_text(json.dumps(dict(hardware_verified=False,summary=summary,returns=returns,
        other=alts,steps=steps,faults=faults,delayed=delay,
        method='No D206 or second bypass to the input bus. Two series B340LA junctions from U5 OUT back to U5 IN. Reuse the low inductance and damped loss corners. Fast bus bounce is applied without shutdown delay. Reverse trials keep 0.6 ohm for the distant capacitor and 56.4 uF for both capacitors.'),indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
