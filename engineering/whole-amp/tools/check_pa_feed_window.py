"""Check whether a larger charge resistor protects the split PA without starving its load."""
from concurrent.futures import ProcessPoolExecutor
import json
from math import log
from pathlib import Path
import sys

from check_pa_supply_span import AMP, run

sys.path.insert(0,str(AMP/'effects-loop/common-buffer/tools'))
from monitored_regulator import load_step


def evaluate(case):
    return load_step(*case)


if __name__ == '__main__':
    span = run()
    raw, trip, cap = span['raw_V'],span['trip_V'],span['surviving_F']
    ceiling = span['bounds'][-1]['positive_ceiling_V']
    # Only full feed and a 10%-current tail contribute to the effective time.
    bounds = [dict(full_feed_ms=ms,tail_ms=5,
                   required_minimum_ohm=(ms+.5)*.001/(cap*log((raw-trip)/(raw-ceiling))))
              for ms in (2,8,10)]
    limit = bounds[-1]['required_minimum_ohm']
    # Resistances here are total effective feed values, not new orderable parts.
    jobs = [(340,ctr,cap*1e6,16.5,r) for ctr in (.4,2) for r in (916.5,limit,limit*1.05)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        steps=list(pool.map(evaluate,jobs))
    result = dict(checkpoint='CB-220',source_trough_V=340,source_crest_V=350,load_A=.0165,
                  positive_run_min_V=300,positive_fault_ceiling_V=ceiling,trip_V=trip,
                  maximum_feed_at_crest_ohm=(350-300)/.0165,bounds=bounds,steps=steps)
    (AMP/'simulation/pa-feed-window.json').write_text(json.dumps(result,indent=1)+'\n')
