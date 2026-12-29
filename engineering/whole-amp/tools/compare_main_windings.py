"""Compare three Hammond transformer drawings using identical warm amplifier load cases."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json

from check_main_winding_supply import AMP, WINDINGS, child


def compare(case):
    part, index, mains, scale, resistance = case
    row = child([index, mains, scale, resistance, 16577.1484375, 4e-5, part])
    signals = row['signals']
    ht_segments = [signals[f'i(v{leg})']['rms'] for leg in ('a','t','b')]
    return dict(part=part, audio_index=index, mains_V=mains, line_fraction=scale,
                copper_multiplier=resistance, ht_segment_Arms=ht_segments,
                ht_drawing_A=WINDINGS[part].ht_rated_A,
                primary_VA=row['primary_VA'], heater_Vrms=signals['v(heater)']['rms'],
                b_main_V=signals['v(main)']['mean'], b_pre_V=signals['v(pre)']['mean'],
                bias_V=signals['v(bias)']['mean'])


if __name__=='__main__':
    # Compare the specified DCR tolerance limits at cold and warm temperatures.
    cases = product(WINDINGS, (0,1,3), (120,220), (.9,1,1.1), (.8,1,1.2*(1+.00393*60)))
    with ThreadPoolExecutor(max_workers=4) as workers:
        rows=list(workers.map(compare,cases))
    dest=AMP/'simulation/winding-comparison.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-200',rows=rows),indent=1)+'\n')
