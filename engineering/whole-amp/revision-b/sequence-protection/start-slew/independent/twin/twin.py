"""Compare two depletion shunts on one receiver. Keep the paired detector topology."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
D=Path(__file__).resolve().parent
E=D/'evidence'
sys.path.insert(0,str(D.parents[1]/'sense-audit'))
import pair
g=pair.g
sp=g.sp

def plans():
    # Worst sampled phase in the six-bleeder study. Both fast gate returns are open.
    normal=dict(count=6,fast=True,gap=True,logic_us=8.055,extra=True)
    fault=dict(normal,short_ch=True,bleed_open=True,law=1)
    guard=dict(fault,event='guard',phase_us=2.4,initial=267,ms=.55)
    for extra in (1.02,4.,6.8):
        for broken in ('A','B','none'):
            yield 'loss',dict(guard,failed=broken,added_nF=extra)
    for extra in (1.02,4.,6.8):
        for weak in (True,False):
            yield 'boot',dict(normal,event='boot',ms=1.15,weak=weak,minimum=True,corner=0,od=0.,
                              added_nF=extra,oc=True,limit=2.)
    for law in ('fet',1,3):
        for broken in ('A','B','none'):
            yield 'charged',dict(fault,law=law,failed=broken,added_nF=1.02,ms=3.1)
    for label,params in [('both_open',{'failed':'both'}),('forced',{'event':'pulse_forced'}),
                         ('pickup',{'failed':'A','sensor':'open_A'}),('blind',{'sensor':'blind_both'})]:
        yield label,dict(fault,added_nF=1.02,**params)
    yield 'refine',dict(guard,failed='A',added_nF=1.02,ns=25)
    yield 'refine',dict(fault,failed='A',added_nF=1.02,ns=25,ms=3.1)

def build(p):
    s=p.get('sensor','start' if p.get('event')=='boot' else 'healthy')
    net=pair.model(s,p)
    # Split 17 pF of each input allocation to the drain. Add 51 pF drain-to-source.
    # Each failed path retains its gate loading. An open path is represented by 1 TΩ.
    extra=p['added_nF']
    original=3.8 if p.get('weak') else 6.8
    hold,=[x for x in net.splitlines() if x.startswith('Cneg ')]
    assert abs(float(hold.split()[-1])-original*1e-9)<1e-18
    net=g.deck.swap(net,hold,f'Cneg neg 0 {original-.017:.4f}n')
    ra='1T' if p.get('failed')in('A','both')else '90.93'
    rb='1T' if p.get('failed')in('B','both')else '90.93'
    return g.deck.swap(net,'Rclamp control drain 90.93',f"""Rclamp control drain {ra}
RclampB control other {rb}
MguardB other neg 0 0 DEPL
CguardB neg 0 {extra-.017:.4f}n
CgdA drain neg 17p
CgdB other neg 17p
CdsA drain 0 51p
CdsB other 0 51p""")

def simulate(kind,p):
    net=build(p)
    end=p.get('ms',4)*1e-3
    dt=p.get('ns',100)*1e-9
    sp.logs.clear()
    sp.load(net)
    try:
        sp.cmd('save v(pre) v(load) v(lat) v(detect) v(detectb) v(reference) v(referenceb) v(top0) v(top0b) v(control) v(neg) v(drain) v(other) v(logic) i(vsw) i(vrefresh)')
        sp.cmd(f'tran {dt} {end} 0 {dt}')
        def data(key):
            a=np.asarray(sp.vector(key))
            assert np.isfinite(a).all()
            return a
        t=data('time')
        assert t[-1]>=end-1e-10 and min(np.diff(t))>0,sp.logs[-5:]
        def v(n):return data('v('+n+')')
        def first(a):
            i=np.flatnonzero(a)
            return float(1e6*t[i[0]])if i.size else None
        def pk(a):return float(np.max(abs(a)))
        def average(a,m):return float(np.trapezoid(a[m],t[m])/(t[m][-1]-t[m][0]))
        channel=data('i(vsw)')
        on=np.flatnonzero(abs(channel)>=1e-4)
        off=float(1e6*t[on[-1]+1]) if on.size and on[-1]+1<len(t) else None
        trip=first((v('detect')>=v('reference'))|(v('detectb')>=v('referenceb')))
        origin=100 if p.get('event')=='guard' else trip
        bias=data('i(vrefresh)')
        main=v('control')
        rail=v('pre')
        high=g.CORNERS[p.get('corner',31)]['hi']/4
        netflow=(v('load')-rail)/646-rail/111000-(2*rail-v('top0')-v('top0b'))/high
        residual=float(np.trapezoid(netflow,t)-45e-6*(rail[-1]-rail[0]))
        path=[]
        for tag,name in [('A','drain'),('B','other')]:
            r=1e12 if p.get('failed') in (tag,'both')else 90.93
            path.append((main-v(name))/r)
        boot=p.get('event')=='boot'
        steady=t>200e-6 if boot else ((t>20e-6)&(t<100e-6))
        return dict(group=kind,case=p,sha256=hashlib.sha256(net.encode()).hexdigest(),samples=len(t),
            step_s=float(max(np.diff(t))),end_s=float(t[-1]),rail_V=pk(rail),charge_error_C=residual,trip_us=trip,
            channel_us=off,delay_us=off-origin if off and origin else None,latch_V=float(v('lat')[-1]),
            drive_V=float(main[-1]),channel_final_A=float(channel[-1]),min_bias_V=float(min(-v('neg')[steady])),
            bias_peak_V=pk(v('neg')),refresh_peak_A=pk(bias),receiver_W=average(bias*(9.4 if p.get('weak')else 11),steady),
            branch_A=list(map(pk,path)),sum_A=pk(path[0]+path[1]),pulse_J=[float(np.trapezoid(90.93*i*i,t))for i in path])
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
if __name__=='__main__':
    lane=int(sys.argv[1]);assert lane in (0,1)
    out=[]
    for i,(kind,p)in enumerate(plans()):
        if i%2!=lane:continue
        r=simulate(kind,p)
        print(i,kind,r['delay_us'],round(r['rail_V'],4),round(r['min_bias_V'],4),round(r['latch_V'],4),flush=True)
        out.append(dict(index=i,**r))
    (E/f'lane-{lane}.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
