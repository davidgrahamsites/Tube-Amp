"""Replay four simultaneous ADS131M04 input channels against the six-tube waveforms."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess

import numpy as np

from check_center_tap_detector import amp, simulate, rolling, WINDOW

RATE = 32000
OS = 8  # Numerical substeps in the data-rate period for the sinc-cubed envelope.
LIMITS = (.260, .140)


def digitized(grid, adc_in, fs):
    fine = np.arange(0.,grid[-1],1/(RATE*OS))
    filt = np.ones(OS)/OS
    kernel = np.convolve(np.convolve(filt,filt),filt)
    signals = []
    for wave, full in zip(adc_in,fs):
        uniform = np.clip(np.interp(fine,grid,wave),-full,full)
        padded = np.pad(uniform,(len(kernel)-1,0),mode='edge')
        signals.append(np.convolve(padded,kernel,mode='valid'))
    for offset in (0,OS//2):
        # Quantization is included; the assumed ±5% end-to-end threshold budget
        # is much larger than one ADC count. Saturation is separately flagged.
        arrays = [np.rint(a[offset::OS]/full*(2**23-1))*full/(2**23-1)
                  for a,full in zip(signals,fs)]
        yield offset, fine[offset::OS], arrays


def sampled(grid, waves):
    ct, phase, upper, lower, tap, tube_a, tube_b = waves
    dt = grid[1]-grid[0]
    original_window = round(WINDOW/dt)
    rms_truth = np.maximum.reduce([np.sqrt(np.maximum(0.,rolling(i*i,original_window)))
                                   for i in (upper,lower,tap)])
    tube_truth = np.maximum(rolling(tube_a,original_window),rolling(tube_b,original_window))
    adc_in = [ct,phase/12,tube_a/2,tube_b/2]
    fs = [.3,1.2,1.2,1.2]  # gain four on the 100 milliohm shunt, one elsewhere.
    peaks = [float(np.max(abs(wave))) for wave in adc_in]
    phases = []
    for offset, times, arrays in digitized(grid, adc_in, fs):
        shunt, heater, a, b = arrays
        n = round(RATE*WINDOW)
        ts = times[n-1:]
        first = np.sqrt(np.maximum(0.,rolling((shunt/.1*(heater>=0))**2,n)))
        second = np.sqrt(np.maximum(0.,rolling((shunt/.1*(heater<0))**2,n)))
        results = []
        for obs,ref,trip in [(np.maximum(first,second),rms_truth,LIMITS[0]),
                             (np.maximum(rolling(2*a,n),rolling(2*b,n)),tube_truth,LIMITS[1])]:
            true = np.interp(ts,grid[original_window-1:],ref)
            indices = np.flatnonzero(obs>=1.05*trip)
            lows = np.flatnonzero(obs>=.95*trip)
            results.append(dict(max_A=float(max(obs)), max_underread_A=float(max(0.,max(true-obs))),
                                final_estimated_A=float(obs[-1]), final_true_A=float(true[-1]),
                                first_early_s=float(ts[lows[0]]) if len(lows) else None,
                                first_late_s=float(ts[indices[0]]) if len(indices) else None))
        phases.append(dict(sample_offset_us=1e6*offset/(RATE*OS),ht=results[0],tube=results[1]))
    return dict(input_abs_peak_V=peaks,input_fullscale_V=fs,adc_clipped=any(p>f for p,f in zip(peaks,fs)),
                phases=phases)


def check(job):
    case, short = job
    return simulate(case,sample_check=sampled,short_cathode=short)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args = parser.parse_args()
    rated = json.loads((amp.AMP/'simulation/combined-rated-power.json').read_text())['groups']
    cases = [(f'rated_{g["nominal_V"]}',g['nominal_V'],.9,g['rows'][-1]['simulation']['pickup_mVpk'],'intact',False) for g in rated]
    cases.extend([('high_idle',220,1.1,0.,'intact',False),('overload',120,1.1,100.,'intact',False),
                  ('upper_open',120,1.1,100.,'upper_open',False),('lower_open',120,1.1,100.,'lower_open',False),
                  ('B_short',220,1.1,1000.,'intact',True)])
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [(((args.sic,args.diode),xml,args.bav,*case[:-1]),case[-1]) for case in cases]
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(check,jobs))
    (amp.AMP/'simulation/sampled-trip.json').write_text(json.dumps(dict(checkpoint='CB-251',adc='ADS131M04',
        rate=RATE, numerical_substeps=OS, nominal_limits_A=LIMITS,window_s=WINDOW,rows=rows,hardware_verified=False),indent=1)+'\n')
