"""Compare clamping each relay anode with discharging the shared upstream bus."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from relay_local_clamp import MODULE, port_detector, run_case


def simulate(job, *, regulator=None):
    detector, mosfet, raw, temperature, event, fault = job

    def fixture(deck, tests):
        deck += mosfet + '\n'
        if regulator is not None:
            deck += f'.lib "{regulator}"\n'
        for name in ('main', 'bypass'):
            target = f'Cin{name} in{name} 0 100n Rser=.1'
            assert deck.count(target) == 1
            deck = deck.replace(target, target.replace('100n', '120n'))
            if regulator is not None:
                source = f'Breg{name} in{name} adj{name} I=limit(V(in{name},adj{name})/110,0,.0114)'
                if deck.count(source) != 1:
                    raise ValueError('Current-source model changed')
                deck = deck.replace(source, f'Xreg{name} in{name} adj{name} out{name} LM317L_TRANS\n'
                                    f'Rset{name} out{name} adj{name} 110')
            if name == 'main' and fault == 'open':
                continue
            deck += f'Rg{name} gate g{name} 1k\n'
            deck += f'Msh{name} adj{name} g{name} 0 0 2N7002\n'
            if name == 'main' and fault == 'drain short':
                deck += 'Rweld adjmain 0 .01\n'
        extra = {'peak_gate': 'MAX V(gate) FROM=0 TO=6.2m',
                 'peak_anode': 'MAX V(adjmain) FROM=0 TO=6.2m',
                 'after_100us': 'MAX I(Vledmain) FROM=2.1m TO=6.2m',
                 'early_charge': 'INTEG I(Vledmain) FROM=2m TO=2.1m'}
        if event == 'on before loss' and fault == 'drain short':
            # No falling crossing exists when the anode is hard grounded from t=0.
            test = tests['last_led']
            deck = deck.replace(f'.meas tran last_led {test}\n', '')
            tests = {k: v for k, v in tests.items() if k != 'last_led'}
        for key, expression in extra.items():
            deck += f'.meas tran {key} {expression}\n'
        return deck, {**tests, **extra}

    data = run_case((detector, raw, temperature, event, False, 1000, 30),
                    max_step_us=.25, continuous_fault=event.startswith('short at'), fixture=fixture)
    return dict(shunt_fault=fault, **data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('detector', type=Path)
    parser.add_argument('mos_library', type=Path)
    parser.add_argument('--regulator', type=Path)
    args = parser.parse_args()
    models = [s for s in args.mos_library.read_text(errors='replace').splitlines()
              if s.lower().startswith('.model 2n7002 ')]
    if len(models) != 1 or 'mfg=Fairchild' not in models[0]:
        raise ValueError('Expected the Fairchild 2N7002 VDMOS model')
    regulator = args.regulator.resolve() if args.regulator else None
    if regulator and sha256(regulator.read_bytes()).hexdigest() != '52c881eccf05988114f34e1a78033215476cc24d3a5836df7640bd21a96d99f3':
        raise ValueError('Unexpected TI LM317L model')
    with TemporaryDirectory() as directory:
        detector = port_detector(args.detector, Path(directory))
        jobs = product([detector], models, (16, 26.92), (25, 70),
                       ('short at 0', 'short at 0.1', 'short at 1', 'short at 3',
                        'on before loss', 'fresh command', 'startup'), ['none'])
        faults = product([detector], models, [26.92], [70],
                         ('short at 0.1', 'short at 1', 'on before loss'), ('open', 'drain short'))
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(lambda job: simulate(job, regulator=regulator), [*jobs, *faults]))
    result = dict(checkpoint='CB-209', input_cap_nF=120, gate_series_ohm=1000,
                  model_sha256=sha256(models[0].encode()).hexdigest(), rows=rows, hardware_verified=False)
    name = 'relay-output-shunt.json'
    if regulator:
        result.update(checkpoint='CB-210', regulator_model_sha256=sha256(regulator.read_bytes()).hexdigest())
        name = 'relay-output-shunt-ti.json'
    (MODULE / 'results' / name).write_text(json.dumps(result, indent=1) + '\n')
