"""Replay independent current detection and primary interruption in the warm amplifier."""
import argparse
import json
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from check_combined_amp_heaters import amp, trial

STEP = 1e-5
WINDOW = .100
DELAY = .020
# Design allocations for sensor gain/reference uncertainty. Test both bounds.
LIMITS = {'ht': .270, 'tube': .140}
ERROR = .05
WATCH = ('i(va)', 'i(vb)', 'i(vt)', 'v(sense_a)', 'v(sense_b)')
START = .60


def rolling(values, count):
    prefix = np.r_[0., np.cumsum(values, dtype=float)]
    return (prefix[count:] - prefix[:-count]) / count


def capture(deck, end):
    sp = amp.sp
    sp.load(deck)
    sp.cmd('option itl4=300')
    names = (*WATCH, 'v(b_main)', 'v(bias_out)', 'v(speaker)', 'i(vline)')
    sp.cmd('save ' + ' '.join(names))
    sp.cmd(f'tran {STEP} {end} 0 {STEP}')
    t = np.asarray(sp.vector('time'))
    if len(t) < 2 or t[-1] < end - STEP / 10:
        raise ValueError(f'SPICE stopped at {t[-1] if len(t) else 0:.8f} s. {sp.logs[-6:]}')
    grid = np.arange(round(end / STEP) + 1) * STEP
    waves = {k: np.interp(grid, t, sp.vector(k)) for k in names}
    sp.cmd('destroy all')
    if not all(np.isfinite(v).all() for v in waves.values()):
        raise ValueError('Nonfinite SPICE result')
    count = round(WINDOW / STEP)
    times = grid[count-1:]
    ht = np.maximum.reduce([np.sqrt(np.maximum(0, rolling(waves[k]**2, count))) for k in WATCH[:3]])
    cathode = np.maximum.reduce([rolling(waves[k], count) for k in WATCH[3:]])
    signals = {'ht': ht, 'tube': cathode}
    result = {}
    for path, signal in signals.items():
        trips = {}
        for name, factor in [('low', 1-ERROR), ('high', 1+ERROR)]:
            indices = np.flatnonzero(signal >= LIMITS[path] * factor)
            trips[name] = float(times[indices[0]]) if len(indices) else None
        result[path] = dict(earliest_threshold_crossings_s=trips, maximum_A=float(max(signal)),
                            final_A=float(signal[-1]), pre_drive_max_A=float(max(signal[times <= START])))
    result['terminal'] = dict(rail_V=float(waves['v(b_main)'][-1]), bias_V=float(waves['v(bias_out)'][-1]),
                              primary_final_100ms_Arms=float(np.sqrt(np.mean(waves['i(vline)'][-count:]**2))),
                              final_speaker_W=float(np.mean(waves['v(speaker)'][-count:]**2)/8))
    return result


def evaluate(job, *, mute_s=None, duration=2.4, mute_rise_s=None, extra_network=None, probe=None, screen_resistance=2200):
    models, xml, bav, case, nominal, fraction, level, fault, opening = job
    end = duration
    def change(deck):
        # Start from the same held warm operating point for each fault replay.
        if level:
            assert deck.count('(time-.04)/.1') == 1
            deck = deck.replace('(time-.04)/.1', f'(time-{START})/.1')
        if opening is not None:
            # Series contact opens after the replayed detector and delay. Preserve
            # both passive reservoirs and all transformer secondary connections.
            deck, count = re.subn(r'(?m)^Rprimary line core ', 'Rprimary contact core ', deck)
            assert count == 1
            contact = (f'Vcommand permit 0 PWL(0 1 {opening} 1 {opening+1e-6} 0)\n'
                       'Sprimary line contact permit 0 contact_model\n'
                       '.model contact_model SW(Ron=.001 Roff=1e9 Vt=.5 Vh=.05)\n')
            deck = deck.replace('.end\n', contact+'.end\n')
        if mute_s is not None:
            mute = (f'Vmute mute_command 0 PWL(0 0 {mute_s} 0 {mute_s+1e-6} 1)\n'
                    'Smix MIX_OUT 0 mute_command 0 mix_contact\n'
                    '.model mix_contact SW(Ron=.2 Roff=1e11 Vt=.5 Vh=.05)\n'
                    'Cmix_open MIX_OUT 0 2p\n')
            if mute_rise_s is not None:
                mute = (f'Vmute mute_command 0 PWL(0 0 {mute_s} 0 {mute_s+mute_rise_s} 1)\n'
                        'Bmix MIX_OUT 0 I=V(MIX_OUT)*(1e-10+5*V(mute_command))\n'
                        'Cmix_open MIX_OUT 0 2p\n')
            deck = deck.replace('.end\n',mute+'.end\n')
        return extra_network(deck) if extra_network else deck
    base = (models, xml, case, fraction, level, 0, 128)
    row = trial((base,bav,nominal,end), branch_fault=('B','short') if fault else None,
                add_network=change, trace_probe=lambda deck:(probe or capture)(deck,end),
                screen_resistance=screen_resistance)
    return dict(**row, nominal_V=nominal, mains_V=nominal*fraction, drive_mVpk=level,
                short_B=fault, contact_command_s=opening)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for part in ('sic','diode','bav'):
        parser.add_argument(part)
    args = parser.parse_args()
    rated = json.loads((amp.AMP/'simulation/combined-rated-power.json').read_text())['groups']
    cases = [(f'rated_{g["nominal_V"]}', g['nominal_V'], .9,
              g['rows'][-1]['simulation']['pickup_mVpk'], False) for g in rated]
    cases.extend([('high_idle',220,1.1,0.,False),('overload',120,1.1,100.,False),
                  ('short_B',220,1.1,1000.,True)])
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [((args.sic,args.diode),xml,args.bav,*case,None) for case in cases]
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows = list(pool.map(evaluate,jobs))
            trips = []
            for job, row in zip(jobs,rows):
                if 'trace' not in row:
                    continue
                crossings = [row['trace'][path]['earliest_threshold_crossings_s']['high'] for path in LIMITS]
                if any(t is not None for t in crossings):
                    at = min(t for t in crossings if t is not None) + DELAY
                    trips.append((*job[:-1],at))
            actuated = list(pool.map(evaluate,trips))
    result = dict(checkpoint='CB-248',window_s=WINDOW,step_s=STEP,drive_start_s=START,
                  nominal_trip_A=LIMITS,threshold_fraction=ERROR,actuator_delay_s=DELAY,
                  open_loop=rows,interrupted=actuated,hardware_verified=False)
    (amp.AMP/'simulation/output-shutdown.json').write_text(json.dumps(result,indent=1)+'\n')


if __name__ == '__main__':
    main()
