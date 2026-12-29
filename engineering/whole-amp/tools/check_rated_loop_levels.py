"""Transfer the matched CB-362 output test to the native send, return and V4 ports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_output_copper_drive import SIM, SP, STEP, audio, baseline, replay_winding

PORTS = ('pickup', 'input', 'clean_out', 'external_send', 'jack_tip', 'low', 'pa_lin',
         'fx_return', 'mix_out', 'pi_g1', 'pi_g2', 'pi_k', 'el34_ga', 'k_a',
         'el34_gb', 'k_b', 'speaker', 'b_main', 'b_pre', 'b_early', 'screen_limited')


def sample_matched(deck, end, expected):
    drive = expected['drive_mVpk']
    deck, count = re.subn(r'(?m)^(Bsource PICKUP 0 V=)[^*]+', rf'\g<1>{drive/1000}', deck)
    digest = sha256(deck.encode()).hexdigest()
    assert count == 1 and digest == expected['deck_sha256']
    SP.load(deck)
    SP.cmd('option itl4=300')
    SP.cmd('save '+' '.join('v('+n+')' for n in PORTS))
    SP.cmd(f'tran {STEP} {end} {end-.202} {STEP}')
    times = np.asarray(SP.vector('time'))
    assert times.size > 2 and times[0] <= end-.2 and times[-1] >= end-1e-9
    grid = end + (np.arange(51200)/256-200)/1000
    waves = {n:np.interp(grid,times,SP.vector('v('+n+')')) for n in PORTS}
    SP.cmd('destroy all')
    waves.update(v4_diff=waves['pi_g1']-waves['pi_g2'],
                 v5_grid=waves['el34_ga']-waves['k_a'],v6_grid=waves['el34_gb']-waves['k_b'])
    assert all(np.isfinite(v).all() for v in waves.values())
    windows = []
    for offset in (0,25600):
        values = {}
        for name,y in waves.items():
            window = y[offset:offset+25600]
            values[name] = dict(mean_V=float(window.mean()),min_V=float(window.min()),
                                max_V=float(window.max()),fundamental_Vpk=float(2*abs(np.fft.rfft(window)[100])/len(window)))
        windows.append(dict(nodes=values,**audio(waves['speaker'][offset:offset+25600])))
    final = windows[-1]
    for key in ('power_W','distortion_pct'):
        assert abs(final[key]-expected[key]) < .0001, key
    return dict(deck_sha256=digest,input_mVpk=drive,step_s=STEP,end_s=float(times[-1]),windows=windows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    models = tuple(vars(parser.parse_args()).values())
    source = SIM/'output-copper-drive.json'
    copper = json.loads(source.read_text())['rows']
    row = next(r for r in copper if r['mains_V']==198 and r['mode']=='drawing_copper')
    reference = row['attempts'][-1]
    originals = json.loads((SIM/'preamp-winding-restart.json').read_text())['rows']
    original, = [r for r in originals if r['deck_sha256']==row['original_CB354_deck_sha256']]
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        captured = replay_winding(original,row['mode'],models,xml,
                                  lambda deck,end,*_:sample_matched(deck,end,reference))
    result = dict(checkpoint='CB-363',hardware_verified=False,
                  source_sha256={source.name:sha256(source.read_bytes()).hexdigest()},
                  mains_V=captured['mains_V'],copper_mode=row['mode'],**captured['trace'])
    (SIM/'rated-loop-levels.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
