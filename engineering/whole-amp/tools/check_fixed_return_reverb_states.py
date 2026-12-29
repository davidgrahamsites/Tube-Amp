"""CB-447. Compare the fixed 93.2 pF return with the original on both reverb settings."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from check_return_equalizer import front_end
from check_return_fixed_parts_band import get_filter_model, summarize
from check_return_equalizer_trim import assemble
from check_loaded_return_mix import change, netlist
from check_return_upper_band import simulate
from screen_return_filter_parts import SIM, model_paths


def run(files):
    models = model_paths(files)
    active = assemble(models, 91)
    muted = change(active, 'RMUTE wetmute 0 1T', 'RMUTE wetmute 0 .05')
    muted = change(muted, 'Rfinal WET_AC 0 1T', 'Rfinal WET_AC 0 .05')
    controls = json.loads((SIM / 'return-fixed-equalizer.json').read_bytes())
    decks = []
    for state in ('active','muted'):
        native = netlist(models.sic, models.diode, 6600, 42.26, 0, 0, state, 1000)
        native = change(native, 'RBLEED port 0 1meg', 'RBLEED port 0 680k')
        assert sha256(native.encode()).hexdigest() == controls['native_deck_sha256'][state]
        decks.append(native)
    decks.extend((active,muted))
    stimulus = 'VINPUT pedal 0 DC 0 AC 1\nRpedal pedal tip 100\nRpull tip 0 1meg\nClead tip 0 500p'
    front = front_end(models.model, stimulus).rstrip() + '\n'
    front = change(front, 'Ceq1_c20 eq1_out eq1_m 82p', 'Ceq1_c20 eq1_out eq1_m 91p')
    front = change(front, '.options method=gear reltol=1e-4', '\n'.join(
        line for line in active.splitlines() if line.startswith('.options')))
    sweep = ((1999,20,20000),)
    with ProcessPoolExecutor(max_workers=3) as pool:
        refs_on, refs_off, on, off = pool.map(simulate, ((d,sweep) for d in decks))
        ratio = get_filter_model(front, pool)
    archive = json.loads((SIM/'return-filter-parts.json').read_bytes())
    fitted, = (r for r in archive['rows'] if r['cap_pF']==[91,2.2] and r['grade']=='measured')
    validated = json.loads((SIM/'return-fixed-parts-band.json').read_bytes())
    cases=[]
    for corner in fitted['corners']:
        gain=ratio(corner['values'])
        states={}
        for key,reference,nominal in [('on',refs_on,on),('off',refs_off,off)]:
            trial={f:nominal[f]*g for f,g in zip(sorted(nominal),gain,strict=True)}
            states[key]=summarize(trial,reference)
        previous, = (r for r in validated['cases'] if r['grade']=='measured' and r['pattern']==corner['index'])
        for upper,band in states['on'].items():
            for quantity in ('minimum_dB','maximum_dB'):
                assert abs(band[quantity]-previous['bands'][upper][quantity]) < 1e-6
        cases.append(dict(component_pattern=corner['index'],bands=states))
    def switch_effect(a,b):
        change_dB=np.asarray([20*np.log10(abs(b[f]/a[f])) for f in sorted(a)])
        return dict(minimum_dB=float(change_dB.min()),maximum_dB=float(change_dB.max()))
    result=dict(checkpoint='CB-447',hardware_verified=False,cases=cases,
                off_minus_on_JR1_dB=dict(native=switch_effect(refs_on,refs_off),candidate=switch_effect(on,off)),
                tested='1999 frequencies per case from 20 Hz to 20 kHz. Input at J4. Two settled K3 contact states, same signal source and nominal transformer. Spring pickup quiet. Healthy nominal DC bias held for filter-part changes. The same upstream filter ratio multiplies both switch states.',
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in
                    [Path(__file__),SIM/'return-fixed-parts-band.json',SIM/'return-filter-parts.json',SIM/'return-fixed-equalizer.json']})
    target=SIM/'fixed-return-reverb-states.json'
    temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    temp.replace(target)
    print(result['off_minus_on_JR1_dB'])
    for state in ('on','off'):
        print(state,[sum(r['bands'][state][band]['within_half_dB'] for r in cases) for band in ('5000','10000','15000','20000')])

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',nargs=3)
    run(parser.parse_args().models)
