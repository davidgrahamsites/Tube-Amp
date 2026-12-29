"""Replay one surviving AC contactor using the catalog clamp and an assumed first-zero arc."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json

from check_primary_disconnect_pair import SIM, replay
from check_screen_start_clamp import SHA, read_model


def replay_corner(job, model, limit, loads):
    selector, phase, warm = job
    frequency = 60 if selector == 120 else 50
    base = replay(selector, phase, warm, model, limit, loads)
    trip = base['trip_after_return_s']
    assert trip is not None
    # Control and arc allowances are design assumptions. No arc is simulated.
    delay = .001 + .010 * 1.5 + .5 / frequency
    cut = replay(selector, phase, warm, model, limit, loads, trip, offsets=(None, delay))
    assert cut['primary']['last_cycle_A'] < 1e-5
    return dict(selector_V=selector, phase_deg=phase, warm=warm,
                assumed_delay_s=delay, cut=cut)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model = read_model(parser.parse_args().model)
    limit = json.loads((SIM/'short-outage-trip.json').read_text())['effective_late_Arms']
    loads = json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']['playing_load']
    jobs = product((120, 220), range(0, 360, 45), (False, True))
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(partial(replay_corner, model=model, limit=limit, loads=loads), jobs))
    rail = json.loads((SIM.parent/'aux-supply/results/primary-coil-budget.json').read_text())
    vmax = max(rail['rail_V'])
    # Allow for a 2 Uc coil transient and an assumed 5 V wiring overshoot.
    drain = vmax + 2*vmax + 5
    candidate_led_A = .010
    added = 2 * candidate_led_A * vmax
    results = dict(checkpoint='CB-294', hardware_verified=False, model_sha256=SHA,
                   suppressor='Schneider LA4KC1B', candidate_switch='TI CSD19538Q3A',
                   drain_budget_V=drain, drain_absolute_rating_V=100,
                   inductive_overshoot_allowance_V=5, led_assumed_A_each=candidate_led_A,
                   led_ceiling_A_each=min(rail['margin_W']/vmax,rail['margin_A'])/2,
                   accessory_load_W=added, remaining_W=rail['margin_W']-added,
                   remaining_A=rail['margin_A']-2*candidate_led_A, rows=rows)
    assert drain < .8 * 100 and results['remaining_W'] > 0 and results['remaining_A'] > 0
    (SIM/'primary-clamp-delay.json').write_text(json.dumps(results, indent=2)+'\n')
