"""CB-077. Test one WSL2512 bulk resistor with actual high-capacitance and ESL corners."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import sys
from pathlib import Path

from output_thermal_budget import read,RESULTS
from quiet_damping import damping
from quiet_solver_agreement import capture,compare
from receiver_tolerances import component

if __name__=='__main__':
    sic,diode,parameters=sys.argv[1:]
    vendor=json.loads(Path(parameters).read_text())[0]
    assert set(vendor)>={'product_joule','max_op_temp','power_rating','overload_factor'}
    ambient=85
    joules=vendor['product_joule']*.2*(325-(ambient-25))/325
    power=vendor['power_rating']*(vendor['max_op_temp']-ambient)/(vendor['max_op_temp']-70)
    crossover=joules/max(joules,power*vendor['overload_factor'])
    pulse=read('damping-resistor-pulse')['rows']
    reference=read('winding-witness-395-825')['quiet']
    jobs=[]
    for leg,t in product('AB',(-25,85)):
        row=max((r for r in reference if r['shorted']==leg and r['forced_temp_C']==t),key=lambda r:r['quiet_peak_V'])
        spec=(sic,diode,'charged',t,row['terminal_pF'],row['bleed_kohm'],
              (leg,'quiet',row['source_sign'],None,30,row['coupling'],1))
        original=capture(spec,row)
        for extra,bulk,rb in product((.5,5),(2640,3960),(.18,.22)):
            deck=damping(original,rb)
            deck=component(deck,'Lbulk20',f'{10+extra}n')
            deck=component(deck,'Cbulk20',f'{bulk}u')
            jobs.append(((deck,row,.1),extra,bulk,rb))
    def check(job):
        solver,extra,bulk,rb=job
        result=compare(solver)
        del result['ngspice_V'],result['difference_V']
        return dict(result,extra_nH=extra,bulk_uF=bulk,added_ohm=rb)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(check,jobs))
    receipt=dict(part='WSL2512R2000FEA',manufacturer_parameters=vendor,ambient_C=ambient,
                 calculator_short_pulse_J=joules,derated_W=power,crossover_s=crossover,
                 worst_rectangle_J=max(r['bulk_group_peak_W'] for r in pulse)*.012,rows=rows)
    (RESULTS/'compact-damper.json').write_text(json.dumps(receipt,indent=1)+'\n')
