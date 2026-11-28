"""CB-066. Bound the output resistor power under arbitrary guarded fault repetition."""
import json
from output_thermal_budget import RESULTS,read

if __name__=='__main__':
    film=read('output-film-bank')
    guard=film['guard_max_A']
    initial=read('local-reservoir')['capacitor_max_energy_J']
    share=137*1.015/(film['nominal_ohm']*.985)
    rows=[]
    for volts in (300,320,350):
        average=share*volts*guard
        # Integrating energy conservation bounds resistor-bank heat by source
        # energy plus the initially stored capacitor energy. Assumes no other feed.
        window=share*initial/(1-average)
        rows.append(dict(rail_ceiling_V=volts,asymptotic_part_W=average,
                         seconds_for_mean_below_1W=window,part_share_of_initial_J=share*initial))
    result=dict(guard_max_A=guard,initial_cap_energy_J=initial,max_part_fraction=share,
        general_225kh_error_pct=.1+.6+25e-4*105,power_8kh_error_pct=.1+.4+25e-4*135,
        power_225kh_error_pct=.1+1.2+25e-4*135,rows=rows)
    (RESULTS/'guarded-repeat-energy.json').write_text(json.dumps(result,indent=1)+'\n')
