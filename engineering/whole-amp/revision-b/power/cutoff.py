"""Linear gate resistance and reverse junctions only for the steady, commanded-off limiter.

Use the vendor deck for engagement, muting, fault or startup. Reject any trial
that crosses the channel threshold at either inner gate junction.
"""
import re

def fixed_gate(q):
    inst=re.findall(r'(?im)^x\S*\s+\S+\s+\S+\s+\S+\s+jfet_G3_650V_Ron(?:_B)?\s+params:[^\n]+',q)
    assert len(inst)==2 and all(i.endswith('Ron=75m Rgon=4 Rgoff=4') for i in inst),inst
    before='GRg g gi value={ternary_fcn(v(g,gi)>0,v(g,gi)/(Rgon1),v(g,gi)/(Rgoff1))}'
    assert q.count(before)==2 and q.count('.param Rgon1={Rgon}')==2
    return q.replace(before,'RRg g gi {Rgon1}')

def off_channel(q):
    q=fixed_gate(q)
    assert len(re.findall(r'(?im)^Vctl13(?:B20)? \S+ \S+ -18\s*$',q))==2
    assert len(re.findall(r'(?im)^\.model jfet_650(?:_B)? NJF\( Beta=\{bt\} BetaTce=0 Vto=-10 VtoTc=0  lambda=\{lamd\} Is=1e-60  Cgs=\{\(cgs0\)\*\(ascale\)\} Cgd=\{\(cgd0\)\*\(ascale\)\} Fc=\{Fc1\} Pb=\{Pb1\} M=\{M1\}\)',q))==2
    rep="""DoffGS g s Doff1
DoffGD g d Doff2
.model Doff1 D(Is=1e-60 Cjo={(cgs0)*(ascale)} Fc={Fc1} Vj={Pb1} M={M1})
.model Doff2 D(Is=1e-60 Cjo={(cgd0)*(ascale)} Fc={Fc1} Vj={Pb1} M={M1})"""
    d,count=re.subn(r'(?im)^J1 d g s jfet_650(?:_B)?\s*$',rep,q)
    assert count==2,count
    return d

DEVICES=('x13a','x13ab20')
INNER=tuple(k+'.'+pin for k in DEVICES for pin in ('xj1.gi','xj1.di','ns1'))


def verify(w):
    import numpy as np
    out={}
    for k in DEVICES:
        g=w[k+'.xj1.gi']
        for n,port in [('s','ns1'),('d','xj1.di')]:
            v=g-w[k+'.'+port]
            assert np.isfinite(v).all() and v.max()<-10.,(k,n,v.min(),v.max())
            out[k+'_g'+n+'_V']=[float(v.min()),float(v.max())]
    return out
