"""Compare loaded phase-inverter and EL34 grid recovery against a quiet control."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

import spice_runtime as sp

AMP = Path(__file__).resolve().parents[1]
HD = AMP.parent/'component-selection/heater-divider-rating/results'
SOURCE = HD/'headroom-clean-26711-9000.cir'
REFERENCE = HD/'headroom-clean-26711-9000.json'
NODES = ('PI_P1', 'PI_P2', 'GRID_A_FEED', 'GRID_B_FEED', 'EL34_GA', 'EL34_GB',
         'K_A', 'K_B', 'EL34_SA', 'EL34_SB', 'SPEAKER')
START, STOP, END = 100, 160, 240  # integer 1 kHz cycles


def capture(level, steps):
    deck = SOURCE.read_text()
    source = 'VSOURCE PICKUP 0 DC 0 AC 0 SIN(0 0.009 1000)'
    if deck.count(source) != 1 or deck.count('Bg\tG   K\tI=(URAMP(V(G,K)+1)^1.5)*50E-6') != 1:
        raise ValueError('HD-010 source or grid model changed')
    # Envelope changes at zero crossings. A 3 mV signal remains throughout recovery.
    stimulus = f'Bpickup PICKUP 0 V=(.003+{level-.003:.8f}*(u(time-.1)-u(time-.16)))*sin(6283.185307179586*time)'
    sp.load(deck.replace(source, stimulus))
    sp.cmd('op')
    sp.cmd('save ' + ' '.join('v('+n.lower()+')' for n in NODES))
    step = .001/steps
    sp.cmd(f'tran {step} .240 0 {step}')
    t = np.asarray(sp.vector('time'))
    if len(t) < steps*END*.97 or t[-1] < .240-1e-10:
        raise ValueError(('truncated simulation', t[-1], sp.logs[-10:]))
    # Uniform, synchronized samples for the fundamental, DC means and dissipations.
    phase = np.arange(256)/256
    grid = (np.arange(END)[:, None]+phase)*.001
    waves = {n: np.interp(grid, t, sp.vector('v('+n.lower()+')')) for n in NODES}
    if not all(np.isfinite(w).all() for w in waves.values()):
        raise ValueError('nonfinite signal')
    basis = 2*np.exp(-2j*np.pi*phase)
    def fundamental(n):
        return np.mean(waves[n]*basis, axis=1)
    metrics = {'speaker_Vpk': abs(fundamental('SPEAKER'))}
    for side, plate in zip('AB', ('PI_P1', 'PI_P2')):
        gk = waves['EL34_G'+side]-waves['K_'+side]
        screen = waves['EL34_S'+side]
        # HD-010's 6CA7 model defines this conduction term separately from displacement current.
        grid_current = np.maximum(gk+1, 0)**1.5 * 50e-6
        metrics.update({side+'_grid_DC_V': gk.mean(axis=1), side+'_grid_peak_V': gk.max(axis=1),
                        side+'_grid_peak_mA': 1000*grid_current.max(axis=1),
                        side+'_plate_Vpk': abs(fundamental(plate)),
                        side+'_grid_Vpk': abs(fundamental('EL34_G'+side)),
                        side+'_screen_W': ((380-screen)/4700*(screen-waves['K_'+side])).mean(axis=1)})
    for kind, a, b in [('plate', 'PI_P1','PI_P2'), ('grid','EL34_GA','EL34_GB')]:
        metrics[kind+'_phase_separation_deg'] = abs(np.angle(fundamental(a)/fundamental(b), deg=True))
    return {key: [round(float(x), 8) for x in data[START-10:]] for key, data in metrics.items()}


def study():
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if digest != json.loads(REFERENCE.read_text())['deck_sha256']:
        raise ValueError('HD-010 source hash changed')
    cases = []
    for steps in (96,192):
        quiet = None
        for level in (.003,.009,.018):
            raw = subprocess.check_output([sys.executable, __file__, str(level), str(steps)], timeout=240)
            curves = json.loads(raw.splitlines()[-1])
            if quiet is None:
                quiet = curves
            # The reported cycle is the first after which every remaining cycle passes.
            index = STOP-(START-10)
            err = np.abs(np.array(curves['speaker_Vpk'][index:])/quiet['speaker_Vpk'][index:]-1)
            shifts = [np.array(curves[k][index:])-quiet[k][index:] for k in ('A_grid_DC_V','B_grid_DC_V')]
            failed = np.flatnonzero((err>.01)|(np.abs(shifts[0])>.5)|(np.abs(shifts[1])>.5))
            recover = int(failed[-1]+1) if failed.size else 0
            cases.append(dict(pickup_peak_V=level, steps_per_cycle=steps,
                              final_loud_cycle={k:v[index-1] for k,v in curves.items()},
                              first_quiet_cycle_grid_shift_V=[float(s[0]) for s in shifts],
                              first_quiet_speaker_error_pct=float(100*err[0]),
                              recovery_ms=recover if recover < len(err)-2 else None, curves=curves))
    result = dict(checkpoint='CB-195', source=SOURCE.name, source_sha256=digest,
                  raw_rails_V=[400,380,267.11,-40], load_ohm=8, frequency_Hz=1000,
                  quiet_peak_V=.003, burst_ms=[START,STOP], end_ms=END,
                  curves_first_cycle_ms=START-10, physical_validation=False, cases=cases)
    (AMP/'simulation/grid-recovery.json').write_text(json.dumps(result, separators=(',',':'),allow_nan=False)+'\n')


if __name__ == '__main__':
    if len(sys.argv) == 3:
        print(json.dumps(capture(float(sys.argv[1]),int(sys.argv[2])), allow_nan=False))
    else:
        study()
