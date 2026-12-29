"""Stress a separate logic branch. Save failures and controls. Do not infer latch performance from ideal commands."""
import json
from itertools import product
from pathlib import Path
from hashlib import sha256
import sys
import logic_rail as r

OUTPUT=r.OUTPUT/'logic.json'


def coords():
    # Cross C205, filter values, local loss and load at high line. Challenge a thin feed and the low line separately.
    for cap,ind,local,esr,ns,load in product((.264,.396),(376.,564.),(37.6,56.4),(.003,.060),(.5,3.),(.01,.159)):
        yield local,dict(voltage=5.25,filter_nH=ind,cap=cap,added_esr=esr,lead_nH=ns,load=load,dc=.003 if esr<.01 else .025)
    for v,bus,load,feed in product((4.75,5.25),(11.4,13.2),(.01,.159),(r.LO,r.HI)):
        yield 37.6,dict(bus=bus,load=load,voltage=v,filter_nH=376.,added_esr=.06,cap=.396,lead_nH=3.,feed=feed,drop=.25,remote=1.)
    for step,shunt,rise in product((.25,.125),(1.,2.),(1.,10.,100.,1000.)):
        yield 37.6,dict(voltage=5.25,filter_nH=376.,cap=.396,added_esr=.060,lead_nH=3.,rise=rise,step=step,shunt=shunt*1e-12)


def interrupt(m,local,kw,delay=10.,extra=25.,clamp=True,breaker=True):
    initial=r.simulate(m,'pass',local,stop=.001,**kw)
    when=initial['qualified_us']
    assert when is not None and when<800.,(initial,kw)
    command=dict(clamp_us=when+delay,breaker_us=when+extra,shunt=clamp,open=breaker)
    response=r.simulate(m,'pass',local,stop=.001,command=command,**kw)
    return dict(uncontrolled=initial,limited=response)


def extremes(q):
    return min(q['minimum_V'],q['far_min_V']),max(q['peak_V'],q['far_peak_V'])


def describe(series):
    return dict(runs=len(series),min_V=min(extremes(q)[0] for q in series),peak_V=max(extremes(q)[1] for q in series),
        pin_V=max(q['u5_pin_peak_V'] for q in series),pulse_A=max(q['shunt_peak_A'] for q in series),
        heat_mJ=max(q['shunt_J'] for q in series)*1000,max_reverse_V=max(q['reverse_V'] for q in series),
        over_6=sum(extremes(q)[1]>=6. for q in series),
        max_first_V=max(max(q['peak_first_us_V'],q['far_first_us_V']) for q in series),
        op_range_misses=sum(extremes(q)[0]<4.75 or extremes(q)[1]>5.25 for q in series))


def run(path):
    m=r.nd.card(path)
    faults=[]
    for i,(local,kw) in enumerate(coords()):
        faults.append(interrupt(m,local,kw))
        if i%8==0:print('case',i,extremes(faults[-1]['limited']),flush=True)
    print('pass',describe([a['limited'] for a in faults]),flush=True)
    base=dict(voltage=5.25,filter_nH=376.,cap=.396,added_esr=.06,lead_nH=3.)
    challenges=[interrupt(m,37.6,base,delay,extra,clamp,breaker) for delay,extra,clamp,breaker in
                [(10,25,False,True),(10,25,True,False),(25,50,True,True),(50,100,True,True),(100,200,True,True)]]
    alternatives=[interrupt(m,37.6,dict(base,filter_nH=h)) for h in (0.,10.,100.,220.,470.,1000.)]
    single=[]
    for kind,load,bus in product(('diode','diode2','hard','d209a','d209b','discharge'),(.01,.159),(11.4,13.2)):
        q=r.simulate(m,kind,37.6,bus=bus,load=load,discharge=kind=='discharge',**base)
        single.append(q)
    negative=[r.simulate(m,'diode',47.,guard=False,**base),r.simulate(m,'pass',47.,guard=False)]
    steps=[]
    for v,lp,remote,load,slew in product((4.75,4.85,5.,5.15,5.25),(376.,564.),(0.,1.),(.01,.159),(.1,1.,10.)):
        q=r.simulate(m,'step',37.6,**dict(base,voltage=v,filter_nH=lp,remote=remote,load=load,load2=.169-load,
                   slew_us=slew,bus=11.4,feed=r.HI,drop=.25))
        steps.append(q)
    data=dict(hardware_verified=False,b340_sha256=r.nd.old.MODEL_SHA,
         method='The two B340LA devices and two 1N4007 devices have different destinations. Use a 1 us continuous threshold qualification, then apply timed switch commands. No credit for electronic current limiting or for clamping at the load. The command is an assumption. Include the lead pair and the distant capacitor. All maximum values include both logic taps.',
         threshold_V=r.TRIP,faults=faults,steps=steps,comparisons=alternatives,other_faults=single,
         controls=negative,timing=challenges)
    s=dict(pass_cut=describe([a['limited'] for a in faults]),pass_full=describe([a['uncontrolled'] for a in faults]),
           step=describe(steps),selected=describe([s for s in steps if 4.85<=s['inputs']['voltage']<=5.15]),other=describe(single))
    print(s)
    print('controls',[extremes(a) for a in negative])
    print('timing',[extremes(a['limited']) for a in challenges])
    print('induction',[extremes(a['limited']) for a in alternatives])
    data['summary']=s
    OUTPUT.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
