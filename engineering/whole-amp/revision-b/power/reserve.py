"""Test the paired startup blocking diodes and the loaded reserve before any main power request."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import json
import sys
import models as m
import check_prebias_isolation as source


def main(folder):
    bases={line:(folder/f'basis-{line}.cir').read_text() for line in m.LINES}
    faults=('one output missing','converter absent','open reserve','shorted reserve','main bias missing','converter remains on')
    vals=[(bases[v],v,c,s,'healthy',out) for v,c,s,out in product(m.LINES,(9,10,11),(-1,1),(.5,10))]
    vals.extend((bases[v],v,10,-1,f,10) for v in (108,235.4) for f in faults)
    singular=[(bases[v],v,'two junctions',failure) for v in (108,198,235.4,242)
              for failure in ('','grid end','source end','entire path')]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(source.transfer_pair,vals))
        contacts=list(pool.map(source.trial,singular))
    data=dict(scope='Extracted bias tap and copper for seven hot line cases. 50 ms proof with negative supply. Independent source is removed after transfer. The 235.4 V point uses the 220 V tap.',
              healthy=sum(r['fault']=='healthy' for r in rows),
              unexpected=[r for r in rows if r['play_allowed'] != (r['fault']=='healthy')],
              hardware_verified=False,rows=rows,blocking=contacts)
    (m.OUT/'reserve.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    print(len(rows),len(contacts),'unexpected',len(data['unexpected']),flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]))
