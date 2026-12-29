"""Bound series-pass heating from the two actual screen resistor currents in archived runs."""
import hashlib
import json
import math
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]/'simulation'
CEILING_V = 375
FEED_OHM = 2200


def bound(window):
    raw = window['b_screen']
    # The mean need not be at the center of the ripple.
    v_high = raw['mean'] + raw['pp']
    v_low = raw['mean'] - raw['pp']
    ideal_drop = max(0, v_high - CEILING_V)
    rms_sum = sum(math.sqrt(window[side]['screen_resistor_W']/FEED_OHM) for side in 'ab')
    return dict(raw_upper_V=v_high, raw_lower_V=v_low, ideal_drop_upper_V=ideal_drop,
                tube_screen_mean_A=sum(window[side]['screen_mA'] for side in 'ab')/1000,
                pass_rms_upper_A=rms_sum, ideal_mean_pass_heat_upper_W=ideal_drop*rms_sum,
                speaker_W=window['fundamental_W'], thd_pct=window['thd_pct'])


if __name__ == '__main__':
    playing = SIM/'screen-clamp-playing.json'
    rated = SIM/'guard-rated-power.json'
    rows = [(r['case'],r['guard'],r['simulation']) for r in json.loads(playing.read_text())['rows']]
    for group in json.loads(rated.read_text())['groups']:
        row = group['attempts'][-1]
        rows.append((row['case'],'matched',row['simulation']))
    corners = [dict(case=label, guard=guard, window=key, selector_V=run['mains_V'],
                    line=run['line_fraction'], pickup_mV=run['pickup_mVpk'], **bound(run[key]))
               for label,guard,run in rows for key in ('prior','final')]
    healthy = [r for r in corners if r['guard'] != 'short']
    max_w = max(r['ideal_mean_pass_heat_upper_W'] for r in healthy)
    fault_w = max(r['ideal_mean_pass_heat_upper_W'] for r in corners)
    assert all(r['raw_upper_V'] < CEILING_V for r in corners if r['guard'] == 'matched')
    assert max(r['tube_screen_mean_A'] for r in healthy) > .05
    result = dict(checkpoint='CB-295', hardware_verified=False, ceiling_V=CEILING_V,
                  screen_feed_ohm=FEED_OHM, max_fitted_mean_heat_bound_W=max_w,
                  max_including_catch_short_W=fault_w, assumed_air_C=50,
                  target_case_C=75, assumed_interface_K_W=1,
                  sink_max_K_W=(75-50)/fault_w-1, pass_candidate='IXTH30N60L2',
                  source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (playing,rated)},
                  rows=corners)
    (SIM/'screen-pass-budget.json').write_text(json.dumps(result,indent=2)+'\n')
