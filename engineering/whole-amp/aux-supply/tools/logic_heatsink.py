"""CB-050. Remove U5 heat from the common sink; calculate separate sink requirements."""
import json
from pathlib import Path

MODULE=Path(__file__).resolve().parents[1]
# CB-045 thermal paths. Junction-to-case and contact are separate from sink-to-air.
CASES={'normal_60C':(60,1.6,1),'air_70C':(70,1.6,1),'restricted_sink_3K_W':(60,3,1),
       'poor_contact_3K_W':(60,1.6,3)}
JC={'U4':3,'U5':5,'U6':3,'U7':5}


def calculate():
    rows=[]
    for trial in json.loads((MODULE/'results/cascade-heat.json').read_text())['rows']:
        for option in trial['options']:
            if (option['U4_ohm'],option['U5_ohm'])!=(7.8,20):
                continue
            baseline=option['junctions_C']
            # Identical ambient and shared sink; contact rose from 1 to 3 K/W on each IC.
            watts={ic:(baseline['poor_contact_3K_W'][ic]-baseline['normal_60C'][ic])/2 for ic in JC}
            for name,(air,sink,contact) in CASES.items():
                for ic,jc in JC.items():
                    check=air+sink*sum(watts.values())+(contact+jc)*watts[ic]
                    assert abs(check-baseline[name][ic])<1e-9
                for local in (10,15,20,25):
                    common=sum(w for ic,w in watts.items() if ic!='U5')
                    junction={ic:air+sink*common+(jc+contact)*watts[ic] for ic,jc in JC.items() if ic!='U5'}
                    junction['U5']=air+(local+JC['U5']+contact)*watts['U5']
                    rows.append(dict(deck=trial['deck'],curve=trial['curve'],tolerance=option['total_tolerance'],
                        thermal_case=name,local_sink_K_W=local,U5_power_W=watts['U5'],
                        max_local_sink_K_W=(100-air)/watts['U5']-JC['U5']-contact,
                        U4_C=junction['U4'],U5_C=junction['U5'],highest_C=max(junction.values()),
                        passed=option['passed'] and max(junction.values())<=100))
    return rows


if __name__=='__main__':
    result=dict(part='Wakefield 657-10ABEP',source='https://wakefieldthermal.com/content/data_sheets/647%20%281%29.pdf',
         assumptions='Separate U5 heatsink; common sink for U4/U6/U7. Same air temperature at both. '
                     'Sensitivity 10–25 K/W is not a guaranteed fit or thermal rating at low power.',rows=calculate())
    (MODULE/'results/logic-heatsink.json').write_text(json.dumps(result,indent=1)+'\n')
