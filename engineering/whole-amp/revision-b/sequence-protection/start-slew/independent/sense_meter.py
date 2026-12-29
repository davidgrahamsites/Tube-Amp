"""Measure the dynamic reservoir, comparator, run memory, discharge and stress."""
import numpy as np
from hashlib import sha256
import guard_trial as g
sp=g.sp

def run(p):
    d=g.build(p)
    end=p.get('ms',4.)*1e-3
    step=p.get('ns',100)*1e-9
    try:
        sp.logs.clear()
        sp.load(d)
        sp.cmd('save v(pre) v(load) v(sense) v(aftercut) v(control) v(neg) v(drain) v(lat) v(detect) v(logic) v(enable) v(watch) v(drive) i(vsw) i(vrefresh)')
        sp.cmd(f'tran {step} {end} 0 {step}')
        t=np.asarray(sp.vector('time'))
        assert t[-1]>=end-1e-10 and np.all(np.diff(t)>0),sp.logs[-4:]
        def v(n):
            a=np.asarray(sp.vector(n if '('in n else f'v({n})'))
            assert np.isfinite(a).all()
            return a
        def pk(x):return float(np.max(np.abs(x)))
        def first(cond):
            points=np.flatnonzero(cond)
            return float(t[points[0]]*1e6) if len(points) else None
        def last_on(cur):
            hot=np.flatnonzero(abs(cur)>=1e-4)
            if not hot.size or hot[-1]+1==len(t):return None
            return float(1e6*t[hot[-1]+1])
        def energy(y):return float(np.trapezoid(np.maximum(y,0),t))
        cap=p.get('cap_u',45)*1e-6
        bus=p.get('bus',550)
        corner=g.CORNERS[p.get('corner',31)]
        rail=v('pre')
        ch=v('i(vsw)')
        source=v('sense')-v('aftercut')
        terminal=(v('load')-rail)/646
        current=(rail-v('detect'))/(1e14 if p.get('pickup_open')else corner['hi'])
        net=terminal-rail/111000-current
        qerr=float(np.trapezoid(net,t)-cap*(rail[-1]-rail[0]))
        sw=bus-v('sense')
        sense_err=pk(source-22.8*ch)
        lat=v('lat')
        gate=v('control')
        off=last_on(ch)
        trip=first(v('detect')>=corner['ref']+p.get('od',.020))
        held=first((t>100e-6)&(lat<.5))
        drop=first((t>100e-6)&(v('logic')<.5))
        static=first(rail>=corner['static'])
        full=first(v('detect')>=corner['ref']+.020)
        budget=first(rail>=297.4)
        rise=first(rail>=300)
        gap=first((t>100e-6)&(source>=p.get('limit',2.18)))
        def delta(origin):return off-origin if off is not None and origin is not None else None
        # Each capacitor is on the local floating side. Keep discharge and receiver source energy separate.
        shunt=(gate-v('drain'))/(1e12 if p.get('stuck_open') else 90.93)
        bias=v('i(vrefresh)')
        ready=(t>=20e-6)&(t<100e-6)
        bias_W=bias*(9.4 if p.get('weak')else 11.)
        def mean(x,cond):return float(np.trapezoid(x[cond],t[cond])/(t[cond][-1]-t[cond][0]))
        valid=(t>200e-6)&(v('logic')>.95)
        after=t>(off or t[-1]*1e6)*1e-6
        return dict(case=p,hash=sha256(d.encode()).hexdigest(),samples=len(t),end_s=float(t[-1]),dt_s=float(max(np.diff(t))),
            rail_peak_V=pk(rail),rail_end_V=float(rail[-1]),static_us=static,sense_event_us=trip,full_od_us=full,
            boundary_us=budget,source_event_us=gap,latch_clear_us=held,command_low_us=drop,
            open_us=off,over300_us=rise,static_to_off_us=delta(static),full_to_off_us=delta(full),
            sense_to_off_us=delta(trip),at_297_4_to_off_us=delta(budget),overcurrent_to_off_us=delta(gap),
            fault_to_off_us=delta(p.get('fault_us',100)),current_150us_A=float(np.interp(.00025,t,ch)),
            switch_peak_A=pk(ch),switch_peak_W=pk(sw*ch),switch_J=energy(sw*ch),
            switch_final_A=float(ch[-1]),source_peak_V=pk(source),gate_peak_V=pk(gate-source),gate_end_V=float(gate[-1]),
            gate_initial_V=float(gate[0]),sense_error_V=sense_err,charge_error_C=qerr,clamp_peak_A=pk(shunt),
            clamp_peak_W=pk(v('drain')*shunt),clamp_J=energy(v('drain')*shunt),shunt_R_J=energy((gate-v('drain'))*shunt),
            feed_J=energy(terminal**2*646),feed_peak_W=646*pk(terminal)**2,
            bias_peak_A=pk(bias),bias_peak_V=pk(v('neg')),bias_power_W=mean(bias_W,ready),
            bias_run_W=mean(bias_W,valid) if p.get('event')=='boot' and np.count_nonzero(valid)>2 else None,
            latch_initial_V=float(lat[0]),latch_end_V=float(lat[-1]),latch_first_high_us=first(lat>.5),
            latch_recovers=bool(np.any((t>500e-6)&(lat>.5))),
            recharge_after_open_V=float(np.max(rail[after])-rail[after][0]) if np.any(after) else None,
            final_dv_dt_Vps=float(net[-1]/cap),sense_peak_V=pk(v('detect')))
    finally:sp.cmd('destroy all')
