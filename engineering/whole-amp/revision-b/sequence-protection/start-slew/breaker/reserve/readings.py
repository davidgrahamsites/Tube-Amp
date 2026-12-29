from reserve import build,E,sp,a
import hashlib,numpy as np,json,sys
def solve(p):
    net=build(p)
    dt=p.get('ns',100)*1e-9
    end=p.get('ms',.55)*.001
    sp.logs.clear()
    sp.load(net)
    try:
        sp.cmd('save v(pre) v(load) v(upstream) v(supply) v(r4gate3) v(r4auxsource) v(r4hold) v(r4input3) v(r4ref3) v(r4read_ref) v(r4oc_ref) v(top0) v(top0b) v(seriesa) v(r4seriesa) i(v4sense3)')
        sp.cmd(f'tran {dt} {end} 0 {dt}')
        def data(k):
            x=np.asarray(sp.vector(k))
            assert np.isfinite(x).all()
            return x
        t=data('time')
        assert len(t),sp.logs[-12:]
        assert abs(t[-1]-end)<1e-10 and min(np.diff(t))>0,(t[-1],sp.logs[-6:])
        def v(k):return data('v('+k+')')
        pre=v('pre')
        assert t[0]==0 and abs(pre[0]-p['v'])<.001,(pre[0],p)
        ch=data('i(v4sense3)')
        port=(v('load')-pre)/646
        gate=v('r4gate3')-v('r4auxsource')
        ds=v('upstream')-v('r4auxsource')
        def first(mask):
            k=np.flatnonzero(mask)
            if k.size:return float(t[k[0]]*1e6)
        def off(x):
            k=np.flatnonzero(abs(x)>=1.e-4)
            if k.size and k[-1]+1<len(t):return float(t[k[-1]+1]*1e6-100)
        def peak(x):return float(max(abs(x)))
        feed=port-pre/111000-sum((pre-v(z))/(a.g.CORNERS[31]['hi']/4) for z in ['top0','top0b','seriesa','r4seriesa'])
        return dict(case=p,deck=hashlib.sha256(net.encode()).hexdigest(),samples=len(t),first_V=pre[0],end_s=t[-1],step_s=max(np.diff(t)),
          balance_C=np.trapezoid(feed,t)-45e-6*(pre[-1]-pre[0]),peak_V=peak(pre),gate_V=[min(gate),max(gate)],
          gate_start_V=gate[np.searchsorted(t,.000099)],gate_last_V=gate[-1],supply_end_V=v('supply')[-1],
          datum_us=first(pre>=297.4),ov_us=first(v('r4input3')>=v('r4ref3')),oc_us=first(v('r4read_ref')>=v('r4oc_ref')),
          latch_V=v('r4hold')[-1],latch_us=first((t>100e-6)&(v('r4hold')<.5)),channel_us=off(ch),port_us=off(port),
          port150_A=port[np.searchsorted(t,.00025)],tail_A=port[-1],max_port_A=peak(port),max_channel_A=peak(ch),
          pulse_J=np.trapezoid(np.maximum(ds*ch,0),t),ds_V=peak(ds),power_W=peak(ds*ch))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')

