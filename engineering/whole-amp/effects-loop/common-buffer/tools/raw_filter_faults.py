"""CB-103. Keep the raw-sense pin inside the stress limits with one divider or filter fault."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

from interruption_charge import charged, check
from output_thermal_budget import RESULTS, read
from raw_surge_sensor import normal, passive, powered


def failed(job):
    fault,pf,other,edge,side=job
    return dict(fault=fault,total_pF=pf,**passive((other,pf,2,edge,side),fault))


def updated_interruption(times):
    minimum=read('feed-interruption-margin')['resistance_range_ohm'][0]
    capacitance=read('interruption-charge')['surviving_F']
    rows=[]
    for raw,initial in product((475,550),(310,320)):
        slow=max(r['since_edge_s'] for r in times if r['final_V']==raw)
        start=charged(initial,raw,slow,capacitance,minimum)
        rows.append(check((raw,initial,'revised raw only',start,10,5,capacitance),minimum))
    return rows


if __name__=='__main__':
    model=Path(sys.argv[1]).resolve()
    assert sha256(model.read_bytes()).hexdigest()==read('qualified-monitor')['model_sha256']
    # Allow 10% total per 3300 pF part and 15-100 pF additional at the tap.
    intact=(5955,7360)
    one=(2985,3730)
    faults=['intact','one capacitor short','one lower short','one lower open']
    faults += [f'upper {i} {tag}' for i,tag in product(range(8),('open','short'))]
    jobs=list(product(faults,intact,(0,20),(.1,),('early','late')))
    jobs+=list(product(('one capacitor open',),one,(0,20),(.1,100),('early','late')))
    # Counterexample: one upper open with two smaller, 1 nF filters or a single one.
    jobs+=list(product(('upper 7 open',),(915,1815),(0,20),(.1,),('early',)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        pins=list(pool.map(failed,jobs))
        times=list(pool.map(powered,product((model,),(0,20),(one[0],intact[-1]),(0,2),(1,100),(4.75,5.25),(475,550))))
        valid=list(pool.map(normal,product((model,),(0,20),(one[0],intact[-1]),(0,2),(.1,100),(4.75,5.25))))
    result=dict(part='GRM2165C1H332JA01',pins=pins,timing=times,normal=valid,
                interruption=updated_interruption(times))
    (RESULTS/'raw-filter-faults.json').write_text(json.dumps(result,indent=1)+'\n')
