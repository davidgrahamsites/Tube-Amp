"""Exercise local BAS16H sensitivities with the CB-122 330-ohm shutdown circuit."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from driver_reservoir_discharge import MODULE, measures, port_detector, trial


def run_case(job, *, max_step_us=.5, continuous_fault=False, fixture=None):
    library, raw, temp, event, crossed, cable_pf, leakage_ua = job

    def with_protection(deck, probes):
        sweep = '6.4m 0 .5u'
        if deck.count(sweep) == 1:
            deck = deck.replace(sweep, f'6.4m 0 {max_step_us}u')
        if continuous_fault:
            abrupt = 'Sfault colmain 0 shortctl 0 isolator'
            if deck.count(abrupt) != 1:
                raise ValueError('Fault insertion point changed')
            # The existing control ramps from zero to one over one microsecond.
            # Interpolate conductance on a logarithmic scale, 1 pS to 100 S.
            deck = deck.replace(abrupt, 'Bfault colmain 0 I=V(colmain)*1p*exp(32.2361913*limit(V(shortctl),0,1))')
        extra = '.model localprotect D(Ron=.1 Roff=1T Vfwd=1.25)\n'
        for name in ('main', 'bypass'):
            a, k = 'adj' + name, 'col' + name
            if crossed and name == 'main':
                led = f'Dled{name} {a} m{name} optical'
                if deck.count(led) != 1:
                    raise ValueError('LED topology changed')
                deck = deck.replace(led, f'Dled{name} m{name} {a} optical')
                a, k = k, a
            extra += f'Dprotect{name} {k} {a} localprotect\n'
            extra += f'Cpair{name} {a} {k} {1.5 + cable_pf}p\n'
            # Leakage sinks current in the diode reverse direction. It goes to zero
            # as its terminal voltage collapses and cannot energize a floating pair.
            extra += f'Bleakprotect{name} {a} {k} I={leakage_ua}u*limit(V({a},{k}),0,1)\n'
        extra_probes = {'clamp_peak': 'MAX I(Dprotectmain) FROM=0 TO=6.2m',
                        'diff_max': 'MAX V(adjmain,colmain) FROM=0 TO=6.2m',
                        'diff_min': 'MIN V(adjmain,colmain) FROM=0 TO=6.2m',
                        'peer_on': 'AVG I(Vledbypass) FROM=5.8m TO=6.2m'}
        if event == 'short at 1':
            extra_probes['above_12ma_charge'] = 'INTEG max(I(Vledmain)-12m,0) FROM=3m TO=6.2m'
        for key, expression in extra_probes.items():
            extra += f'.meas tran {key} {expression}\n'
        tests={**probes, **extra_probes}
        deck+=extra
        if fixture is not None:
            deck, tests = fixture(deck, tests)
        return measures(deck, tests)

    row = trial((library, raw, temp, 'passive', event, None), with_protection,
                feed_ohm=330, both_commands=crossed)
    if 'unresolved' in row:
        raise RuntimeError((job[1:], row['unresolved']))
    return dict(row, crossed_main=crossed, cable_pF=cable_pf, leakage_uA=leakage_ua)


def run(source):
    with TemporaryDirectory() as tmp:
        lib = port_detector(source, Path(tmp))
        events = ('on before loss', 'fresh command', 'startup', 'both cold',
                  'short at 0', 'short at 0.1', 'short at 1', 'short at 3')
        jobs = list(product([lib], (16., 26.92), (25, 70), events, [False], (0, 1000), (0, 30)))
        jobs += list(product([lib], (16., 26.92), (25, 70), ['fresh command'], [True], (0, 1000), (0, 30)))
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(run_case, jobs))
        spike_job = (lib, 16., 25, 'short at 1', False, 0, 30)
        resolution = [dict(run_case(spike_job, max_step_us=step, continuous_fault=smooth),
                           max_step_us=step, continuous_fault=smooth)
                      for smooth, step in product((False, True), (.5, .1, .02))]
    baseline = json.loads((MODULE/'results/dual-relay-load.json').read_text())['rows']
    ref = {(r['raw_V'], r['temperature_C'], r['event']): r for r in baseline if r['fault'] is None}
    for r in rows:
        if r['crossed_main']:
            if not .010 < r['peer_on'] < .013 or not .010 < r['clamp_peak'] < .015:
                raise ValueError(('crossed control', r))
        else:
            prev = ref[r['raw_V'], r['temperature_C'], r['event']]
            for key in ('short_peak', 'short_charge', 'last_led', 'starting_led'):
                if key in r:
                    r['delta_' + key] = r[key] - prev[key]
    return dict(checkpoint='CB-194', clamp_forward_threshold_V=1.25, clamp_dynamic_ohm=.1,
                diode_capacitance_pF=1.5, hardware_verified=False, rows=rows, edge_checks=resolution)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('detector_library', type=Path)
    result = run(parser.parse_args().detector_library)
    (MODULE/'results/relay-local-clamp.json').write_text(json.dumps(result, indent=1)+'\n')
