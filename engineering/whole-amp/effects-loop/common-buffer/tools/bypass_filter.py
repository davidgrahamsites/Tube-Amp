"""CB-090. Resolve false bypass observations without adding delay to the raw veto."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from output_thermal_budget import RESULTS, read
from precharge_comparator import run


if __name__=='__main__':
    model=Path(sys.argv[1]).resolve()
    reference=read('qualified-monitor')
    assert sha256(model.read_bytes()).hexdigest()==reference['model_sha256']
    jobs=[]
    for row in reference['common_mode']:
        args=(model,row['logic_V'],row['load_pF'],row['ramp_ms'])
        leak=5 if row['actual_drop_V']<8 else -5
        jobs.append((args,'TLV9022',row['stray_pF'],row['actual_drop_V'],row['surge_V'],(9900,9,leak)))
    for logic,edge,leak in product((4.75,5.25),(.001,.1),(-5,5)):
        jobs.append(((model,logic,100,edge),'TLV9022',(10,100),None,(440,550),(10100,11,leak)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(lambda job:run(*job),jobs))
    (RESULTS/'bypass-filter.json').write_text(json.dumps(dict(steady=results[:48],changes=results[48:]),indent=1)+'\n')
