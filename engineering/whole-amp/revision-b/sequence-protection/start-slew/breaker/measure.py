"""Measure the last channel and terminal conduction, gate stress and reservoir KCL."""
import hashlib
import numpy as np
from auxiliary import build,g,sp

def measure(p):
    d=build(p)
    end=p.get('ms',.6)*.001
    dt=p.get('ns',100)*1e-9
    sp.logs.clear()
    sp.load(d)
    try:
        sp.cmd('save i(vsense3) i(vsw) v(supply) v(screen) v(auxsource) v(gate3) v(hold) v(secondary) v(lat) v(pre) v(load) v(input3) v(ref3) v(read_ref) v(oc_ref) v(top0) v(top0b) v(seriesa) v(bad) v(control) v(aftercut)')
        sp.cmd(f'tran {dt:.13g} {end:.13g} 0 {dt:.13g}')
        def data(n):
            a=np.asarray(sp.vector(n))
            assert np.isfinite(a).all()
            return a
        def v(n):return data('v('+n+')')
        t=data('time')
        assert abs(t[-1]-end)<1.e-10 and min(np.diff(t))>0 and max(np.diff(t))<=dt*1.001,(t[-1],sp.logs[-4:])
        def first(x):
            i=np.flatnonzero(x)
            return float(t[i[0]]*1e6) if len(i) else None
        def off(x):
            i=np.flatnonzero(abs(x)>=.0001)
            return float(t[i[-1]+1]*1e6)if len(i) and i[-1]+1<len(t) else None
        def peak(x):return float(max(abs(x)))
        def energy(w):return float(np.trapezoid(np.maximum(w,0),t))
        pre=v('pre')
        assert abs(pre[0]-p.get('initial',285.424))<.001, (p,float(pre[0]))
        channel=data('i(vsense3)')
        port=(v('load')-pre)/646
        primary_hi=g.CORNERS[31]['hi']/4
        extra_hi=g.CORNERS[p.get('aux_corner',31)]['hi']/4
        drain=(2*pre-v('top0')-v('top0b'))/primary_hi+(pre-v('seriesa'))/extra_hi
        charge=float(np.trapezoid(port-pre/111000-drain,t)-p.get('uf',45)*1e-6*(pre[-1]-pre[0]))
        volts=v('supply')-v('auxsource')
        power=volts*channel
        gate=v('gate3')-v('auxsource')
        trip=first(v('input3')>=v('ref3'))
        oc=first(v('read_ref')>=v('oc_ref'))
        command=first((t>100e-6)&(v('hold')<.5))
        fall=first((t>100e-6)&(v('secondary')<.5))
        stop=off(channel)
        clear=off(port)
        origin=100 if p.get('event')=='guard' or p.get('link')=='float' or p.get('lost') else (oc if p.get('oc',True) else trip)
        def delta(x):return x-origin if x is not None and origin is not None else None
        # Require a real second gate crossing after a driver interruption.
        active=(t>100e-6)&(gate>=p.get('vt',3.))
        dropped=np.logical_or.accumulate((t>100e-6)&~active)
        restart=bool(p.get('restore') and np.any((t>400e-6)&dropped&active))
        main=data('i(vsw)')
        return dict(first_V=float(pre[0]),main_off_us=off(main),main_last_A=float(main[-1]),
            gate_before_fault_V=float(gate[np.searchsorted(t,99e-6)]),
            aux_gate_reached_V=float(max(gate[t<100e-6])),params=p,deck=hashlib.sha256(d.encode()).hexdigest(),samples=len(t),end_s=float(t[-1]),step_s=float(max(np.diff(t))),
            charge_error_C=charge,peak_V=peak(pre),last_V=float(pre[-1]),ov_us=trip,oc_us=oc,monitor_us=first(v('bad')>.5),
            latch_us=command,driver_us=fall,channel_us=stop,port_us=clear,origin_us=origin,channel_delay_us=delta(stop),port_delay_us=delta(clear),
            peak_A=peak(channel),max_port_A=peak(port),port_tail_A=float(port[-1]),switch_tail_A=float(channel[-1]),
            sense_max_V=peak(v('read_ref')),device_V=peak(volts),device_W=peak(power),device_J=energy(power),feed_J=energy(port**2*646),
            gate_V=[float(min(gate)),float(max(gate))],gate_tail_V=float(gate[-1]),end_latch_V=float(v('hold')[-1]),
            main_latch_V=float(v('lat')[-1]),main_gate_V=float(v('control')[-1]),restart=restart)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
