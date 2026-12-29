"""Measure turn-on, turn-off and charge balance on one temporary circuit."""
import numpy as np
from hashlib import sha256
import deck
sp=deck.original.m.sp

def solve(p,step=5e-6):
    d=deck.build(p)
    active=p['kind']=='gate'
    end=deck.STOP if active else .0006
    try:
        sp.logs.clear()
        sp.load(d)
        extra=' v(control) i(vcmd)' if active else ''
        if active and p.get('deg',12):extra+=' v(sense)'
        if p['kind']=='shunt':extra+=' i(v.xpre.vtrial)'
        sp.cmd('save v(screen) v(aftercut) v(pre) v(xpre.regin) v(xpre.s) v(xpre.g) v(xpre.g2) v(xpre.mid) i(vsw) i(vmeasure) i(vsupply) @b.xpre.breg[i]'+extra)
        sp.cmd(f'tran {step} {end} 0 {step}')
        def get(k):return np.asarray(sp.vector(k))
        t=get('time')
        assert t[-1]>=end-1e-9 and np.all(np.diff(t)>0),sp.logs[-6:]
        def v(k):return get('v('+k+')')
        def pk(x):
            assert np.all(np.isfinite(x))
            return float(np.max(abs(x)))
        ch=get('i(vsw)')
        terminal=get('i(vmeasure)')
        kcl=pk(terminal-get('i(vsupply)'))
        assert kcl<2e-6
        delta=v('xpre.regin')-v('pre')
        reg=get('@b.xpre.breg[i]')
        voltage=v('screen')-v('aftercut')
        gs=max(pk(v('xpre.g')-v('xpre.mid')),pk(v('xpre.g2')-v('xpre.s')))
        power=np.maximum(ch*voltage,0)
        # Compare the charge on the parallel capacitance up to the opening command.
        m=t<=deck.OFF
        err=float(np.trapezoid((ch-terminal)[m],t[m])-1e-9*(voltage[0]-voltage[m][-1]))
        result=dict(circuit_sha256=sha256(d.encode()).hexdigest(),samples=len(t),end_s=float(t[-1]),max_step_s=step,
            case=p,switch_A=pk(ch),input_A=pk(terminal),switch_V=pk(voltage),switch_peak_W=pk(power),
            switch_J=float(np.trapezoid(power,t)),reg_A=pk(reg),reg_delta_V=pk(delta),pass_gate_V=gs,
            over13_A=pk(reg[delta>13]) if np.any(delta>13) else 0.,
            active_endpoint_drop_V=float(voltage[m][-1]),port_kcl_A=kcl,parallel_Qerr_C=err)
        if active:
            g=v('control')
            threshold=p.get('threshold',4)
            off=t>=deck.OFF
            threshold_hit=np.flatnonzero(off & (g<threshold))
            source=v('sense')-v('aftercut') if p.get('deg',12) else np.zeros(len(t))
            result.update(max_sense_V=pk(source),max_switch_gate_V=pk(g-source),
                switch_only_W=pk((voltage-source)*ch),source_pair_W=pk(source*ch),
                source_pair_J=float(np.trapezoid(np.maximum(source*ch,0),t)),
                sharp_drop_V=float(voltage[m][-1]),sink_A=float(max(get('i(vcmd)'))),gate_end_V=float(g[m][-1]),
                gate_peak_V=pk(g),opening_us=1e6*float(t[threshold_hit[0]]-deck.OFF) if len(threshold_hit) else None,
                gate_at_150us_V=float(np.interp(deck.OFF+.00015,t,g)),
                current_after_150us_A=pk(ch[t>=deck.OFF+.00015]))
        if p['kind']=='shunt':
            z=get('i(v.xpre.vtrial)')
            result.update(clamp_A=pk(z),clamp_J=float(np.trapezoid(np.maximum(z*delta,0),t)))
        return result
    finally:
        sp.cmd('destroy all')
