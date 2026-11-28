"""CB-068. Bind the revised shunt capacitors to manufacturer part sheets and coil-node results."""
from math import pi
import json
from output_thermal_budget import RESULTS,read

if __name__=='__main__':
    rows=read('winding-witness-395-825')['pulses']
    assert len(rows)==16 and all(r['completed'] for r in rows)
    entry=max(r['coil_peaks'][0]['peak_V']+r['coil_peaks'][0]['end_node_peak_to_ground_V'] for r in rows)
    mid=max(r['coil_peaks'][0]['end_node_peak_to_ground_V'] for r in rows)
    end=max(r['coil_peaks'][1]['end_node_peak_to_ground_V'] for r in rows)
    parts=[]
    for tag,cap,node,peak in [('471',470,'entry',entry),('820',82,'middle',mid),
                              ('121',120,'mixer',end),('681',680,'mixer',end)]:
        name=f'C1206C{tag}FCGACTU'
        parts.append(dict(part=name,capacitance_pF=cap,node=node,finite_node_limit_V=peak,
                  DC_rating_V=500,nominal_20kHz_135Vpk_mA=2*pi*20000*135*cap*1e-9,
                  sheet='https://search.kemet.com/component-documentation/download/specsheet/'+name))
    (RESULTS/'mixer-cap-ratings.json').write_text(json.dumps(dict(parts=parts,initial_pct=1,TCC_ppm_K=30,
        largest_temp_departure_K=60,combined_upper_pct=100*(1.01*(1+60*30e-6)-1)),indent=1)+'\n')
