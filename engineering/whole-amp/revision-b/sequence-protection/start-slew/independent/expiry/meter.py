"""Read the channel and port separately. Charge and current checks use independent nodes."""
from trial import build,g,sp,E,faulted
import sys,hashlib,json
import numpy as np
SAVE='save v(pre) v(load) v(lat) v(detect) v(detectb) v(reference) v(referenceb) v(top0) v(top0b) v(control) v(neg) v(negb) v(linka) v(linkb) v(enable) v(aftercut) v(drain) v(other) v(logic) i(vsw) i(vrefresha) i(vrefreshb) @cstray[i] @bdark[i]'
def simulate(kind,p,measure_rail=False):
    net=build(p)
    end=p.get('ms',4)*1e-3
    dt=p.get('ns',100)*1e-9
    sp.logs.clear()
    sp.load(net)
    try:
        sp.cmd(SAVE)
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
        ca=data('i(vrefresha)')
        cb=data('i(vrefreshb)')
        bias=ca+cb
        dark=data('@bdark[i]')
        cap=data('@cstray[i]')
        total=(v('load')-v('pre'))/646
        def point(k):
            return dict(time_us=t[k]*1e6,channel_A=channel[k],dark_A=dark[k],displacement_A=cap[k],total_A=total[k])
        def at(us):return min(len(t)-1,int(np.searchsorted(t,us*1e-6)))
        ports=dict(balance_A=pk(total-channel-dark-cap),peak_A=pk(total),end=point(-1),
                   dark_error_A=pk(dark-1e-4*np.tanh((p.get('bus',550)-v('aftercut'))/.5)))
        if off:
            ports.update(opening=point(on[-1]+1),after150=point(at(off+150)))
        lat=v('lat')
        monitor=first((lat<.5)&(t>=100e-6))
        link=[first((v(n)<.5)&(t>=100e-6)) for n in ('linka','linkb')]
        main=v('control')
        rail=v('pre')
        assert t[0]==0 and abs(rail[0]-p['initial'])<1e-3,(rail[0],p['initial'])
        high=g.CORNERS[p.get('corner',31)]['hi']/4
        netflow=(v('load')-rail)/646-rail/111000-(2*rail-v('top0')-v('top0b'))/high
        residual=float(np.trapezoid(netflow,t)-45e-6*(rail[-1]-rail[0]))
        path=[]
        for tag,name in [('A','drain'),('B','other')]:
            r=1e12 if p.get('failed') in (tag,'both')else 90.93
            path.append((main-v(name))/r)
        boot=p.get('event','').startswith('boot')
        steady=t>200e-6 if boot else ((t>20e-6)&(t<100e-6))
        times={}
        if measure_rail:
            threshold=g.CORNERS[p.get('corner',31)]
            times=dict(static_us=first(rail>=threshold['static']),datum_us=first(rail>=297.4),
               full_us=first(v('detect')>=threshold['ref']+.020))
        return dict(group=kind,**times,ports=ports,link_us=link,latch_us=monitor,
            refresh_each_A=[pk(ca),pk(cb)],energy_J=float(np.trapezoid(channel*(p.get('bus',550)-v('aftercut')),t)),
            enable_end_V=float(v('enable')[-1]),max_enable_late_V=pk(v('enable')[t>t[-1]-5e-6]),
            restart_gate_V=[float(main[at(k)]) for k in (500,640)],bias_end_V=[v('neg')[-1],v('negb')[-1]],case=p,sha256=hashlib.sha256(net.encode()).hexdigest(),samples=len(t),
            step_s=float(max(np.diff(t))),end_s=float(t[-1]),rail_V=pk(rail),charge_error_C=residual,trip_us=trip,
            channel_us=off,delay_us=off-origin if off and origin else None,latch_V=float(v('lat')[-1]),
            drive_V=float(main[-1]),channel_final_A=float(channel[-1]),min_bias_V=float(min(np.minimum(-v('neg'),-v('negb'))[steady])),
            bias_peak_V=pk(v('neg')),refresh_peak_A=pk(bias),receiver_W=average(bias*(9.4 if p.get('weak')else 11),steady),
            branch_A=list(map(pk,path)),sum_A=pk(path[0]+path[1]),pulse_J=[float(np.trapezoid(90.93*i*i,t))for i in path])
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')

