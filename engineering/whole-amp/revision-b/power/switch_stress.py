"""Charge a cold preamp from a 550 V source. Compare the cubic command with abrupt turn-on.

No operating commands or device qualification. This fixture isolates the first few milliseconds.
"""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
import numpy as np

import models as m
import preamp_switch as sw

AB=(-2.5,-4.5)
BA=AB[::-1]
START=.0001
TAIL=.0005


def schedule():
    for rise in (0.,.0001,.0005,.001,.002,.005):
        yield dict(rise=rise)
    for absent,pair,stray,resistance in product((True,False),(AB,BA),(.5,2.),(646,714)):
        yield dict(absent=absent,pair=pair,stray=stray,resistance=resistance,step=.2e-6)
    for knee,missing in product((19.,22.,25.4),('1','2')):
        yield dict(missing=missing,knee=knee)
    for failure in ('Rfail D MID .001','Rfail MID S .001'):
        yield dict(failure=failure)
    yield dict(step=.05e-6)


def build(rise,pair,absent,knee,missing,stray,resistance,failure):
    start=START
    # Share the switch law with the complete start. At rise=0 use the ideal switch control.
    body=f"""Isolated pass circuit
.options reltol=1e-4 abstol=1e-11 vntol=1e-7 method=gear maxord=2
Vbus screen 0 550
Vsupply screen cb482port 0
Vsw cb482port cb482sw 0
Vcmd cutcmd 0 PWL(0 0 {start} 0 {start+(rise or 1.e-8)} 1)
Scut cb482sw aftercut cutcmd 0 switch_pre
.model switch_pre SW(Ron=12.5 Roff=1T Vt=.5 Vh=.02)
Cstray cb482port aftercut 1n
Cpre pre 0 90u
Rpreload pre 0 96900
R35 discard 0 1
Bbias1 discard 0 I=0
Bbias2 discard 0 I=0
Bpass discard 0 I=0
Dpass discard 0 unused
Rprogram discard 0 1
.end
"""
    d=m.pass_stage(body,r=resistance,vt=pair,delay=12 if absent else 0,
                   parasitic=stray,knee=knee,bypass=missing,extra=failure)
    if rise:d=sw.ramp(d)
    assert 'discard' not in d
    return d


def check(rise=sw.STEP_S,step=.1e-6,pair=AB,absent=True,knee=25.4,
          missing='',stray=1.,resistance=646,failure=''):
    d=build(rise,pair,absent,knee,missing,stray,resistance,failure)
    sp=m.sp
    end=START+rise+TAIL
    try:
        sp.load(d)
        sp.cmd('save v(cutcmd) v(screen) v(aftercut) v(pre) v(xpre.regin) v(xpre.s) v(xpre.mid) v(xpre.g) v(xpre.g2) i(vsw) i(vsupply) i(vmeasure) @b.xpre.breg[i]')
        sp.cmd(f'tran {step} {end} 0 {step}')
        t=np.asarray(sp.vector('time'))
        assert t[-1]>=end-1e-9 and np.all(np.diff(t)>0),sp.logs[-10:]
        def v(x):
            w=np.asarray(sp.vector(x))
            assert w.shape==t.shape and np.all(np.isfinite(w)),x
            return w
        def node(name):return v('v('+name+')')
        def absmax(y):return float(max(abs(y)))
        def cost(y):return float(np.trapezoid(y,t))
        x=node('screen')-node('aftercut')
        j=v('i(vsw)')
        terminal=v('i(vmeasure)')
        assert absmax(v('i(vsupply)')-terminal)<1.e-6
        q=node('cutcmd')
        if rise:
            err=absmax(j-x*(sw.OFF_SIEMENS+q**3/sw.ON_OHM))
            assert err<2.e-5,err
        else:err=None
        reg=node('xpre.regin')
        delivered=cost(j-terminal)
        balance=delivered/(1e-9*(x[0]-x[-1]))-1
        return dict(raw_V=550,conductance_ramp_s=rise,max_step_s=step,pair_V=pair,failed_backup=missing,
            references_disabled=absent,zener_trial_V=knee,parasitic_factor=stray,series_ohm=resistance,pass_fault=failure,
            solver_points=len(t),net_sha256=sha256(d.encode()).hexdigest(),
            terminal_peak_A=absmax(terminal),switch_peak_A=absmax(j),switch_peak_W=float(max(x*j)),
            switch_energy_J=cost(np.maximum(x*j,0.)),charge_balance_fraction=float(balance),
            regulator_A=absmax(v('@b.xpre.breg[i]')),regulator_V=absmax(reg-node('pre')),
            feed_peak_A=absmax(node('xpre.s')-reg)/resistance,command_error_A=err,
            gate_peak_V=max(absmax(node('xpre.g')-node('xpre.mid')),absmax(node('xpre.g2')-node('xpre.s'))),
            aftercut_end_V=float(node('aftercut')[-1]))
    finally:
        sp.cmd('destroy all')


def main():
    rows=[]
    for i,job in enumerate(schedule()):
        r=check(**job)
        rows.append(r)
        print(i,r['switch_peak_W'],r['terminal_peak_A'],r['charge_balance_fraction'],flush=True)
    selected=[r for r in rows if r['conductance_ramp_s']==sw.STEP_S]
    assert rows[0]['terminal_peak_A']>.1 and rows[1]['terminal_peak_A']>.1
    assert len(selected)==26 and len(rows)==31
    assert all(r['gate_peak_V']<20 and r['regulator_V']<40 and r['regulator_A']<.100 and
               r['terminal_peak_A']<.100 and abs(r['charge_balance_fraction'])<.005 for r in selected)
    assert abs(rows[4]['terminal_peak_A']-rows[-1]['terminal_peak_A'])<1e-4
    doc=dict(scope='550 V step into the isolated pass circuit. Bus precharged. Output 90 uF. Preload 96.9 kilohms. 1 nF parallel capacitance. Only switch off conductance. No dark current source or body diode.',
        cases=rows,selected_count=len(selected),hardware_verified=False,
        selected='Cubic conductance command over two milliseconds, separate fast turnoff.',
        exclusions='The abrupt control depends on the ideal switch and solver transition. Treat only its excessive current as meaningful. No post-short rating, cooling or safe operating area proof.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(sw.__file__),Path(m.__file__),Path(m.legacy.__file__))})
    (m.OUT/'cutoff.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':main()
