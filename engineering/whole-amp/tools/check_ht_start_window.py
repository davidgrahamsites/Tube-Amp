"""Find a single timed precharge that clears the fast winding trip at cold start."""
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product

from check_ht_precharge import AMP,simulate


def check(case):
    return simulate((*case,'timed'),end=case[-1]+.5)


if __name__=='__main__':
    cases=list(product((120,220),(0,45,90),(560.,680.,820.),(1.8,3.)))
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(check,cases))
    (AMP/'simulation/ht-start-window.json').write_text(json.dumps(dict(checkpoint='CB-260',early_fast_limit_A=.4275,
        rows=rows,hardware_verified=False),indent=1)+'\n')
