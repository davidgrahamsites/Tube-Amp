"""Require both physical states of the pulse resistor before keeping RUN enabled."""
import cohort as cases, pilot, sys, json
from pilot import a,sp,np,patch,E
origin=pilot.deck
def witness(p):
    start=p.get("phase",0)+4.
    hold=p.get("hold",17)
    period=p.get("period",40)
    off=p.get("release",3.5)
    on=p.get("pickup",5)
    fail=p.get("contact")
    at=p.get('at',100)
    actual=f'PULSE(1 0 {start+off}u 50n 50n {hold+on-off}u {period}u)'
    if fail is not None:
        if not at:actual=str(fail)
        else:actual+=f'\nVforcep isolatep 0 PWL(0 0 {at}u 0 {at+.05}u 1)'
    drive='V(drivep)' if fail is None or not at else f'V(drivep)*(1-V(isolatep))+{fail}*V(isolatep)'
    return f"""Vreal drivep 0 {actual}
Bcontact actual 0 V={drive}
Vreturn idlewin 0 PULSE(0 1 {start+29}u 50n 50n 5u {period}u)
Eproofdrop branchp 0 sourcepilot upstream 1
Btestp wrongp 0 V=min(V(front)-.20,max(min(V(pwindow)-.5,.35-V(branchp)),min(V(idlewin)-.5,V(branchp)-.15)))
Sproof triphi failp wrongp 0 OVSW
Rproof failp 0 100
Rqualify failp rejectp 2k
Cqualify rejectp 0 1n
Sproofclear r4hold 0 rejectp 0 CLEAR"""
def deck(p):
    d=origin(p)
    if not p.get('oc',True):return d
    if p.get('extra'):
        d=a.swap(d,'Sfault protectedfeed load short 0 THROUGH',
            'Sfault protectedfeed truefault short 0 THROUGH\nRspan truefault load '+str(p['extra']))
    d=a.swap(d,'Sp sourcepilot upstream bypass 0 BYPASS','Sp sourcepilot upstream actual 0 BYPASS')
    return a.swap(d,'.end',witness(p)+'\n.end')

def attempt(p):
    cmd=sp.cmd
    info={}
    def record(s):
        if s.startswith('save ') and p.get('oc',True):s+=' v(rejectp) v(branchp) v(idlewin)'
        if s=='destroy all' and p.get('oc',True):
            try:
                t=np.array(sp.vector('time'))
                def v(n):return np.array(sp.vector('v('+n+')'))
                z=np.flatnonzero(v('rejectp')>.501)
                info.update(proof_us=t[z[0]]*1e6-100 if len(z) else None,prior_proof=max(v('rejectp')[t<99e-6]))
            except Exception:info.clear()
        return cmd(s)
    with patch.object(pilot,'deck',deck),patch.object(sp,'cmd',record):r=pilot.attempt(p)
    if p.get('oc',True):assert info and info['prior_proof']<.501
    return dict(r,**info)
def plan(name):
    if name=='checked':yield from pilot.OLD
    elif name=='controls':
        for i,g,p in cases.cases('margin'):
            p=p.copy()
            if 'switch' in p:p.update(contact=int(p.pop('switch')=='low'))
            yield i,g,p
    elif name=='jam':
        for contact in (0,1):
            for phase in range(40):yield phase,'jam',dict(cases.C,phase=phase,contact=contact)
    elif name=='lag':
        for i,g,p in cases.cases('timing'):yield i,g,p
    elif name=='series':
        for extra in (87.35,110,150,200,300):
            for phase in range(0,40,4):yield phase,'series',dict(cases.C,phase=phase,rs=95,trip=.032,ron=2,cp=300,extra=extra)
    else:raise ValueError(name)
if __name__=='__main__':
    groups=list(plan(sys.argv[1]))
    with patch.object(cases,'cases',lambda name:groups),patch.object(cases,'attempt',attempt):
        cases.run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
