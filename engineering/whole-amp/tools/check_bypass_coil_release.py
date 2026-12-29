"""Replay loss of coil enable with an independently powered bypass coil."""
from itertools import product
from pathlib import Path
import hashlib
import json
import math
import numpy as np
import spice_runtime as sp

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT/'control-switching/fast-clamp-contract.json'
PICKUP = ROOT/'aux-supply/results/relay-pickup.json'
START = .002
TARGET_A = .001


def simulate(supply, resistance, inductance, mode, drive, clamp, timestep, clamp_slope=.276):
    # The branch starts in steady state with a live command. The coil rail
    # stays up through the entire transient, including complete control loss.
    opens = drive == 'unpowered'
    ctl = '1' if opens else f'PWL(0 1 {START} 1 {START+1e-7} 0)'
    connect = f'PWL(0 1 {START} 1 {START+1e-7} 0)' if opens else '1'
    if drive == 'stuck_on':
        ctl = '1'
    # A near-zero forward drop gives a slower tail than a real flyback diode.
    path = 'Bfly drain rail I=max(0,(V(drain,rail)-.001)/.002)' if mode == 'diode' else ''
    deck = f"""Bypass coil electrical release
Vrail rail 0 {supply}
Vcommand cmd 0 {ctl}
Elogic logic 0 cmd 0 5
Rout logic out 100
Vpresent present 0 {connect}
Slogic out gate present 0 logic_sw
.model logic_sw SW(Ron=1 Roff=1T Vt=.5 Vh=.01)
Ipartial 0 gate 10u
Rgate gate 0 4700
Cgate gate 0 4n
Sw drain 0 gate 0 driver
.model driver SW(Ron=.1 Roff=1G Vt=.65 Vh=.005)
Lcoil rail rcoil {inductance}
Rcoil rcoil drain {resistance}
Bclamp drain 0 I=max(0,(V(drain)-{clamp})/{clamp_slope})
{path}
.options method=gear reltol=.00005
.end"""
    sp.load(deck)
    try:
        sp.cmd('save i(lcoil) v(gate) v(drain)')
        sp.cmd(f'tran {timestep} .13 0 {timestep}')
        t = np.asarray(sp.vector('time'))
        i = np.asarray(sp.vector('i(lcoil)'))
        v = np.asarray(sp.vector('v(drain)'))
        gate = np.asarray(sp.vector('v(gate)'))
        assert t[-1] >= .13-1e-9 and i[0] > TARGET_A
        after = t > START
        released = np.flatnonzero(after & (i <= TARGET_A))
        off = np.flatnonzero(after & (gate <= .645))
        heat = np.maximum(0, (v-clamp)/clamp_slope) * v
        return dict(inductance_H=inductance, resistance_ohm=resistance, mode=mode, drive=drive,
                    step_s=timestep, current_at_loss_A=float(i[0]), end_A=float(i[-1]),
                    gate_off_s=float(t[off[0]]-START) if off.size else None,
                    to_1mA_s=float(t[released[0]]-START) if released.size else None,
                    peak_drain_V=float(max(v)), clamp_energy_J=float(np.trapezoid(heat,t)),
                    deck_sha256=hashlib.sha256(deck.encode()).hexdigest())
    finally:
        sp.cmd('destroy all')


if __name__ == '__main__':
    pickup = json.loads(PICKUP.read_text())
    candidate = next(row for row in pickup['settings'] if row['setting_V']==pickup['candidate_setting_V'])
    supply = candidate['high_V']
    tvs = json.loads(CONTRACT.read_text())['tvs']
    clamp = tvs['vbr_min_25C_V']*(1+tvs['alpha_max_per_C']*(tvs['cold_C']-25))
    rows = []
    for temp, inductance, mode, drive in product((0,85), (.05,.5,1,2),
            ('diode','tvs_only'), ('inhibited','unpowered')):
        r = 150*.9*(1+.00393*(temp-25))
        row = simulate(supply,r,inductance,mode,drive,clamp,8e-6)
        reverse = 0 if mode == 'diode' else clamp-supply
        exact = inductance/r*math.log((row['current_at_loss_A']+reverse/r)/(TARGET_A+reverse/r))
        assert abs(row['to_1mA_s'] - exact - row['gate_off_s']) < .00025
        rows.append(dict(row,coil_C=temp,decay_formula_s=exact))
    limiting = max((r for r in rows if r['mode']=='tvs_only'),key=lambda r:r['to_1mA_s'])
    fine = simulate(supply,limiting['resistance_ohm'],limiting['inductance_H'],'tvs_only',
                    limiting['drive'],clamp,2e-6)
    stuck = simulate(supply,limiting['resistance_ohm'],2,'tvs_only','stuck_on',clamp,8e-6)
    assert stuck['to_1mA_s'] is None and abs(fine['to_1mA_s']-limiting['to_1mA_s'])<20e-6
    result = dict(checkpoint='CB-280', supply_V=supply, tvs_low_knee_V=clamp,
                  target_A=TARGET_A, rows=rows, refinement=fine, failed_driver=stuck,
                  model='Ideal enable loss at t=2 ms. Switch model and lumped gate charge. Contact motion excluded.',
                  pickup_sha256=hashlib.sha256(PICKUP.read_bytes()).hexdigest(), hardware_verified=False)
    (ROOT/'simulation/bypass-coil-release.json').write_text(json.dumps(result,indent=1)+'\n')
