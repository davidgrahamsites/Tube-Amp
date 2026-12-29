"""Drive the B1 return buffer with the first K3 shunt open and the output shunt closed."""
from itertools import product
from pathlib import Path
from hashlib import sha256
from dataclasses import dataclass,asdict,replace
import json
import math
import sys
import numpy as np
from positions import E,W,read,sha,positions,geometry

sys.path.insert(0,str(W/'tools'))
import check_wet_output_heat as prior

sp=prior.sp
LIB=prior.MODEL
LOW=560*.95*(1-130.e-4)
HIGH=560*1.05*(1+130.e-4)
RES={'R610':('wetbuf','wetmute',10000.),'R611':('wetmute','sum',100000.),
     'R613':('suminv','sum',100000.),'R614':('suminv','outfb',100000.),
     'R615':('outbuf','outfb',100000.),'R617':('wetac','0',1.e6),'R618':('wetac','mix',1.e6)}
NET={'sum':'SUM','suminv':'SUM_INV','outfb':'OUT_FB','outbuf':'OUT_BUF','wetac':'WET_AC',
     'wetbuf':'WET_BUF','wetmute':'WET_MUTE','mix':'MIX_OUT','outac':'OUT_AC','0':'GND'}
FREQ=(82.4,1000.,20000.)


def inspect():
    value={v['ref']:v['value'] for v in positions().values()}
    mpn={v['ref']:v['mpn'] for v in positions().values()}
    assert mpn['R616']=='FMP200JR-52-560R' and mpn['U12']=='OPA2134PA'
    b=geometry('reverb')
    for k,(a,c,n) in {**RES,'R616':('outbuf','outac',560.),'C607':('outac','wetac',1.e-6)}.items():
        assert [q[1] for q in b[k]['pads']]==[NET[a],NET[c]],k
        l=value[k].split()[0].replace('k','e3').replace('M','e6').replace('u','e-6')
        assert math.isclose(float(l),n),(k,l,n)
    assert [q[1] for q in b['U12']['pads']]==['SUM_INV','SUM','GND','-15V','GND','OUT_FB','OUT_BUF','+15V']
    assert all(v in [q[1] for q in b['K3']['pads']] for v in ('WET_AC','WET_MUTE','GND'))
    buf=read(W/'simulation/wet-resistor-buffer.json')
    assert buf['model_sha256']==sha(LIB)
    return mpn['R616']


@dataclass(frozen=True)
class Point:
    hz:float=1000.
    r:float=LOW
    c:float=9.e-7
    rail:float=15.75
    temp:float=70.
    contact:float=1.
    excitation:float=16.
    n:int=180
    solver:str="gear2"


def cards(q):
    opt={"gear2":"maxord=2","gear1":"maxord=1","damped":"maxord=2 reltol=.002 abstol=1.e-10 gmin=1.e-10","first":"maxord=1 reltol=.002 abstol=1.e-10 gmin=1.e-10"}[q.solver]
    deck=[f'{k} {a} {b} {v:g}' for k,(a,b,v) in RES.items()]
    return f"""B1 wet recovery fault fixture
.include "{LIB}"
Vp vp 0 {q.rail}
Vn vn 0 {-q.rail}
Vrecovery wetbuf 0 SIN(0 {q.excitation:g} {q.hz:g})
{chr(10).join(deck)}
X12a 0 sum vp vn a OPAx134
Vpa a suminv 0
X12b 0 outfb vp vn b OPAx134
Vpb b outbuf 0
R616 outbuf outac {q.r:.12g}
C607 outac wetac {q.c:.12g}
Rmix mix 0 100k
Rfirst wetmute 0 1e12
Rfinal wetac 0 {q.contact}
Da za wetac dz
Db za 0 dz
.model dz D(Bv=27 Ibv=5m Cjo=20p)
.options temp={q.temp:g} method=gear {opt} itl4=600
.end"""


def transient(q):
    circuit=cards(q)
    sp.load(circuit)
    nodes=['v('+k+')' for k in NET if k!='0']
    channels=nodes+['i(vpa)','i(vpb)','i(vp)','i(vn)']
    try:
        sp.cmd('save '+' '.join(channels))
        step=1/(q.n*q.hz)
        n=max(8,math.ceil(12*HIGH*1.1e-6*q.hz)+3)
        end=n/q.hz
        begin=(n-3.05)/q.hz
        sp.cmd(f'tran {step} {end} {begin} {step}')
        t=np.array(sp.vector('time'))
        if len(t)<2 or t[-1]<end-1.e-9:
            raise ArithmeticError(' '.join(sp.logs[-2:])[:360])
        assert t[0]<=(n-3)/q.hz and min(np.diff(t))>0,(q,t[0],t[-1],end)
        grid=(n-3+np.arange(3*q.n+1)/q.n)/q.hz
        x={k:np.interp(grid,t,sp.vector(k)) for k in channels}
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    def v(k):return 0. if k=='0' else x['v('+k+')']
    def i(k):return x['i(v'+k+')']
    def avg(w):return float(np.trapezoid(w[-q.n-1:])/q.n)
    def rms(w):return math.sqrt(avg(w*w))
    def drift(w):return abs(avg(w)-avg(w[:-q.n]))
    thermal={}
    for k,(a,b,r) in {**RES,'R616':('outbuf','outac',q.r)}.items():
        voltage=v(a)-v(b)
        thermal[k]=dict(A=rms(voltage)/r,W=avg(voltage**2)/r,ohm=r,delta_W=drift(voltage**2)/r)
    lead=(v('outbuf')-v('outac'))/q.r
    earth=v('wetac')/q.contact
    leak=v('wetac')/1.e6+(v('wetac')-v('mix'))/1.e6
    mismatch=rms(lead-earth-leak)
    assert mismatch<1.e-6,(q,mismatch)
    assert rms(i('pb')-lead-(v('outbuf')-v('outfb'))/1.e5)<1.e-7
    net=q.rail*(i('n')-i('p'))
    transfer=v('outbuf')*i('pb')+v('suminv')*i('pa')
    return dict(point=asdict(q),deck=sha256(circuit.encode()).hexdigest(),cycles=n,
        rail_input_W=avg(net),load_output_W=avg(transfer),package_W=avg(net-transfer),
        rail_rms_A=max(rms(i('n')),rms(i('p'))),R=thermal,contact_A=rms(earth),contact_W=avg(earth**2)*q.contact,
        contact_peak_A=float(max(abs(earth))),branch_residual_A=mismatch,delta_W=drift(net-transfer),
        capacitor_net_W=avg((v('outac')-v('wetac'))*lead),nominal_step_s=step)
