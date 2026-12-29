"""Compare two fixed effects-return filters over the useful guitar band (CB-446)."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_loaded_return_mix import change, netlist
from check_return_bridge_waveform import sp
from check_return_equalizer import front_end
from check_return_equalizer_trim import assemble
from check_return_upper_band import differences, simulate
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import SIM, PART, apply_parts, model_paths, nominal_parts


def summarize(signal, reference):
    frequencies = np.asarray(sorted(reference))
    error = differences(signal, reference)
    bands = {}
    for cutoff in (5000, 10000, 15000, 20000):
        band = error[frequencies <= cutoff]
        low, high = int(np.argmin(band)), int(np.argmax(band))
        bands[str(cutoff)] = {
            "minimum_dB": float(band[low]), "minimum_Hz": float(frequencies[low]),
            "maximum_dB": float(band[high]), "maximum_Hz": float(frequencies[high]),
            "within_half_dB": bool(np.max(np.abs(band)) <= 0.5),
        }
    return bands


def branch_response(job):
    deck, nodes = job
    sp.load(deck)
    try:
        sp.cmd('op')
        for node in ('eqmid', 'eq1_out', 'eq2_out'):
            voltage, = sp.vector(f'v({node})')
            assert abs(voltage - 7.5) < 0.1, (node, voltage)
        sp.cmd('save ' + ' '.join(f'v({n})' for n in nodes))
        sp.cmd('ac lin 1999 20 20000')
        hz = np.real(sp.vector('frequency'))
        assert np.max(np.abs(hz - np.arange(20, 20001, 10))) < 1e-6
        return np.array([sp.vector(f'v({n})') for n in nodes]).T
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def get_filter_model(front, pool):
    groups = {}
    for component in PART.finditer(front):
        groups.setdefault(tuple(component['nodes'].split()), []).append(component['name'])
    nodes = sorted({'tip','signal'}.union(*groups))
    pairs = list(groups)
    left = [nodes.index(a) for a, _ in pairs]
    right = [nodes.index(b) for _, b in pairs]
    quiet = change(front, 'VINPUT pedal 0 DC 0 AC 1', 'VINPUT pedal 0 DC 0 AC 0')
    probes = [change(quiet, '.end', f'Itest {b} {a} DC 0 AC 1\n.end') for a,b in pairs]
    reference, *injected = pool.map(branch_response, ((d,nodes) for d in [front, *probes]))
    # The added branch currents change all node voltages. Measure that coupling
    # once at the healthy nominal operating point before changing passive parts.
    coupling = np.stack(injected, axis=-1)
    z = coupling[:,left,:] - coupling[:,right,:]
    base_branch = reference[:,left] - reference[:,right]
    is_cap = np.array([names[0].startswith('C') for names in groups.values()])
    hz = np.arange(20, 20001, 10)

    def packed(parts):
        return np.array([sum(parts[name] for name in names) for names in groups.values()])

    nominal = packed(nominal_parts(front, (91,0)))
    outputs = [nodes.index('signal'), nodes.index('tip')]
    def command_ratio(parts):
        values = packed(parts)
        dy = np.where(is_cap, 2j*np.pi*hz[:,None]*(values-nominal)*1e-12,
                      1/values-1/nominal)
        matrix = np.eye(len(pairs)) + z * dy[:,None,:]
        volts = np.linalg.solve(matrix, base_branch[:,:,None])[:,:,0]
        changed = reference[:,outputs] - np.einsum('fob,fb->fo',coupling[:,outputs,:],dy*volts)
        return (changed[:,0]/changed[:,1]) / (reference[:,outputs[0]]/reference[:,outputs[1]])
    return command_ratio


def run(files):
    archive = SIM / 'return-filter-parts.json'
    fitted = SIM / 'return-filter-fitted.json'
    control = SIM / 'return-fixed-equalizer.json'
    parts = json.loads(archive.read_bytes())
    models = model_paths(files)
    base = assemble(models, 91)
    assert fixture_hash(base) == parts['reference_deck']
    native = netlist(models.sic, models.diode, 6600, 42.26, 0, 0, 'active', 1000)
    native = change(native, 'RBLEED port 0 1meg', 'RBLEED port 0 680k')
    assert sha256(native.encode()).hexdigest() == json.loads(control.read_bytes())['native_deck_sha256']['active']

    # The bridge senses the command at infinite impedance. Its input capacitor
    # blocks DC. Changing filter parts therefore changes only command per tip.
    assert 'Esrcp srcp 0 signal 0 5' in base and 'Esrcn srcn 0 signal 0 -5' in base
    jack = 'VINPUT pedal 0 DC 0 AC 1\nRpedal pedal tip 100\nRpull tip 0 1meg\nClead tip 0 500p'
    front = front_end(models.model, jack).rstrip() + "\n"
    front = change(front, 'Ceq1_c20 eq1_out eq1_m 82p', 'Ceq1_c20 eq1_out eq1_m 91p')
    # Use exactly the solver options of the complete circuit for its filter.
    options = [line for line in base.splitlines() if line.lower().startswith('.options')]
    front = change(front, '.options method=gear reltol=1e-4', '\n'.join(options))
    cases, configurations, anchors = [], [], []
    for grade, caps in [('ordinary', [91, 0]), ('measured', [91, 2.2])]:
        row, = (r for r in parts['rows'] if r['grade'] == grade and r['cap_pF'] == caps)
        for corner in row['corners']:
            deck = apply_parts(front, corner['values'])
            configurations.append(corner['values'])
            anchors.append(row)
            cases.append(dict(grade=grade, cap_pF=sum(caps), pattern=corner['index'],
                              nominated_by=corner['labels'], deck_sha256=fixture_hash(deck)))

    benchmark = SIM / 'return-filter-redesign.json'
    validated = json.loads(benchmark.read_bytes())['rows']
    known = [case for row in validated for case in row['direct_loaded_AC'].values()]
    sweep = ((1999, 20, 20000),)
    with ProcessPoolExecutor(max_workers=3) as pool:
        reference, complete = pool.map(simulate, ((d, sweep) for d in (native, base)))
        command_ratio = get_filter_model(front, pool)
    def receiver(parts):
        ratio = command_ratio(parts)
        return {hz: complete[hz] * factor for hz, factor in zip(sorted(reference), ratio, strict=True)}
    endpoint_checks = []
    for row, setting, anchor in zip(cases, configurations, anchors, strict=True):
        row['bands'] = summarize(receiver(setting), reference)
        predicted = np.abs(command_ratio(setting))
        for label in row['nominated_by']:
            hz, _, direction = label.split()
            frequency = int(hz)
            k = parts['frequencies_Hz'].index(frequency)
            side = 1 if direction == 'high' else 0
            expected_ratio = anchor['endpoint_Vpk'][k][side] / parts['reference_JR1_Vpk'][k][side]
            delta = 20 * np.log10(predicted[(frequency-20)//10] / expected_ratio)
            endpoint_checks.append(abs(float(delta)))
    assert len(endpoint_checks) == 12 and max(endpoint_checks) < 0.002, endpoint_checks
    residuals = []
    for case in known:
        loaded = receiver(case['parts'])
        for hz, expected in zip(case['frequency_Hz'], case['error_dB'], strict=True):
            if hz in reference:
                actual = 20 * np.log10(abs(loaded[hz] / reference[hz]))
                residuals.append(abs(float(actual) - expected))
    assert len(residuals) >= 60 and max(residuals) < 0.002, (len(residuals), max(residuals))

    large_signal = json.loads(fitted.read_bytes())
    results = {
        'checkpoint': 'CB-446', 'hardware_verified': False,
        'scope': ('Small-signal JR1/J4 from the full circuit and a linear passive network update. Hold the amplifier devices at the healthy nominal DC operating point. '
                  'Spring on. Nominal winding. Use the six previously selected component combinations '
                  'for each build. They gave the model extremes at 20 Hz, 1 kHz or 20 kHz. '
                  'Other parts combinations and frequencies between grid points can differ.'),
        'checks_against_full_circuit': {'count': len(residuals), 'max_error_dB': max(residuals)},
        'checks_against_component_endpoints': {'count': len(endpoint_checks), 'max_error_dB': max(endpoint_checks)},
        'grid_Hz': {'start': 20, 'stop': 20000, 'step': 10},
        'source_sha256': {p.name: sha256(p.read_bytes()).hexdigest() for p in
                          [archive, control, fitted, benchmark, Path(__file__), Path(__file__).with_name('check_return_upper_band.py')]},
        'cases': cases,
        'prior_strong_tones': [
            {key: row[key] for key in ('assembly', 'Hz', 'receiver_corner', 'margin_V', 'in_range')}
            for row in large_signal['rows']
        ],
    }
    output = SIM / 'return-fixed-parts-band.json'
    temporary = output.with_suffix('.tmp')
    temporary.write_text(json.dumps(results, indent=2, allow_nan=False) + '\n')
    temporary.replace(output)
    for grade in ('ordinary','measured'):
        subset = [row for row in cases if row['grade'] == grade]
        for freq in ('5000', '10000', '15000', '20000'):
            band = [r['bands'][freq] for r in subset]
            print(grade, freq, sum(b['within_half_dB'] for b in band), '/', len(band),
                  min(b['minimum_dB'] for b in band), max(b['maximum_dB'] for b in band))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models', nargs=3, metavar='MODEL')
    run(parser.parse_args().models)
