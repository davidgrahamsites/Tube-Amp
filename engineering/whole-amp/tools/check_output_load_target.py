"""Bracket the 25 W output and sampled distortion for three reflected primary loads."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from check_grid_recovery import AMP, SOURCE, REFERENCE
import spice_runtime as sp


def measure(primary, drive, steps):
    # Preserve the loaded feedback tap ratio. Vary the secondary turns as a pair.
    original = SOURCE.read_text()
    lines = original.splitlines()
    count = 0
    for i, line in enumerate(lines):
        if line.startswith(('LSLOW ', 'LSHIGH ')):
            terminals, value = line.rsplit(' ', 1)
            lines[i] = f'{terminals} {float(value)*7600/primary:.17g}'
            count += 1
    assert count == 2 and original.count('SIN(0 0.009 1000)') == 1
    sp.load('\n'.join(lines).replace('SIN(0 0.009 1000)',f'SIN(0 {drive/1000} 1000)')+'\n')
    sp.cmd('op')
    drive_nodes = ('fx_return','mix_out','pi_g1','pi_k','pi_g2')
    saved = ' '.join('v('+n+')' for n in drive_nodes) if steps == 384 else ''
    sp.cmd('save v(speaker) '+saved)
    step = .001/steps
    end = .500 if steps == 384 else .250
    sp.cmd(f'tran {step} {end} {end-.040} {step}')
    t, v = (np.asarray(sp.vector(n)) for n in ('time','v(speaker)'))
    if t[-1]<end-1e-9 or not np.isfinite(v).all():
        raise ValueError('Incomplete waveform')
    def window(start):
        phase = np.arange(2560)/256
        samples = np.interp(start+.001*phase, t, v)
        amps = 2*np.abs(np.fft.rfft(samples))/len(samples)
        return amps[10]**2/16, 100*np.linalg.norm(amps[20:101:10])/amps[10]
    prior = window(end-.020)
    watts, thd = window(end-.010)
    drive_levels = {}
    if steps == 384:
        phase = np.arange(2560)/256
        grid = end-.010+.001*phase
        waves = {n: np.interp(grid,t,sp.vector('v('+n+')')) for n in drive_nodes}
        waves['v4_differential'] = waves['pi_g1']-waves['pi_g2']
        waves['v4_g1_to_cathode'] = waves['pi_g1']-waves['pi_k']
        for n,y in waves.items():
            ac = y-y.mean()
            drive_levels[n] = dict(fundamental_Vpk=2*abs(np.mean(ac*np.exp(-2j*np.pi*phase))),
                                  ac_peak_V=float(np.max(abs(ac))))
    return dict(primary_ohm=primary, pickup_mVpk=drive, steps_per_cycle=steps, end_s=end,
                **({'loaded_drive': drive_levels} if drive_levels else {}),
                fundamental_W=watts, thd_2_to_10_pct=thd,
                prior_window_delta_W=watts-prior[0], prior_window_delta_thd_points=thd-prior[1])


def child(job):
    args = [sys.executable,__file__,*(str(x) for x in job)]
    return json.loads(subprocess.check_output(args,timeout=180).splitlines()[-1])


def run():
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if digest != json.loads(REFERENCE.read_text())['deck_sha256']:
        raise ValueError('Changed HD-010 source deck')
    loads = (4000,6600,7600)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(child,product(loads,(3,6,7.5,9,10.5,12,15,18),(96,))))
        # Bisect each observed 25 W crossing. Retain an independently finer run on each side.
        for load in loads:
            points = sorted((r for r in rows if r['primary_ohm']==load),key=lambda r:r['pickup_mVpk'])
            pairs = [(a,b) for a,b in zip(points,points[1:]) if a['fundamental_W']<25<=b['fundamental_W']]
            if len(pairs)!=1:
                continue
            lo,hi = pairs[0]
            for _ in range(4):
                mid = child((load,(lo['pickup_mVpk']+hi['pickup_mVpk'])/2,96))
                rows.append(mid)
                if mid['fundamental_W']<25:
                    lo = mid
                else:
                    hi = mid
            refined = list(pool.map(child,[(load,lo['pickup_mVpk'],192),(load,hi['pickup_mVpk'],192)]))
            rows.extend(refined)
            a,b = refined
            if a['fundamental_W'] < 25 <= b['fundamental_W']:
                fraction = (25-a['fundamental_W'])/(b['fundamental_W']-a['fundamental_W'])
                drive = a['pickup_mVpk']+fraction*(b['pickup_mVpk']-a['pickup_mVpk'])
                rows.append(child((load,drive,384)))
    out = dict(checkpoint='CB-195',source=SOURCE.name,source_sha256=digest,
               fixed_rails_V=[400,380,267.11,-40],secondary_load_ohm=8,
               transformer_model='HD-010 fixed linear parasitics; secondary turns scaled at both taps',rows=rows)
    (AMP/'simulation/output-load-target.json').write_text(json.dumps(out,indent=1)+'\n')


if __name__ == '__main__':
    if len(sys.argv)==4:
        print(json.dumps(measure(int(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]))))
    else:
        run()
