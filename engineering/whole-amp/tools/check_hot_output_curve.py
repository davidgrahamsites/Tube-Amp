"""Measure the 1% and 5% output-distortion crossings on the powered CB-368 circuit."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_hot_rated_protection import candidate
from check_loaded_return_mix import change
from check_output_copper_drive import SIM, SP, STEP, audio, baseline, phasor, replay_winding


def curve(deck, anchor, low_drive_reference=None, resolve_minimum=False):
    drive = anchor['input_mVpk']
    deck, count = re.subn(r'(?m)^(Bsource PICKUP 0 V=)[^*]+',rf'\g<1>{drive/1000}',deck)
    assert count==1 and sha256(deck.encode()).hexdigest()==anchor['deck_sha256']
    rated_hash = anchor['deck_sha256']
    reference = anchor
    if low_drive_reference is None:
        amplitudes = [drive,2.,4.,5.5,6.5,7.5,8.3,8.9,9.3,drive]
    else:
        reference = low_drive_reference['windows'][-1]
        drive = low_drive_reference['drive_mVpk']
        assert low_drive_reference['settled'] and drive==2.
        deck,count = re.subn(r'(?m)^(Bsource PICKUP 0 V=)[^*]+',rf'\g<1>{drive/1000}',deck)
        assert count==1
        # The first extension found a distortion maximum near 1 mV. Sample both
        # sides of that maximum and the possible minimum above the 2 mV control.
        amplitudes = ([drive, .10, .25, .5, .75, 1., 2.2, 2.4, 2.65, 3., drive]
                      if resolve_minimum else [drive,1.7,1.5,1.,drive])
    dwell = .6 if resolve_minimum else 1.2
    ends = [4.8]
    points = [(0.,0.),(.4,0.),(.5,1.)]
    for old, new in zip(amplitudes,amplitudes[1:]):
        start = ends[-1]
        points.extend([(start,old/drive),(start+.010,new/drive)])
        ends.append(round(start+dwell,3))
    pwl = ' '.join(f'{t:.8f} {v:.16g}' for t,v in points)
    trial = change(deck,'Vdrive_env envelope 0 PWL(0.00000000 0 0.40000000 0 0.50000000 1)',
                   f'Vdrive_env envelope 0 PWL({pwl})')
    nodes = ('speaker','pickup','external_send','jack_tip','fx_return','b_main','screen_limited')
    SP.load(trial)
    SP.cmd('option itl4=300')
    SP.cmd('save '+' '.join('v('+n+')' for n in nodes))
    SP.cmd(f'tran {STEP} {ends[-1]} 4.595 {STEP}')
    t = np.asarray(SP.vector('time'))
    assert t[0]<=4.6 and t[-1]>=ends[-1]-1e-8 and np.all(np.diff(t)>0)
    # Keep only the two final coherent windows of each plateau.
    grids = [end+(np.arange(51200)/256-200)/1000 for end in ends]
    slices = [{} for _ in ends]
    for n in nodes:
        raw = np.asarray(SP.vector('v('+n+')'))
        assert np.isfinite(raw).all()
        for wave,grid in zip(slices,grids):
            wave[n] = np.interp(grid,t,raw)
    SP.cmd('destroy all')
    SP.cmd('remcirc')
    rows = []
    for end, mv, wave in zip(ends,amplitudes,slices):
        windows = []
        for offset in (0,25600):
            signals = {k:v[offset:offset+25600] for k,v in wave.items()}
            result = audio(signals['speaker'])
            result['ports_Vpk'] = {n:float(abs(phasor(signals[n]))) for n in nodes[1:5]}
            result['mean_rails_V'] = {n:float(np.mean(signals[n])) for n in nodes[5:]}
            assert abs(result['ports_Vpk']['pickup']*1000-mv)<.01
            windows.append(result)
        a,b = windows
        settled = abs(a['power_W']-b['power_W'])<=.025 and abs(a['distortion_pct']-b['distortion_pct'])<=.025
        rows.append(dict(end_s=end,drive_mVpk=mv,settled=settled,windows=windows))
    first = rows[0]['windows'][-1]
    assert abs(first['power_W']-reference['power_W'])<.025
    assert abs(first['distortion_pct']-reference['distortion_pct'])<.025
    # Include every observed crossing, since THD can be nonmonotonic at low drive.
    ordered = sorted(rows[:-1],key=lambda r:r['drive_mVpk'])
    crossings = {str(limit):[] for limit in (1,5)}
    for lo,hi in zip(ordered,ordered[1:]):
        a,b = lo['windows'][-1],hi['windows'][-1]
        if lo['settled'] and hi['settled']:
            for limit in (1,5):
                if (a['distortion_pct']-limit)*(b['distortion_pct']-limit)<=0:
                    crossings[str(limit)].append(dict(drive_mVpk=[lo['drive_mVpk'],hi['drive_mVpk']],
                                                      fundamental_W=[a['power_W'],b['power_W']],
                                                      THD_pct=[a['distortion_pct'],b['distortion_pct']]))
    return dict(deck_sha256=sha256(trial.encode()).hexdigest(),initial_rated_deck_sha256=rated_hash,
                control_drive_mVpk=drive,step_s=STEP,rows=rows,threshold_brackets=crossings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in ('sic','us1g','bav','us1m'):
        parser.add_argument(n)
    parser.add_argument('--mains',type=int,choices=(198,220),default=198)
    parser.add_argument('--low-drive',action='store_true',
                        help='Resolve the 1%% crossing below the primary 2 mV point')
    parser.add_argument('--resolve-minimum',action='store_true',
                        help='Sample below 1 mV and between 2 and 3 mV after the first extension')
    args = parser.parse_args()
    models = args.sic,args.us1g,args.bav,args.us1m
    source = SIM/('hot-rated-protection.json' if args.mains==198 else 'hot-rated-protection-nominal-high.json')
    prior = SIM/'preamp-winding-restart.json'
    protected = json.loads(source.read_text())
    assert protected['complete']
    ref, = [r['assessment'] for r in protected['rows'] if r['matched'] and round(r['mains_V'])==args.mains]
    original, = [r for r in json.loads(prior.read_text())['rows']
                 if round(r['mains_V'])==args.mains and r['params']['preload_ohm']==96900]
    sources = [source,prior]
    low_drive_reference = None
    if args.low_drive or args.resolve_minimum:
        measured = SIM/f'hot-output-curve-{args.mains}.json'
        primary = json.loads(measured.read_text())
        assert primary['initial_rated_deck_sha256']==ref['deck_sha256']
        low_drive_reference, = [r for r in primary['rows'] if r['drive_mVpk']==2.]
        sources.append(measured)
        if args.resolve_minimum:
            prior_low = SIM/f'hot-output-curve-{args.mains}-low-drive.json'
            lower = json.loads(prior_low.read_text())
            assert not lower['threshold_brackets']['1'] and all(r['settled'] for r in lower['rows'])
            sources.append(prior_low)
    def test(deck,end,*_):
        return curve(candidate(deck,protected['winding']),ref,low_drive_reference,args.resolve_minimum)
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        result = replay_winding(original,'hot_copper',models,xml,test)['trace']
    record = dict(checkpoint='CB-369',hardware_verified=False,mains_V=args.mains,anchor=ref,
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
                  scope='1 kHz clean-channel sine with normalled effects jacks, 8-ohm resistor, hot winding, '
                        '21 kΩ trim and original feedback. Diagnostic level sweep with the output connected. '
                        'The winding shutdown decision is independently checked at rated output in CB-368.',
                  **result)
    suffix = '-minimum' if args.resolve_minimum else '-low-drive' if args.low_drive else ''
    target = SIM/f'hot-output-curve-{args.mains}{suffix}.json'
    temp = target.with_suffix('.partial')
    temp.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
    temp.replace(target)


if __name__=='__main__':
    main()
