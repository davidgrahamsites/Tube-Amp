"""Compare T05 copper temperature cases using low-level AC transfer at the original trim."""
from pathlib import Path
from functools import lru_cache
import sys
import numpy as np
import mable_dcr as m
from mable_dcr import ft,rm,pair,E,sha,read
from dataclasses import dataclass,asdict

SP=rm.m.sp
HIGH=(164.1,164.2,166.9)
LOW=(.5,.6,.7)
SOURCES=('FB-402','FB-403','FB-407','FB-408','FB-410','FB-411','FB-413','FB-414')
HERTZ=(20,1000,20000)


def ac(d,hz):
    SP.load(d)
    try:
        SP.cmd('op')
        SP.cmd(f'ac lin 1 {hz} {hz}')
        s=SP.vector('v(fx_return)')
        assert len(s)==1 and np.isfinite(s).all()
        return float(abs(s[0]))
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')


@dataclass(frozen=True)
class Allowance:
    timing:float=.0025
    divider:float=.0015
    track:float=.006
    bridge:float=.1
    resistor:float=.0015
    stray_pF:float=3.
    inductor:float=.005
    capacitor:float=.0025
    fixed:float=rm.FIXED
    pot:float=5000.


@lru_cache(maxsize=256)
def selections(parts,hz,allowance):
    if allowance.resistor==ft.THIN and allowance.stray_pF==3.:
        y=ft.endpoints(parts,hz,allowance.timing)
    else:
        from itertools import product
        # Compare the same 2,048 initial conditions and 256 drift conditions as fixed_trim.
        m=np.array(parts)
        signs=np.array(list(product((-1,1),repeat=11)))
        tol=allowance.timing
        before=m*(1+signs[:,:9]*np.array([.001]*4+[.05,tol,tol,.2,.05]))
        before[:,5:7]+=(1+signs[:,9:])*allowance.stray_pF*.5e-12
        delta=np.insert(np.array(list(product((-1,1),repeat=8))),7,0,axis=1)
        delta=delta*np.array([allowance.resistor]*4+[.02,.0018,.0018,0,.02])*m
        base=rm.proxy(1000,before.T)
        a=[None,None]
        for j in range(0,len(before),128):
            after=before[j:j+128,None,:]+delta[None,:,:]
            ratio=rm.proxy(hz,after.transpose(2,0,1))/base[j:j+128,None]
            for edge,op in enumerate((np.argmin,np.argmax)):
                r,e=np.unravel_index(op(ratio),ratio.shape)
                q=float(ratio[r,e])
                if a[edge] is None or (1-2*edge)*(q-a[edge]['proxy'])<0:
                    a[edge]=dict(proxy=q,before=before[j+r].tolist(),after=after[r,e].tolist())
        y=dict(extremes=a,count=len(before)*len(delta))
    assert y['count']==524288
    return y['extremes']


def make(folder,pf,parts,high,low,side,hz,tol):
    data,base,sel=m.fixture(folder,pf,parts)
    edge=selections(tuple(sel),hz,tol)[side]
    sign=side*2-1
    lc={k:x*(1+t*sign) for k,x,t in zip(ft.joint.NAMES,ft.joint.PARTS,
        [tol.inductor,tol.inductor,tol.capacitor,tol.capacitor],strict=True)}
    wire=dict(data['scenario']['adjust'],Rhighcopper=high,Rlowcopper=low)
    cold,leg,gain=rm.make(base,edge['before'],20,{**lc,**wire})
    trim=leg-tol.fixed
    assert 110.6<trim<.894*tol.pot-110.6 and abs(gain-rm.TARGET)<5.e-5,(trim,gain)
    starting=base
    for k,x in {**dict(zip(rm.PARTS,edge['after'],strict=True)),**lc}.items():
        starting=rm.replace(starting,k,x)
    rf=rm.RF*(1+tol.divider*sign)
    rg=tol.fixed*(1-tol.divider*sign)+trim*(1-tol.track*sign)
    db=20+sign*tol.bridge
    starting=rm.replace(rm.trial.set_gain(starting,rg,db),'RLOW2',rf)
    meta=dict(effective_leg_ohm=leg,drifted_leg_ohm=rg,rf_ohm=rf,pF=pf,values=parts,high_ohm=high,low_ohm=low,edge=side,hz=hz,
        allowance=asdict(tol),leak_H=wire['Lleak'],trim_ohm=trim,initial_Vrms=gain,
        cold=rm.fixture_hash(cold),bridge_db=db,corner=edge)
    return starting,wire,meta,data


def drift(starting,wire,rise):
    warmed={k:(v*(1.+m.K*rise) if k.startswith('R') else v) for k,v in wire.items()}
    for k,x in warmed.items():starting=rm.replace(starting,k,x)
    return starting,warmed


def evaluate(folder,pf,parts,high,low,side,hz,tol,rises=(0.,30.,60.)):
    d,wire,info,data=make(folder,pf,parts,high,low,side,hz,tol)
    steps=[]
    for r in rises:
        deck,warmed=drift(d,wire,r)
        gain=ac(deck,hz)
        peak=gain*1.35
        bottom,top=rm.LIMITS[str(hz)]
        steps.append(dict(rise=r,key=rm.fixture_hash(deck),rms_ratio=gain,linear_peak_V=peak,
            margin_V=min(peak-bottom,top-peak)))
    info.update(steps=steps)
    return info


if __name__=='__main__':
    root=Path(sys.argv[1])
    for high,low in [(164.,.5),(166.9,.6)]:
        for edge in (0,1):
            x=evaluate(root,0,m.POPS[0],high,low,edge,20000,Allowance())
            print(high,low,edge,x['trim_ohm'],[v['linear_peak_V'] for v in x['steps']],[r['key'][:8] for r in x['steps']],flush=True)
