"""Compare an accessible center-tap shunt and heater polarity with each winding section."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from check_combined_amp_heaters import amp, trial
from check_output_shutdown import STEP, WINDOW, WATCH, rolling


def simulate(job, *, sample_check=None, short_cathode=False):
    models, xml, bav, case, nominal, fraction, drive, state = job
    def change(deck):
        # Only the bias-tap and lower-half winding references meet at red/yellow.
        # Each controlled winding is sensed at its physical common terminal.
        for winding in ('Et p_tap 0 core', 'Eb p_low 0 core'):
            assert deck.count(winding) == 1
            deck = deck.replace(winding,winding.replace(' 0 core',' htct core'))
        if state in ('upper_open','lower_open'):
            ref = 'D3 hv_a da' if state == 'upper_open' else 'D5 hv_b db'
            assert deck.count(ref) == 1
            deck = deck.replace(ref+' hvrect', 'Ropen '+ref.split(' ',1)[1]+' 1G')
        return deck.replace('.end\n','Rctsense htct 0 .1\n.end\n')
    def capture(deck):
        sp = amp.sp
        sp.load(deck)
        sp.cmd('option itl4=300')
        probes = ['v(htct)','v(heater)',*WATCH[:3]]
        if sample_check:
            probes.extend(WATCH[3:])
        sp.cmd('save '+' '.join(probes))
        end = 1.6
        sp.cmd(f'tran {STEP} {end} 0 {STEP}')
        t = np.asarray(sp.vector('time'))
        if len(t) < 2 or t[-1] < end-1e-8:
            raise ValueError(f'Transient stopped at {t[-1] if len(t) else 0}')
        grid = np.arange(round(end/STEP)+1)*STEP
        waves = [np.interp(grid,t,sp.vector(key)) for key in probes]
        sp.cmd('destroy all')
        if not np.isfinite(waves).all():
            raise ValueError('Nonfinite current or voltage samples')
        if sample_check:
            return sample_check(grid, waves)
        ct, phase, upper, lower, tap = waves
        ct = ct/.1
        n = round(WINDOW/STEP)
        def rms(wave):
            return np.sqrt(np.maximum(0.,rolling(wave**2,n)))
        upper_true, lower_true, tap_true = [rms(x) for x in (upper, lower, tap)]
        reference = np.maximum.reduce([upper_true, lower_true, tap_true])
        estimate = np.maximum(rms(ct*(phase>=0)), rms(ct*(phase<0)))
        # Include every valid window from start. Also report error near trip.
        relevant = reference>=.240
        error = estimate-reference
        return dict(ct_peak_A=float(max(abs(ct))), shunt_final_W=float(rms(ct)[-1]**2*.1),
                    kcl_max_A=float(max(abs(ct+tap+lower))), winding_final_Arms=[float(x[-1]) for x in (upper_true,lower_true,tap_true)],
                    estimated_final_Arms=float(estimate[-1]), actual_final_Arms=float(reference[-1]),
                    max_signed_error_A=float(max(error)),underread_max_A=float(max(-error)),
                    near_limit_windows=int(sum(relevant)),near_limit_max_abs_error_A=float(max(abs(error[relevant]))) if relevant.any() else None)
    return dict(rectifier=state,**trial(((models,xml,case,fraction,drive,0,128),bav,nominal,1.6),
                                        add_network=change,trace_probe=capture,branch_fault=('B','short') if short_cathode else None))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for part in ('sic','diode','bav'):
        parser.add_argument(part)
    args=parser.parse_args()
    cases=[('low_25W',220,.9,8.88,'intact'),('high_overload',120,1.1,100.,'intact'),
           ('upper_diode_open',120,1.1,100.,'upper_open'),('lower_diode_open',120,1.1,100.,'lower_open')]
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs=[((args.sic,args.diode),xml,args.bav,*case) for case in cases]
        with ProcessPoolExecutor(max_workers=2) as pool:
            rows=list(pool.map(simulate,jobs))
    (amp.AMP/'simulation/center-tap-detector.json').write_text(json.dumps(dict(checkpoint='CB-249',shunt_ohm=.1,
        window_s=WINDOW,step_s=STEP,rows=rows,hardware_verified=False),indent=1)+'\n')
