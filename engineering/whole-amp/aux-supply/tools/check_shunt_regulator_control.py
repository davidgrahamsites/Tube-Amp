"""Isolate the TI regulator and relay shunt under a sustained raw feed."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from subprocess import TimeoutExpired
from pathlib import Path

from relay_local_clamp import MODULE, measures


def trial(job):
    library, model, raw, temp, delay, short_delay = job
    # Keep the feed alive after the fault. Both the short and gate have finite
    # rise times. This isolates the local circuit from the bus/detector solver.
    start = 1050 + short_delay
    gate = 1050 + delay
    deck = f"""TI LM317L local current source under sustained power
.lib "{library}"
{model}
Vraw raw 0 PWL(0 0 100u {raw})
Rfeed raw pin 330
Rbleed pin 0 10k
Cin pin 0 120n Rser=.1
Xreg pin adj out LM317L_TRANS
Rset out adj 110
Rshunt adj col 6.8k
Dled adj probe optical
.model optical D(Is=1e-15 N=3.5 Rs=8)
Rprobe probe col .1
Dreverse col adj reverse
.model reverse D(Ron=.1 Roff=1T Vfwd=1.25)
Cpair adj col 1.0015n
Bleak adj col I=30u*limit(V(adj,col),0,1)
Roff col 0 1G
Vfault ctl 0 PWL(0 0 {start}u 0 {start+1}u 1)
Bfault col 0 I=V(col)*1p*exp(32.2361913*limit(V(ctl),0,1))
Vgate drive 0 PWL(0 0 {gate}u 0 {gate+5}u 8.2)
Rg drive gate 1k
Msh adj gate 0 0 2N7002
.temp {temp}
.options method=gear plotwinsize=0
.tran 0 1240u 0 .1u
"""
    tests = {'pre_input': 'AVG V(pin) FROM=950u TO=1040u',
             'pre_anode': 'AVG V(adj) FROM=950u TO=1040u',
             'pre_led': 'AVG (V(probe,col)/.1) FROM=950u TO=1040u',
             'peak': f'MAX (V(probe,col)/.1) FROM={start}u TO=1235u',
             'charge': f'INTEG (V(probe,col)/.1) FROM={start}u TO=1235u',
             'inhibited': 'MAX (V(probe,col)/.1) FROM=1160u TO=1235u',
             'shunt_final': 'AVG Id(Msh) FROM=1180u TO=1230u',
             'anode_final': 'AVG V(adj) FROM=1180u TO=1230u'}
    for key, expr in tests.items():
        deck += f'.meas tran {key} {expr}\n'
    row = dict(raw_V=raw, temperature_C=temp, gate_delay_us=delay,
               collector_short_delay_us=short_delay)
    try:
        return dict(row, **measures(deck, tests))
    except (TimeoutExpired, RuntimeError) as exc:
        return dict(row, unresolved=type(exc).__name__, detail=str(exc)[-400:])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('regulator', type=Path)
    parser.add_argument('mos_library', type=Path)
    args = parser.parse_args()
    model, = [x for x in args.mos_library.read_text(errors='replace').splitlines()
              if x.lower().startswith('.model 2n7002 ') and 'mfg=Fairchild' in x]
    digest = sha256(args.regulator.read_bytes()).hexdigest()
    assert digest == '52c881eccf05988114f34e1a78033215476cc24d3a5836df7640bd21a96d99f3'
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(trial, product([args.regulator.resolve()], [model],
                                            (16, 26.92), (25, 70), (20, 40), (0, 100))))
    result = dict(checkpoint='CB-210', circuit='One LM317L with raw feed held up and imposed inhibit',
                  regulator_sha256=digest, mosfet_sha256=sha256(model.encode()).hexdigest(),
                  full_detector_circuit='No result: full combined transient timed out',
                  rows=rows, hardware_verified=False)
    (MODULE / 'results/shunt-regulator-control.json').write_text(json.dumps(result, indent=1) + '\n')
