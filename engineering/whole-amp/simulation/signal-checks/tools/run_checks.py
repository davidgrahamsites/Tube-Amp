"""Replay the Renegade records and regenerate the FB-344 numerical evidence."""
import hashlib
import json
import platform
from pathlib import Path

import numpy as np

from plot_alias import alias_chart
from response import run_filter, wet_example
from signals import alias_experiment, check, inspect_tone, replay

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent
DEST = ROOT / 'results'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(name):
    return json.loads((SOURCE/name).read_text())


def run():
    saved = read("transient-results.json")
    names = ["clean-0.001Vpk", "clean-0.02Vpk", "clean-0.2Vpk", "dirty-0.001Vpk"]
    check([case["case"] for case in saved] == names, "Historical fixture changed")
    files = [SOURCE/name for name in ("mable-1khz.wav", "transient-results.json",
                                      "one-stage-filter-bench.json")]
    files.extend(SOURCE/(n+ext) for n in names for ext in ('.csv','.cir'))
    files.extend(SOURCE.parent/'tools'/n for n in ("simulate_stress.py",
                 "check_one_stage_filter_bench.py","make_winding_test_tone.py"))
    arrays = {}
    data = dict(record="FB-344", sources="SRC-015, lessons 4–6",
                hardware_verified=False, solver="Analytical linear model and saved data replay. No new SPICE run.",
                python=platform.python_version(), numpy=np.__version__,
                command="python3 -B engineering/whole-amp/simulation/signal-checks/tools/run_checks.py",
                inputs={str(p.relative_to(SOURCE.parent)):sha(p) for p in files},
                scripts={p.name:sha(p) for p in sorted((ROOT/'tools').glob('*.py'))},
                tone=inspect_tone(SOURCE/"mable-1khz.wav"),
                archive=[replay(SOURCE,c) for c in saved],
                alias=alias_experiment(arrays), filter=run_filter(read("one-stage-filter-bench.json"), arrays),
                wet=wet_example(arrays))
    check(abs(data['archive'][2]['equal_weight_error_pct']) > 10, "Expected time weighting effect")
    data['limits'] = [
        "Project fixture regressions only. No part, board, safety, noise or acoustic qualification.",
        "Historical 1 kHz, 8 ohm runs have generic valves, idealized transformer and stiff supplies.",
        "Interpolation to a finer FFT grid supplies no new physical bandwidth or solver accuracy.",
        "Input digitization, Scope Link conversion, probe loading and the real tank remain untested."
    ]
    data['passed'] = ['WAV and moving average', *names, 'alias and pre-filter', 'CB-496 and convolution',
                      'synthetic wet path and clipping rejection']
    chart = alias_chart(data['alias'])
    DEST.mkdir(exist_ok=True)
    np.savez_compressed(DEST/'traces.npz', **arrays)
    (DEST/'alias.svg').write_text(chart)
    data['outputs'] = {n:sha(DEST/n) for n in ('traces.npz','alias.svg')}
    (DEST/'summary.json').write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')
    print('PASS',len(data['passed']),'numerical cases. Hardware untested.')
    for name in data['passed']:
        print('  ',name)


if __name__ == '__main__':
    run()
