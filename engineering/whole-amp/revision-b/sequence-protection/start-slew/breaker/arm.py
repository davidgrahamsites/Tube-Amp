"""Check the arm pulse against a discharged interstage capacitance."""
import json,sys
import numpy as np
from auxiliary import sp,branch,E
from paired import params

def ramp(deck,p):
    # Ideal turn-on slew only. Retain the original immediate dropout.
    if p.get('ramp',0):
        deck=deck.replace('Bdrive3 local screen V=',f"Bdrive3 local screen V=min(1,max(0,(time-{p.get('epoch',5e-6)})/{p['ramp']*1e-6}))*")
        deck=deck.replace('valid3 28854','valid3 2885400')
    return deck

def net(p):
    return f"""Precharge the primary switch capacitance
.options method=gear maxord=2 reltol=1e-6 abstol=1e-9
Vbus supply 0 550
Vpre pre 0 0
Vbad bad 0 0
Rleak screen 0 5meg
Cload screen 0 {p.get('load',1)}n
.model SETSW SW(Ron=100 Roff=1T Vt=.5 Vh=.05)
.model OVSW SW(Ron=1 Roff=1T Vt=0 Vh=.000001)
.model CLEAR SW(Ron=1 Roff=1T Vt=.5 Vh=.001)
{ramp(branch(p),p)}
.ic V(hold)=0 V(screen)=0 V(auxsource)=0 V(gate3)=0
.end
"""

def run(p):
    d=net(p)
    sp.load(d)
    try:
        sp.cmd('save v(hold) v(screen) v(read_ref) v(gate3) v(auxsource) i(vsense3)')
        sp.cmd('tran 50n 1.2m 0 50n')
        def get(n):return np.array(sp.vector(n))
        t=get('time')
        assert abs(t[-1]-1.2e-3)<1e-10
        return dict(p=p,end=float(get('v(screen)')[-1]),veto=float(max(get('v(read_ref)'))),
            latch=float(get('v(hold)')[-1]),peak=float(max(get('i(vsense3)'))))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
def jobs():
    for rate in (0,100,500,1000):
        for gd in [18,36]:
            for high in [True,False]:
                yield params(gd_pF=gd,cap_nF=8,gate_ohm=142.5,limit=2.,sense_R=25.2,
                    boot=True,ramp=rate,drive=11 if high else 9.4,vt=3 if high else 5,ron=4.2 if high else 12.5)
if __name__=='__main__':
    rows=[]
    for p in jobs():
        d=run(p)
        print(p['ramp'],p['gd_pF'],p['drive'],round(d['veto'],4),round(d['end'],3),flush=True)
        rows.append(d)
    dest=E/'arm.json'
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert rows==json.loads(dest.read_text())
