"""CB-414. Check 20 kHz playing level at low gate bias and added shunt leakage."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
from math import log10
from pathlib import Path
import json
import sys
from tempfile import gettempdir

from check_return_bridge_waveform import change
from check_return_bridge_pulse import SIM
from check_return_playing_fault import evaluate
from check_return_playing_matrix import DRIVE_VPK, PREFAULT_CYCLES, digest, store
from return_playing_stimulus import conditions, fixture


def run(job):
    sic, diode, bias, extra_A, step = job
    base = fixture(sic, diode)
    for suffix in ('', 'B20'):
        buffer = f'Ebuf23{suffix} shaped23{suffix} island13{suffix} pole23{suffix} island13{suffix}'
        # Scale only the gate excursion relative to its own moving source.
        replacement = f'{buffer} {bias/18:.12g}'
        if extra_A:
            replacement += f'\nRextra414{suffix} plus18{suffix} island13{suffix} {135/extra_A:.12g}'
        base = change(base, buffer+' 1', replacement)
    signature = sha256()
    for file in (Path(__file__), Path(__file__).with_name('check_return_playing_fault.py'),
                 Path(__file__).with_name('return_playing_stimulus.py'),
                 Path(__file__).with_name('check_return_playing_matrix.py'), sic, diode):
        signature.update(file.read_bytes())
    signature.update(base.encode())
    signature.update(str(step).encode())
    cache = Path(gettempdir())/'renegade-cb414'
    cache.mkdir(exist_ok=True)
    saved = cache/(signature.hexdigest()+'.json')
    if saved.exists():
        return json.loads(saved.read_text())
    row = evaluate(base, 90, 1, 8, step, tail=0.5, control=True,
                   onset_cycles=PREFAULT_CYCLES, method='gear', amplitude=DRIVE_VPK)
    result = dict(bias_V=bias, added_A_at_135V_per_device=extra_A, **row)
    store(saved, result)
    return result


def main(sic, diode):
    previous = SIM.parent/'aux-supply/results/return-island-threshold.json'
    threshold = json.loads(previous.read_text())
    low = threshold['assumptions']['lower_endpoint_for_future_test_V']
    cases = [(18.55, 0.), (low, 0.), (low, 60e-6), (low, 200e-6)]
    jobs = [(sic, diode, *case, step) for case, step in product(cases, (10, 5))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = []
        for row in pool.map(run, jobs):
            rows.append(row)
            print(len(rows), 'of', len(jobs), 'audio traces', flush=True)
    checks = []
    lower, upper = conditions()[0]['range_Vpk']
    reference = rows[1]['prefault_fundamental_Vpk']
    for bias, extra in cases:
        a,b = [r for r in rows if (r['bias_V'],r['added_A_at_135V_per_device'])==(bias,extra)]
        pair = [float(r['prefault_fundamental_Vpk']) for r in (a,b)]
        checks.append(dict(bias_V=bias, added_A_at_135V_per_device=extra,
                           JR1_fundamental_Vpk=pair[1], change_from_control_dB=20*log10(pair[1]/reference),
                           step_difference_V=abs(pair[0]-pair[1]),
                           within_audio_range=all(lower<=v<=upper for v in pair),
                           step_agreement=abs(pair[0]-pair[1])<0.01))
    sources = [Path(__file__), Path(__file__).with_name('check_return_playing_fault.py'),
               Path(__file__).with_name('return_playing_stimulus.py'), sic, diode, previous,
               SIM/'return-fixed-equalizer.json']
    store(SIM/'return-low-bias-audio.json',dict(
        checkpoint='CB-414', hardware_verified=False, source_sha256={p.name:digest(p) for p in sources},
        acceptance_Vpk=[lower,upper], input_Vpk=DRIVE_VPK, stimulus_Hz=20000, checks=checks, rows=rows,
        scope='Healthy playing bridge. Both gate excursions scaled to the stated magnitude. Added resistances across each JFET in parallel with the existing circuit represent sensitivity to additional leakage. No supplier leakage law, device temperature, local detector delay, commanded mute or physical evidence.'))
    print(checks, flush=True)


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
