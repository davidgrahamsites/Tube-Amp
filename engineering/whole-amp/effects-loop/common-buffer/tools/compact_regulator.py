"""CB-080. Check the compact bulk resistor in the worst full and depleted playing faults."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import sys
from unittest.mock import patch

from centered_gain import PAIR, PARTS
from integrated_charger import signal
from output_thermal_budget import read, RESULTS
from qualified_damping import solve
from regulator_bank import LIB_SHA
from hashlib import sha256
from pathlib import Path
from winding_centering import specification, original, receiver


def cases(sic, diode):
    reference = read('qualified-damping-regulator')['rows']
    windings = specification(PAIR)
    for mode, temp, damping in product(('full','depleted'),(-25,85),(.18,.22)):
        base = max((r for r in reference if (r['mode'],r['temp_C'],r['added_bank_ohm']) == (mode,temp,damping)),
                   key=lambda r:r['residual_V'])
        cap, sign, phase = base['cap_pF'], base['sign'], base['phase_deg']
        cap_sign = 1 if cap>680 else -1
        with patch.object(original,'SPEC',windings), patch.object(receiver,'COILS',tuple(c['L'] for c in windings['coils'])), \
             patch.object(receiver,'CAPS',(*PARTS[:3],680)):
            net = signal(sic,diode,temp,cap,sign,phase,charger_pf=(20,20))
            net = receiver.configure(net,(-1,-1),(cap_sign,)*4)
        for name,value in [('RISO',base['RISO_ohm']),('Rbulk19',.018+damping),('Rlocal19',.00375+damping)]:
            net = receiver.component(net,name,value)
        for extra,bulk in product((.5,5),(2640,3960)):
            deck = receiver.component(net,'Lbulk19',f'{10+extra}n')
            deck = receiver.component(deck,'Cbulk19',f'{bulk}u')
            yield ((mode,temp,cap,sign,phase,deck),dict(package_ESL_nH=extra,bulk_uF=bulk,damping_ohm=damping,
                                                       RISO_ohm=base['RISO_ohm'],reference_V=base['residual_V']))


if __name__ == '__main__':
    sic, diode, model = sys.argv[1:]
    assert sha256(Path(model).read_bytes()).hexdigest() == LIB_SHA
    def run(job):
        case, parameters = job
        return dict(solve(case,model),**parameters)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(run,cases(sic,diode)))
    (RESULTS/'compact-regulator.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
