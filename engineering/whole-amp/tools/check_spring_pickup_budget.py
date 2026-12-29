"""Measure the pickup voltage for a stated wet contribution at the loaded mixer."""
import argparse
import cmath
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from math import radians, sqrt

from check_loaded_return_mix import AMP, child


def phasor(row, node):
    signal = row['signals'][node]
    return cmath.rect(signal['fundamental'], radians(signal['phase_deg']))


def compare(reference, plus, minus):
    wet = (phasor(plus, 'mix_out') - phasor(minus, 'mix_out')) / 2
    dry = phasor(reference, 'mix_out')
    centre = (phasor(plus, 'mix_out') + phasor(minus, 'mix_out')) / 2
    return dict(pickup_mVpk=plus['tank_mVpk'], wet_mix_Vpk=abs(wet),
                wet_fraction_of_dry=abs(wet / dry), midpoint_error_Vpk=abs(centre - dry),
                recovery_max_Vpk=max(r['signals']['recout']['ac_peak'] for r in (plus, minus)),
                coil_max_mArms=1000 * max(r['signals']['coil_A']['fundamental'] for r in (plus, minus)) / sqrt(2),
                speaker_fundamental_W=[plus['fundamental_W'], minus['fundamental_W']])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic')
    parser.add_argument('diode')
    args = parser.parse_args()
    original = AMP / 'simulation/loaded-return-mix.json'
    cases = [r for r in json.loads(original.read_text())['rows']
             if r['primary_ohm'] == 6600 and r['state'] == 'active' and r['hz'] == 1000]
    base, = [r for r in cases if r['tank_mVpk'] == 0]
    plus, minus = sorted([r for r in cases if r['tank_mVpk'] == 10], key=lambda r: r['phase_deg'])
    small = compare(base, plus, minus)
    targets = [(.01, .01 * 10 / small['wet_fraction_of_dry']), (.1, .1 * 10 / small['wet_fraction_of_dry'])]
    jobs = [[args.sic, args.diode, 6600, base['pedal_mVpk'], mv, phase, 'active', 1000, 192]
            for _, mv in targets for phase in (0, 180)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        trials = list(pool.map(child, jobs))
    metrics = [dict(target_fraction=fraction, **compare(base, *trials[2*i:2*i+2]))
               for i, (fraction, _) in enumerate(targets)]
    result = dict(checkpoint='CB-212', source_sha256=sha256(original.read_bytes()).hexdigest(),
                  dry_mix_Vpk=abs(phasor(base, 'mix_out')), dry_output_W=base['fundamental_W'],
                  reference_10mV=small, checks=metrics, rows=trials,
                  physical_tank_transfer_verified=False)
    (AMP / 'simulation/spring-pickup-budget.json').write_text(json.dumps(result, indent=1) + '\n')
