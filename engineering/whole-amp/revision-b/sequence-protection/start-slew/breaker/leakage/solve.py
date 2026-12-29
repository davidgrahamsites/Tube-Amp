"""Keep channel current separate from actual reservoir feed and charge balance."""
from feed import a,sp,build
import hashlib,numpy as np

def one(p):
    d=build(p)
    dt=p.get('step',100)*1e-9
    end=p.get('ms',.6)*1e-3
    sp.logs.clear()
    sp.load(d)
    try:
        nodes='pre load aftercut screen top0 top0b seriesa'
        if p.get('third'):nodes+=' r4seriesa'
        if not p.get('old'):nodes+=' protectedfeed'
        channel='i(v4sense3)' if p.get('third') else 'i(vsw)'
        sp.cmd('save '+channel+' v(control) v(lat) v(bad) '+' '.join('v('+n+')' for n in nodes.split()))
        sp.cmd(f'tran {dt:.13g} {end:.13g} 0 {dt:.13g}')
        def get(n):
            y=np.asarray(sp.vector(n))
            assert np.isfinite(y).all()
            return y
        def v(n):return get('v('+n+')')
        t=get('time')
        assert len(t)>1000 and abs(t[-1]-end)<1e-10 and min(np.diff(t))>0 and max(np.diff(t))<=dt*1.001,(t[-1],sp.logs[-4:])
        pre=v('pre')
        assert abs(pre[0]-p['v'])<.001,(pre[0],p)
        port=(v('load')-pre)/646
        def stopped(y):
            ix=np.flatnonzero(abs(y)>=100e-6)
            return float(t[ix[-1]+1]*1e6-100) if len(ix) and ix[-1]+1<len(t) else None
        taps=['top0','top0b','seriesa']+(['r4seriesa'] if p.get('third') else [])
        flow=port-pre/111000-sum((pre-v(n))/(a.g.CORNERS[31]['hi']/4) for n in taps)
        err=np.trapezoid(flow,t)-45e-6*(pre[-1]-pre[0])
        assert abs(err)<1e-9,err
        assert max(abs(v('control')))<13 and max(abs(v('lat')))<1.2,(max(abs(v('control'))),max(abs(v('lat'))))
        assert (min(v('aftercut'))>-15 or p.get('unclamped_control')) and max(v('aftercut'))<570,(min(v('aftercut')),max(v('aftercut')),v('aftercut')[0])
        if 'replay' in p:
            before=(t>=80e-6)&(t<99e-6)
            assert min(v('control')[before])>8 and min(v('aftercut')[before])>545, 'invalid pre-fault operating point'
        after=t>=250e-6
        return dict(p=p,hash=hashlib.sha256(d.encode()).hexdigest(),first_V=pre[0],step_s=max(np.diff(t)),end_s=t[-1],samples=len(t),
            channel_us=stopped(get(channel)),feed_us=stopped(port),peak_V=max(pre),last_V=pre[-1],feed_tail_uA=port[-1]*1e6,
            min_uA=min(port[after])*1e6,max_uA=max(port[after])*1e6,worst_uA=max(abs(port[after]))*1e6,
            gate_max=max(abs(v('control'))),gate_V=v('control')[-1],latch=v('lat')[-1],bad=max(v('bad')),error_C=err,lowest_V=min(v('aftercut')),pre_low_V=min(pre),peak_A=max(abs(port)))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
