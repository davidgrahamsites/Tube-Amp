"""Simulate the proposed optical-mute driver and both 12 V relay coils."""
from pathlib import Path
import sys

import numpy as np

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from check_buffered_selector import POLES
from check_pedal_loop import sp


def pwl(points):
    return 'PWL(' + ' '.join(f'{t:.11g} {v:.11g}' for t, v in points) + ')'


def simulate(lines, stop, step, names):
    sp.load('\n'.join(lines + ['.end']))
    try:
        sp.cmd(f'tran {step} {stop} 0 {step}')
        times = np.array(sp.vector('time'))
        assert times[-1] >= stop - 1e-10, (times[-1], stop)
        return times, {n: np.array(sp.vector(n)) for n in names}
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def comparator(name, out, positive, negative, offset):
    sense = f'0.5*(1-tanh((v({positive})-v({negative})-({offset}))*1000))'
    enable = '0.5*(1+tanh((v(p12)-2)/.2))'
    return [f'B{name}drive {name}d 0 V={enable}*{sense}',
            f'R{name}prop {name}d {name}s 1k', f'C{name}prop {name}s 0 600p',
            f'B{name} {out} 0 I=v({out})*(1e-9+v({name}s)/30)']


def driver(command, *, fast=0, inductance=3.99, coil_ohm=960, v5='5', v12='12',
           positive='15', negative='-15', led_open=False, reset_gate=False, reset_signal=None, base_pulldown=1800):
    # RF and the ladder move the two mute boundaries toward or away from the relay threshold.
    scale = (1 + .01 * fast) * (1 + .05 * fast)
    outer, inner = 2000*(1 + .01*fast), 8200*(1 - .01*fast)
    lines = ['Transfer mute controller', '.temp 25', '.options method=gear reltol=.0001',
             f'Vpos pos 0 {positive}', f'Vneg neg 0 {negative}', f'Vp5 p5 0 {v5}',
             f'Vp12 p12 0 {v12}', f'Vcmd cmd 0 {command}', 'Bchq chq 0 V=v(p5)*v(cmd)',
             f'Rt chq b {27000*scale}', 'Ct b 0 1u', f'Rl1 p5 vh {outer}',
             f'Rl2 vh vm {inner}', f'Rl3 vm vl {inner}', f'Rl4 vl 0 {outer}',
             'Rs b bh 220k', 'Rf relay_g bh 10meg', 'Rpu p5 relay_g 10k',
             'R331 relay_g ch_gate 1k', 'R332 ch_gate 0 100k',
             'BQ1 coil_ch 0 I=v(coil_ch)*(1e-9+10*(1+tanh((v(ch_gate)-1.25)/.12)))',
             'Cgs ch_gate 0 500p', 'Cds coil_ch 0 100p', 'Cgd coil_ch ch_gate 50p',
             'Rw1 p5 w 10k', 'Rw2 w wx 18k', 'Rpg p12 pg 22k', 'Cpg pg 0 47u',
             'Dpg pg p12 BAT54', 'Rd1 pg pgs 180k', 'Rd2 pgs 0 100k',
             'Rb xdo qb 22k', 'Rbe qb pos 22k', 'Qp qc qb pos Q2N3906',
             f'Rled qc la {1e12 if led_open else 1000}', 'Vled la las 0',
             'Dleds las lm DLED', 'Dledn lm lk DLED', 'Dz neg lk DZ20',
             '.model Q2N3906 PNP(IS=1E-14 VAF=100 BF=200 IKF=.4 XTB=1.5 BR=4 CJC=4.5p CJE=10p RB=20 RC=.1 RE=.1 TR=250n TF=350p ITF=1 VTF=2 XTF=3)',
             '.model BAT54 D(Is=.1u Rs=2.2 N=1 Cjo=12p M=.3 Eg=.69 Xti=2)',
             '.model D1N4007 D(Is=7.02n Rs=.0341 N=1.8 Cjo=10p tt=5u)',
             '.model DZ20 D(Is=1e-14 Rs=15 Bv=20 Ibv=5m)',
             '.model DLED D(Is=6e-14 N=1.75 Rs=4)']
    if reset_gate:
        # The optional stage draws QEN emitter current only from the powered reset output.
        # The source models U1.8 at 50 ohms. It cannot source current when +5 V is absent.
        lines.remove('Rb xdo qb 22k')
        if reset_signal is None:
            lines.append('Breset reset_driver 0 V=v(p5)*.5*(1+tanh((v(p5)-4.65)/.03))')
        else:
            lines.append(f'Vreset reset_driver 0 {reset_signal}')
        lines += ['Rreset reset_driver reset_n 50', 'Qen en_c en_b reset_n Q2N3906',
                  'Roff en_b reset_n 100k', 'Renable en_b xdo 22k',
                  'Rdrive en_c sw_b 6.8k', f'Rdisable sw_b 0 {base_pulldown}',
                  'Qsw sw_c sw_b 0 QNPN', 'Rb sw_c qb 22k',
                  '.model QNPN NPN(IS=6.7f BF=150 VAF=75 RB=20 CJE=5p CJC=4p TF=.4n TR=100n)']
    for coil in ('k1', 'k2'):
        lines += [f'V{coil} p12 {coil}a 0', f'L{coil} {coil}a {coil}b {inductance}',
                  f'R{coil} {coil}b coil_ch {coil_ohm}']
    lines += [f'D{ref} coil_ch p12 D1N4007' for ref in (331, 332, 333)]
    for name, out, ip, im, offset in [('A','relay_g','bh','vm',0), ('B','wx','b','vl',-.009),
                                       ('C','wx','vh','b',-.009), ('D','xdo','w','pgs',.009)]:
        lines += comparator(name, out, ip, im, fast*offset)
    return lines


def crossings(t, y, threshold, rising):
    sign = 1 if rising else -1
    idx = np.flatnonzero((sign*(y[:-1]-threshold)<0) & (sign*(y[1:]-threshold)>=0))
    return [float(t[i]+(t[i+1]-t[i])*(threshold-y[i])/(y[i+1]-y[i])) for i in idx]


def solve(command, stop, step=1e-5, **options):
    names = ['vk2#branch','vled#branch','v(relay_g)','v(p5)','v(p12)']
    return simulate(driver(command, **options), stop, step, names)
