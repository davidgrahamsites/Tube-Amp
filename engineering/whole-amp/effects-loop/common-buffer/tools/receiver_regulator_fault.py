"""CB-052. Couple the revised receiver to the real regulator model at both tolerance endpoints."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from integrated_charger import DIODE_SHA,LIB_SHA,MODEL_SHA,gain,signal,simulate
from receiver_tolerances import configure


if __name__=='__main__':
    sic,diode,model=sys.argv[1:]
    assert sha256(Path(model).read_bytes()).hexdigest()==LIB_SHA
    jobs=[]
    for t,polarity,phase,corner in product((-25,85),(-1,1),(90,270),(-1,1)):
        cap=680*(1+corner*.013)
        net=signal(sic,diode,t,cap,polarity,phase,charger_pf=(20,20))
        net=configure(net,(-1,-1),(corner,)*4)
        jobs.extend((mode,t,cap,polarity,phase,net) for mode in ('control','full','depleted'))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(partial(simulate,model=model),jobs))
    result=dict(isolation_pF_each=20,winding_fraction=.9,diode_sha256=DIODE_SHA,
                sic_sha256=MODEL_SHA,LT1763_sha256=LIB_SHA,rows=rows)
    (gain.MODULE/'results/receiver-regulator-fault.json').write_text(json.dumps(result,indent=1,default=float)+'\n')
