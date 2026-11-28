"""CB-091. Test the four-film PA loop with precharge witness loads on their physical nodes."""
from itertools import product
import json
from unittest.mock import patch
import numpy as np

import low_line_rail as rail
from relay_margin import supply_path,guard
from output_thermal_budget import RESULTS
from supply_loop import probe


def build(raw,ctr,vth,cap,bypass,unused_leak,*,resistance=945):
    cfg=dict(rail.CAND,feed=resistance,ron=1.5,limiter_is=2e-12)
    with supply_path(2,guard.HOT_LOW),patch.object(rail,'PRECHARGE',6800*1.07):
        net=rail.variant(raw,ctr,vth,cap,bypass,None,**cfg)
    combined=resistance+(1.5 if bypass else 6800*1.07)
    branch='VrectBy91 top91 pinBy91 2\nRby91 pinBy91 sw7 1.5\n' if bypass else ''
    net=rail.one(net,f'RFEED xdrop sw7 {combined}',
                 f'Rmain91 xdrop main91 1.5\nRFEED main91 top91 {resistance}\nRPRE91 top91 sw7 7276\n'+branch)
    net=rail.one(net,'RSW sw7 d7 1.5','Vout91 sw7 d7 0')
    net=rail.one(net,f'VRECT11 xguard xdrop {2*(1+int(bypass))}', 'VRECT11 xguard xdrop 2')
    net=rail.one(net,'RMON7 supply 0 330.49k','RMON7 supply 0 324.49k')
    net+='''RRAW91 raw7 0 462500
Rbefore91 top91 before91 996k
Rafter91 sw7 after91 996k
RbeforeLow91 before91 0 7500
RafterLow91 after91 0 7500
RleftBias91 before91 0 300k
RrightBias91 after91 ref91 300k
Vref91 ref91 0 2.5
'''
    return net


def load_step(raw,ctr,cap,load,r):
    net=build(raw,ctr,5.5,cap,True,None,resistance=r)
    net=rail.one(net,f'VRAW raw7 0 {raw}',f'VRAW raw7 0 SIN({raw+5} 5 100)')
    net=rail.one(net,'MREG d7 mg7','Vsense91 d7 pass91 0\nMREG pass91 mg7')
    net+=f'ILOAD91 supply 0 PULSE(.002 {load/1000} .1 .0001 .0001 3 4)\n.end'
    sp=rail.sp
    sp.load('Four-film monitored PA load step\n'+net)
    sp.cmd('save v(supply) v(pass91) v(src7) i(vsense91) i(vraw)')
    sp.cmd('tran 50u 1.5 0 50u')
    t=np.array(sp.vector('time'))
    assert t[-1]>=1.5-1e-9
    v,drain,source,amps,raw_i=(np.array(sp.vector(k)) for k in
        ('v(supply)','v(pass91)','v(src7)','i(vsense91)','i(vraw)'))
    w=t>1.4
    p=(drain-source)*amps
    # Average on a uniform time grid; timestep adapts through transitions.
    grid=np.linspace(1.4,1.5,4000,endpoint=False)
    row=dict(raw_V=raw,CTR=ctr,cap_uF=cap,load_mA=load,feed_ohm=r,stop_s=t[-1],
             minimum_V=float(min(v)),maximum_V=float(max(v)),settled_min_V=float(min(v[w])),
             settled_max_V=float(max(v[w])),pass_mean_W=float(np.mean(np.interp(grid,t,p))),
             pass_peak_W=float(max(p)),raw_peak_mA=float(-1000*min(raw_i)))
    sp.cmd('destroy all')
    return row


if __name__=='__main__':
    caps=(127.2525,188.,207.27)
    loops=[]
    # Keep the small-signal injection method and physical feedback networks.
    with patch.object(rail.supply_loop,'regulator',build):
        for raw,ctr,cap in product((340,390,440),(.4,1,2),caps):
            loops.append(probe(raw,True,ctr,cap))
    steps=[load_step(raw,ctr,cap,load,r) for raw,ctr,cap,load,r in product(
           (340,440),(.4,2),(caps[0],caps[-1]),(8,16.5),(855,945))]
    (RESULTS/'monitored-regulator.json').write_text(json.dumps(dict(loops=loops,steps=steps),indent=1)+'\n')
