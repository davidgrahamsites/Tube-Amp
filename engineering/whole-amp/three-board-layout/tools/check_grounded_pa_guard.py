"""Retain the auxiliary clamp collector but restore the grounded PA lower supply."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import argparse
import json

import check_pa_tracking_clamp as guard


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav199','pnp'):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    models = args.sic,args.us1g,args.bav199,args.pnp
    jobs = [(models,'grounded_tracking',site,duration,sign,130,'at_fault',8,2)
            for site,duration,sign in product(('pin','shared','pin_both','auxiliary'),(8,1000),(-1,1))]
    jobs.extend([(models,mode,'pin',8,1,130,'at_fault',8,4)
                 for mode in ('grounded','tracking','grounded_tracking')])
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(guard.fault,jobs))
    result = dict(checkpoint='CB-219',rows=rows,temperature_C=85,
                  R927_ohm=1000000,physical_survival_verified=False)
    (Path(__file__).resolve().parents[2]/'simulation/grounded-pa-guard.json').write_text(json.dumps(result,indent=1)+'\n')
