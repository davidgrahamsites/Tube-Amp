"""Test available drive at the AQV209G reverse-voltage boundary with both commands on."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from dual_relay_load import MODULE, measures


def test(library, raw, termination):
    # Positive terminal voltage is referenced to the driver markings.
    # A crossed harness applies its negative to the physical LED.
    target = {'normal': 3.4, 'reverse_limit': 5.0, 'local_clamp_trial': 1.0}
    deck = f"""CB-193 two enabled branches, one crossed input
.lib "{library}"
Vraw raw 0 {raw}
Rfirst raw mid 20
Rsecond mid bus 20
Imid mid 0 4m
Ibus bus 0 1m
"""
    for name in ('tested', 'healthy'):
        deck += f"""
Rf{name} bus in{name} 333.3
Rb{name} in{name} 0 9900
Cin{name} in{name} 0 100n
Xreg{name} in{name} an{name} out{name} LM317L_TRANS
Rs{name} out{name} an{name} 108.9
Rsh{name} an{name} k{name} 6732
Vsink{name} k{name} 0 .3
"""
    deck += 'Dhealthy anhealthy mh healthy\nVhealthy mh khealthy 0\n'
    deck += '.model healthy D(Ron=.01 Roff=1T Vfwd=3.4)\n'
    if termination != 'open':
        deck += 'Dtest antested mt probe\nVtest mt ktested 0\n'
        deck += f'.model probe D(Ron=.01 Roff=1T Vfwd={target[termination]})\n'
    probes = {'terminal_v': 'V(antested,ktested)', 'healthy_a': 'I(Vhealthy)'}
    if termination != 'open':
        probes['terminal_a'] = 'I(Vtest)'
    deck += '.tran 0 250u 0 1u\n'
    for key, probe in probes.items():
        deck += f'.meas tran {key} AVG {probe} FROM=150u TO=240u\n'
    return dict(raw_V=raw, termination=termination, **measures(deck, probes))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    lib = parser.parse_args().library.resolve()
    digest = sha256(lib.read_bytes()).hexdigest()
    if digest != '52c881eccf05988114f34e1a78033215476cc24d3a5836df7640bd21a96d99f3':
        raise ValueError('Use TI SNVMAW3 LM317L_TRANS.LIB')
    rows = [test(lib, raw, term) for raw, term in product((16., 26.92), ('normal', 'reverse_limit', 'open', 'local_clamp_trial'))]
    for row in rows:
        if not .010 < row['healthy_a'] < .013:
            raise ValueError(row)
    output = dict(checkpoint='CB-193', model_sha256=digest, temperature_C=27, results=rows)
    (MODULE/'results/relay-input-polarity.json').write_text(json.dumps(output, indent=2)+'\n')
