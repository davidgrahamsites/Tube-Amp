"""Screen dump after the pass element shorts. Use the two replacement plate cans."""
from pathlib import Path
from hashlib import sha256
from itertools import product
import json
import sys
import numpy as np
import models as m
import screen_limits as spec

sp=m.sp
END=12.
CHARGE=510.
CANS=(67.2e-6,67.2e-6)
ESR=(.05,.5)
PRE=120.e-6
EARLY=60.e-6
C26=55.e-6
CG=363.e-9
V0=425.78
UPPER=4.0249e6
BLEED=440000.
FEED_TIME=.040
STEP=.0002
OPEN=.000010


def build(diode,feeds,dump,choke,back,release,guards):
    rback=100. if back else 1.e12
    gate='1' if release is None else f'PWL(0 1 {release:.12g} 1 {release+1e-6:.12g} 0)'
    assert len(feeds) in (1,2) and len(dump)==2 and guards in (1,2)
    # Use an ideal source before the isolator. The bank can deliver energy after it opens.
    d=f"""Parallel reservoir after screen regulator short
.options method=gear maxord=2 reltol=1.e-5 vntol=1e-7
Vline line 0 {CHARGE}
Vcmd cut 0 PWL(0 1 {FEED_TIME} 1 {FEED_TIME+OPEN} 0)
Bcut line drive I=V(line,drive)*(1e-9+V(cut)^3/.001)
Dac drive main Dideal
.model Dideal D(Is=1n N=.1 Rs=.02)
C29 a 0 {CANS[0]} ic={CHARGE}
C30 b 0 {CANS[1]} ic={CHARGE}
R29 a main {ESR[0]}
R30 b main {ESR[1]}
Rdrain main 0 {BLEED}
Rch main coil 75
Lch coil screen 8 ic={choke}
C26 screen 0 {C26} ic={CHARGE}
Rbase screen 0 246k
Remit screen 0 330k
Vsense screen catch 0
D510 catch main DI_US1M
Cpre pre 0 {PRE} ic=267.11
Cearly early 0 {EARLY} ic=237.11
R17 pre early 10k
Rreference pre 0 66666.6666666667
Rpreload pre 0 96900
Rback pre rev {rback}
Dback rev screen Dideal
Cguard mon 0 {CG} ic={V0}
Rguard mon 0 {UPPER}
Rfirst mon half {dump[0]}
Rsecond half node {dump[1]}
Vdump node scr 0
Vgate gate 0 {gate}
Sdump scr 0 gate 0 hold
.model hold SW(Ron=.1 Roff=1e12 Vt=.5 Vh=.1)
{diode}
"""
    if guards==2:d+='D511 catch main DI_US1M\n'
    for index,resistance in enumerate(feeds):
        d+=f'Rfeed{index} screen pin{index} {resistance}\nDsteer{index} pin{index} mon DI_US1M\n'
    return d+'.end\n',rback


def solve(deck,legs,step):
    sp.logs.clear()
    sp.load(deck)
    try:
        names=['main','screen','a','b','pre','early','rev','mon','pin0']+(['pin1'] if legs==2 else [])
        currents=['lch','vline','vsense','vdump']
        sp.cmd('save '+' '.join(f'v({key})' for key in names)+' '+' '.join(f'i({key})' for key in currents))
        sp.cmd(f'tran {step} {END} 0 {step} uic')
        t=np.array(sp.vector('time'))
        assert len(t)>2 and t[0]<1.e-5 and t[-1]>=END-1.e-8,sp.logs[-6:]
        voltages={k:np.array(sp.vector(f'v({k})')) for k in names}
        current={k:np.array(sp.vector(f'i({k})')) for k in currents}
        assert all(len(v)==len(t) and np.isfinite(v).all() for v in list(voltages.values())+list(current.values()))
        assert min(np.diff(t))>0 and max(np.diff(t))<step*1.001
        return t,voltages,current
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def measure(t,v,i,feeds,dump,choke,rback,release):
    # Integrate the product of two linearly interpolated waveforms exactly on each interval.
    dt=np.diff(t)
    def energy(x,y):
        return float(np.sum(dt/6.*((2*x[:-1]+x[1:])*y[:-1]+(x[:-1]+2*x[1:])*y[1:])))
    def loss(drop,r):
        return energy(drop,drop)/r
    def store(a,b,screen,pre,early,mon,coil):
        return .5*(CANS[0]*a*a+CANS[1]*b*b+C26*screen**2+PRE*pre**2+EARLY*early**2+CG*mon**2+8.*coil**2)
    bus,rail,pre,early,monitor=[v[k] for k in ('main','screen','pre','early','mon')]
    amps,coil,line,catch=[i[k] for k in ('vdump','lch','vline','vsense')]
    start=store(CHARGE,CHARGE,CHARGE,267.11,237.11,V0,choke)
    end=store(*(v[n][-1] for n in ('a','b','screen','pre','early','mon')),coil[-1])
    source=energy(bus,-line)
    branch={}
    branch['plate']=loss(v['a']-bus,ESR[0])+loss(v['b']-bus,ESR[1])+loss(bus,BLEED)
    branch['choke']=energy(coil,coil)*75.+energy(rail-bus,catch)
    branch['screen']=loss(rail,246000.)+loss(rail,330000.)+loss(monitor,UPPER)
    branch['preamp']=loss(pre-early,10000.)+loss(pre,66666.6666666667)+loss(pre,96900.)
    pre_current=(pre-v['rev'])/rback
    branch['return']=energy(pre-rail,pre_current)
    branch['dump']=energy(monitor,amps)
    branch['feeds']=0.
    pulses=[]
    for n,r in enumerate(feeds):
        drop=rail-v['pin'+str(n)]
        pulses.append(dict(energy_J=loss(drop,r),peak_W=float(max(drop*drop)/r)))
        branch['feeds']+=energy(rail-monitor,drop/r)
    d=[dict(energy_J=energy(amps,amps)*r,peak_W=float(max(amps*amps)*r)) for r in dump]
    residual=start+source-end-sum(branch.values())
    assert min(branch.values())>-.0001 and source>=-.001 and abs(residual)<.03,(source,branch,residual)
    guard=float(max(catch))
    ref=np.flatnonzero((t>FEED_TIME+OPEN)&(amps<.005))
    assert len(ref)
    post=(t>=release+5e-5) if release is not None else np.zeros(len(t),bool)
    pins=[v[f'pin{n}'] for n in range(len(feeds))]
    def peak(ix):
        return float(max(max(a[ix]) for a in pins)+1.) if np.any(ix) else None
    return dict(n=len(t),first_s=float(t[0]),initial_J=start,from_input_J=source,final_J=float(end),
         losses_J=branch,balance_J=residual,dump=d,feeds=pulses,
         switch_A=float(max(amps)),return_A=float(max(pre_current)),guard_A=guard,
         rail_max_V=float(max(rail)),max_pin_V=peak(t>=0),rebound_pin_V=peak(post),
         raw_at_4s_V=float(np.interp(4.,t,bus)),screen_at_4s_V=float(np.interp(4.,t,rail)),
         end_raw_V=float(bus[-1]),end_screen_V=float(rail[-1]),end_pre_V=float(pre[-1]),
         below5_s=float(t[ref[0]]),feed_peak_W=max(y['peak_W'] for y in pulses),
         feed_J=max(y['energy_J'] for y in pulses),dump_J=max(y['energy_J'] for y in d),
         dump_peak_W=max(y['peak_W'] for y in d))

def run(folder,preview):
    diode=m.bank.read_model(folder/'us1m')
    files=[Path(__file__),Path(spec.__file__),Path(sp.__file__),Path(m.__file__),Path(m.bank.__file__),
        folder/'us1m',m.SIM/'screen-guard-drive.json',m.OUT/'screen-limits.json']
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in files}
    loss=json.loads(files[-2].read_text())['conditional_hold_s']
    def one(case,release=None,step=STEP,guards=2):
        feed,dump,choke,back=case
        net,r=build(diode,*case,release,guards)
        key=dict(feeds=feed,dump=dump,initial_A=choke,return_on=back,guards=guards,
             release_s=release,step_s=step,deck=sha256(net.encode()).hexdigest())
        sig=sha256(json.dumps([key,hashes],sort_keys=True).encode()).hexdigest()
        path=folder/('screen-'+sig[:18]+'.json')
        if path.exists() and (result:=json.loads(path.read_text()))['key']==sig:return result
        entry=measure(*solve(net,len(feed),step),feed,dump,choke,r,release)
        z=dict(key=sig,spec=key,**entry)
        path.write_text(json.dumps(z,allow_nan=False))
        return z
    cases=list(product(spec.combinations(spec.RANGES['fault']),spec.DUMPS,(0.,.288),(False,True)))
    if preview:cases=[cases[i] for i in (0,15,35,64)]
    rows=[]
    for j,case in enumerate(cases):
        rows.append(one(case))
        if j%4==0 or preview:
            q=rows[-1]
            print('dump',j,q['n'],q['balance_J'],q['max_pin_V'],q['feed_J'],q['dump_J'],flush=True)
    highest={name:max(range(len(rows)),key=lambda i:rows[i][name]) for name in
             ('feed_J','feed_peak_W','dump_J','dump_peak_W','below5_s','raw_at_4s_V','rail_max_V','return_A','switch_A')}
    refined=[]
    for j in sorted(set(highest.values())):
        row=rows[j]
        fine=one(cases[j],step=STEP/4.)
        diff={key:fine[key]-row[key] for key in highest}
        assert max(abs(diff[k]) for k in ('feed_J','dump_J'))<.02,diff
        refined.append(dict(index=j,delta=diff,fine=fine,
              single=one(cases[j],guards=1),at5=one(cases[j],release=row['below5_s']),
              early=one(cases[j],release=loss)))
        print('release',j,refined[-1]['at5']['rebound_pin_V'],refined[-1]['early']['rebound_pin_V'],flush=True)
    if not preview:
        assert len(rows)==80 and len(refined)
        receipt=dict(hardware_verified=False,release=False,rows=rows,maxima=highest,repeat=refined,
           hashes=hashes,scope='Pass element short with intact steering. Two 67.2 uF cans and a 55 uF screen capacitor at 510 V. 40 ms source interruption plus 10 us opening. Each early release is an intentional forced-open stress. The lower-drop 100 ohm preamp return is an imposed bound case. No PA340 bank, valve load or SCR latching model.')
        (m.OUT/'screen-drain.json').write_text(json.dumps(receipt,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),'--preview' in sys.argv)
