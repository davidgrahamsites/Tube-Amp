"""CB-045. Move a measured share of calculated U5 branch loss to a series resistor."""
from itertools import product
from unittest.mock import patch
import json
import multiprocessing
from schottky_bridge import trial, thermal


def run(spec):
    source_heat=thermal.heat
    state={}
    def capture(row,contract,feed,r4,r5):
        state.update(row=row,contract=contract)
        return source_heat(row,contract,feed,r4,r5)
    with patch.object(thermal,'heat',capture):
        baseline=trial(spec)
    row,c=state['row'],state['contract']
    i4,i5=thermal.branch_A(row,'cascade')
    results=[]
    for r4,r5,tol in product((6.8,7.5,7.8,8.2),(0,15,18,20,22),(.05,.08)):
        rmin4,rmin5=(1-tol)*r4,(1-tol)*r5
        watts=source_heat(row,c,'cascade',rmin4,0)[0]
        watts['U5']-=i5*i5*rmin5
        u4_min=row['positive_V']['min']-i4*r4*(1+tol)
        u5_min=11.4-i5*r5*(1+tol)
        temps={case:thermal.junctions(watts,dict(thermal.JC,U4=3),*args)
               for case,args in thermal.FAULTS.items()}
        peak=max(t for values in temps.values() for t in values.values())
        results.append(dict(U4_ohm=r4,U5_ohm=r5,total_tolerance=tol,U4_min_V=u4_min,U5_min_V=u5_min,
               U4_resistor_W=i4*i4*r4*(1+tol),U5_resistor_W=i5*i5*r5*(1+tol),
               junctions_C=temps,passed=u4_min>=13 and u5_min>=8 and peak<=100))
    return dict(curve=baseline['curve'],deck=baseline['hash'],line_V=baseline['mains_V'],
                heavy=baseline['heavy'],input_U4_A=i4,input_U5_A=i5,options=results)


if __name__=='__main__':
    ref=json.loads((thermal.MODULE/'results/guard-transformer.json').read_text())
    source=json.loads((thermal.MODULE/'results/rail-power-budget.json').read_text())['refined']
    jobs=[]
    for row,curve in product(source,('25C_max_points','125C_max_points','cold_extra_150mV','light_drop_sensitivity')):
        mode=next(m for m in ref['modes'] if any(abs(m['selector_V']*f-row['mains_V'])<.001 for f in (.9,1.1)))
        profile=next(p for p in ref['baseline']['profiles'] if p['name']==row['load'])
        jobs.append((row,mode,profile,curve,6.8))
    with multiprocessing.get_context('spawn').Pool(3) as pool:
        rows=pool.map(run,jobs)
    (thermal.MODULE/'results/cascade-heat.json').write_text(json.dumps(dict(scope='Steady raw load; U5 fed from regulated U4 with added series resistor. Nominal resistors tested at ±5% and wider ±8% total bounds. Excludes local ambient rise from resistor heat, start-up and shorts.',rows=rows),indent=1)+'\n')
