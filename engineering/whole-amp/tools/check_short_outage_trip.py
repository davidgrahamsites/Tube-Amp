"""Replay the independent late winding-trip threshold with both bypass paths stuck."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json

from check_bypass_short_outage import SIM, replay
from check_screen_start_clamp import read_model, SHA


def guarded(job, threshold, actuation):
    free = replay(job,winding_trip_A=threshold)
    detected = free['late_trip_s']
    if detected is None:
        return dict(uninterrupted=free,interrupted=None)
    cut = detected + actuation
    interrupted = replay(job,winding_trip_A=threshold,cut_after_return=cut)
    assert abs(interrupted['late_trip_s']-detected)<.0001
    return dict(uninterrupted=free,cut_after_return_s=cut,interrupted=interrupted)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    model = read_model(parser.parse_args().model)
    ref = json.loads((SIM/'ht-restart-shutdown.json').read_text())
    threshold = ref['late_Arms']+ref['allowed_underread_A']
    profiles = json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']
    jobs = [(m,p,g,name,r,'held',model) for (name,r),m,p,g in
            product(profiles.items(),(120,220),(0,90),(.001,.010,.020,.050))]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(partial(guarded,threshold=threshold,actuation=ref['actuation_s']),jobs))
    (SIM/'short-outage-trip.json').write_text(json.dumps(dict(checkpoint='CB-283',
        effective_late_Arms=threshold, actuation_s=ref['actuation_s'], model_sha256=SHA,
        rows=rows, hardware_verified=False),indent=1)+'\n')
