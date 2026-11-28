"""CB-074. Check shorted-bank damping against both integration step and channel identity."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import re
import sys
from quiet_solver_agreement import capture,compare
from output_thermal_budget import read,RESULTS


def damping(net,added):
    for name,base in [('Rbulk20',.018),('Rcer20',.00375)]:
        pattern=rf'(?m)^({name} \S+ \S+) (\S+)$'
        def replace(match):
            assert abs(float(match[2])-base-.15)<1e-8
            return f'{match[1]} {base+added:.8g}'
        net,count=re.subn(pattern,replace,net)
        assert count==1
    return net


def run(job):
    net,row,step,added=job
    result=compare((damping(net,added),row,step))
    # The earlier ngspice result is a valid cross-solver reference only at 0.15 ohm.
    if added!=.15:
        del result['ngspice_V'],result['difference_V']
    return dict(result,added_bank_ohm=added)


if __name__=='__main__':
    reference=read('winding-witness-395-825')['quiet']
    jobs=[]
    for leg,temp in product('AB',(-25,85)):
        row=max((r for r in reference if r['shorted']==leg and r['forced_temp_C']==temp),key=lambda r:r['quiet_peak_V'])
        data=(leg,'quiet',row['source_sign'],None,30,row['coupling'],1)
        spec=(*sys.argv[1:3],'charged',temp,row['terminal_pF'],row['bleed_kohm'],data)
        net=capture(spec,row)
        jobs.extend((net,row,step,added) for step,added in product((.25,.10,.05),(.15,.18,.22,.27)))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(run,jobs))
    (RESULTS/'quiet-damping.json').write_text(json.dumps(dict(rows=rows),indent=1)+'\n')
