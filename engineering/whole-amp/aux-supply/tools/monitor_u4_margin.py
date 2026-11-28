"""CB-097. Restore U4 low-line margin for the regulated monitor load."""
import json
from math import sqrt
from logic_heatsink import CASES, JC, MODULE

if __name__=='__main__':
    inputs=json.loads((MODULE/'results/raw-monitor-load.json').read_text())['rows']
    rows=[]
    for deck in inputs:
        for base in deck['thermal']:
            tol=base['tolerance']
            current=sqrt(base['U4_resistor_W']/(7.8*(1+tol)))
            assert abs(deck['positive']['min']-current*7.8*(1+tol)-base['U4_min_V'])<1e-9
            air,sink,contact=CASES[base['case']]
            watts=current**2*(7.8-7.5)*(1-tol)
            temp=dict(base['junction_C'])
            for ic in ('U4','U6','U7'):
                temp[ic]+=sink*watts
            temp['U4']+=(JC['U4']+contact)*watts
            rows.append(dict(deck=deck['deck'],case=base['case'],tolerance=tol,current_A=current,
                U4_min_V=deck['positive']['min']-current*7.5*(1+tol),U5_min_V=base['U5_min_V'],
                U4_R_W=current**2*7.5*(1+tol),junction_C=temp))
    (MODULE/'results/monitor-u4-margin.json').write_text(json.dumps(dict(nominal_ohm=7.5,rows=rows),indent=1)+'\n')
