"""CB-047. Loaded LT1763 input short at both 680 pF tolerances and worst RECOM coupling."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from integrated_charger import signal, simulate, gain, DIODE_SHA, MODEL_SHA, LIB_SHA


if __name__=='__main__':
    sic,diode,model=sys.argv[1:]
    assert sha256(Path(model).read_bytes()).hexdigest()==LIB_SHA
    jobs=[]
    for t,cap,sign,phase in product((-25,85),(680*552.7/560,680*567.3/560),(-1,1),(90,270)):
        deck=signal(sic,diode,t,cap,sign,phase,charger_pf=(20,20))
        jobs.extend((mode,t,cap,sign,phase,deck) for mode in ('control','full','depleted'))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(simulate,model=model),jobs))
    out=dict(charger_pF_each=20,opto_pF_each=2,sic_sha256=MODEL_SHA,diode_sha256=DIODE_SHA,
             regulator_sha256=LIB_SHA,rows=rows)
    (gain.MODULE/'results/regulated-mixer.json').write_text(json.dumps(out,indent=1,default=float)+'\n')
