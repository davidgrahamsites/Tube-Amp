"""Test reverse discharge currents independently. Model diode current and wiring. No part qualification."""
import sys
import json
from itertools import product
from pathlib import Path
import numpy as np
import logic_rail as r


def trial(m,mode,rise,leg,load,branch=1,pair=True,lower=False,step=.10,series_R=.003,ind=376.,bus_R=0.,schottky=False,restore=None):
    cap=37.6 if lower else 56.4
    kw=dict(bus=13.2,voltage=5.25,filter_nH=ind,dc=series_R,cap=.396,added_esr=.003,lead_nH=.5,load=load,
         rise=rise,discharge=mode=='discharge')
    d=r.net(m,mode,cap,**kw)
    if bus_R is None:
        d=d.replace('D206 out dm D4007\nD206B dm bus D4007\n','')
        assert 'D206 ' not in d
    if bus_R:
        d=d.replace('D206 out dm D4007',f'Rbus out out_d {bus_R}\nD206 out_d dm D4007')
        d=d.replace('Sfailed dm out ','Sfailed dm out_d ')
    if schottky:
        d=d.replace('dm D4007','dm DI_B340LA').replace('dm bus D4007','dm bus DI_B340LA')
    if mode=='discharge':
        rebound='' if restore is None else f' {100e-6+restore*1e-6} 0 {100e-6+restore*1e-6+rise*1e-9} 13.2'
        d=d.replace('100u 13.2 101u 0',f'100u 13.2 {100e-6+rise*1e-9} 0{rebound}')
    d=d.replace('C207 c d 47.0u','C207 c d 56.4u')
    assert 'C207 c d 56.4u' in d
    d=d.replace('out forward 2n',f'out forward {leg}n').replace('return_pin inp 2n',f'return_pin inp {leg}n')
    extra=[]
    if not pair:
        d=d.replace('D209 forward middle DI_B340LA','D209 forward return_pin DI_B340LA').replace('Dsecond middle return_pin DI_B340LA','')
    if branch==2:
        d+=f'Lmirror out xa {leg}n\nDmirror xa xb DI_B340LA\nDcopy xb xc DI_B340LA\nLcopy xc inp {leg}n\n'
        extra=['@dmirror[id]','@dcopy[id]']
    t,v,h=r.nd.solve(d,['out','logic','inp','b','d','i(lfilter)','@dinternal[id]','@d209[id]']+extra+([] if bus_R is None else ['@d206[id]']),
            stop=.0004,step=step*1e-6,compact=True)
    if bus_R is None:
        v['@d206[id]']=np.zeros(len(t))
        bus_R=0.
    use=t>=.000099
    def peak(w):
        return float(max(w[use]))
    reverse=v['out']-v['inp']
    current=v['@dinternal[id]']
    def energy(w):
        return float(1e6*np.trapezoid(np.maximum(w[use],0.),t[use]))
    return dict(condition=mode,rise_ns=rise,nH=leg,local_uF=cap,branches=branch,series=pair,load_A=load,step_us=step,deck=h,
         pre_V=float(np.interp(90e-6,t,v['logic'])),junction_V=peak(reverse),junction_A=peak(current),
         junction_uJ=energy(current*reverse),external_A=peak(v['@d209[id]']),bus_A=peak(v['@d206[id]']),
         bus_R=bus_R,schottky=schottky,restore_us=restore,bus_return_A=peak(-v['@d206[id]']),
         pin_V=peak(v['out']),bus_pulse_uJ=energy(bus_R*v['@d206[id]']**2),coil_A=peak(abs(v['i(lfilter)'])),series_ohm=series_R,L_nH=ind,pulse_uJ=energy(series_R*v['i(lfilter)']**2),logic_V=peak(v['logic']),far_V=peak(v['b']-v['d']),
         low_V=-peak(-v['logic']),logic_end_V=float(v['logic'][-1]),low_pin_V=-peak(-v['out']))


def run(folder):
    m=r.nd.card(folder)
    def evaluate(*a,**kw):
        try:
            q=trial(m,*a,**kw)
        except Exception:
            print('stopped',a,kw,flush=True)
            raise
        assert q['pre_V']>5.18
        return q
    rows=[evaluate(mo,rise,leg,load) for mo,rise,leg,load in
       product(('hard','discharge'),(1.,10.,100.,1000.),(.5,2.,10.),(.010,.159))]
    checks=[evaluate('hard',rise,leg,.010,branch=n,pair=p) for n,p in ((1,False),(2,True)) for rise,leg in product((1.,100.),(.5,2.,10.))]
    check=[evaluate('hard',1.,2.,.010,step=s) for s in (.2,.10,.05,.025)]
    result=dict(method='Scale both 47 uF capacitors to 56.4 uF. Compare faults at a first-order source. Vary both bus and contact collapse times. No magnetic saturation, avalanche or junction rating is inferred.',hardware_verified=False,rows=rows,alternatives=checks,refinement=check)
    (r.OUTPUT/'reverse.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    for mo in ('hard','discharge'):
        print(mo,{k:max(q[k] for q in rows if q['condition']==mo) for k in ('junction_V','junction_A','junction_uJ','external_A','bus_A','coil_A','logic_V')})
    for q in rows+checks:
        if q['condition']=='hard' and q['nH']==2. and q['load_A']==.010:
            print(q['branches'],q['series'],q['rise_ns'],q['junction_A'],q['junction_uJ'])


if __name__=='__main__':
    run(Path(sys.argv[1]))
