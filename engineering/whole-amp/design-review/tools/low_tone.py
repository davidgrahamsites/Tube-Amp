"""Apply the CB-441 20 Hz strong sine to the one-stage return at R616 = 560 ohm."""
from pathlib import Path
import json
import sys
import numpy as np

from cb495_fixture import calibration_base, fixture_hash, trial
from return_transients import calibrated, LIMITS, harmonic_metrics
from native_checks import OUT


def run(deck, steps):
    hz = 20
    signal = trial.change(deck, 'VINPUT pedal 0 DC 0 AC 1', trial.signal_source('pedal', hz, 1.35))
    nodes = ('fx_return','srcp','srcn','fp','fn','ex')
    t, waves, actual, solver = trial.run_waveform(signal, hz, 1/(hz*steps), nodes)
    if not (np.all(np.diff(t)>0) and t[0] <= 16/hz and t[-1] >= 18/hz - 1e-9):
        raise ValueError(('incomplete times',t[0],t[-1]))
    phase = np.arange(8192)/8192
    grid = (17+phase)/hz
    def sample(name):
        return np.interp(grid, t, waves[name])
    def fundamental(y):
        return float(2*abs(np.fft.rfft(y)[1])/len(y))
    level = trial.levels(t, waves['fx_return'], hz)
    y = sample('fx_return')
    metric = harmonic_metrics(y, hz*len(y), hz, 10)
    assert abs(metric['THD_pct']-level['harmonics_2to10_percent']) < 1e-7
    assert abs(fundamental(y)-level['fundamental_Vpk']) < 1e-7
    v = fundamental(sample('ex')-sample('fn'))
    lo, hi = LIMITS[str(hz)]
    return dict(steps_per_period=steps, raw_points=len(t), solver=solver, deck_sha256=fixture_hash(actual),
                max_step_s=1/(hz*steps), JR1=level, coherent_check=metric,
                signed_margin_V=min(fundamental(y)-lo, hi-fundamental(y)),
                driven_Vpk=fundamental(sample('fp')-sample('fn')),
                bridge_Vpk=fundamental(sample('srcp')-sample('srcn')),
                magnetizing_branch_Vpk=v, sinusoidal_linkage_Vs=v/(2*np.pi*hz),
                magnetizing_fundamental_Apk=v/(2*np.pi*hz*.1))


def main(sic, tlv):
    base, inputs = calibration_base(sic,tlv)
    deck, leg, small = calibrated(base,1500,820,560)
    rows=[]
    for steps in (1200,2400):
        print('20 Hz return, steps per period',steps,flush=True)
        row=run(deck,steps)
        print(row['JR1'],row['magnetizing_fundamental_Apk'],flush=True)
        rows.append(row)
    change=abs(rows[1]['JR1']['fundamental_Vpk']-rows[0]['JR1']['fundamental_Vpk'])
    result=dict(hardware_verified=False, source=inputs, R616_ohm=560, R909_leg_ohm=leg,
                low_level_1k_Vrms=small, tone_Hz=20, pedal_Vpk=1.35, assumed_Lmag_H=.1,
                reference_Vpk=LIMITS['20'], runs=rows, refinement_change_V=change,
                limits='Average bridge, nominal linear winding, spring active with old wet mixer. Flux linkage is for the 20 Hz fundamental only. No saturation, core area, installed winding or current limit proof.')
    (OUT/'low-tone.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
