"""CB-104. Open and restore a return conductor with its resistor and capacitor still connected."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json

from output_thermal_budget import RESULTS
from raw_surge_sensor import ladder, measures


def simulate(args):
    routing,broken,edge,ground,side=args
    total_pf=3300*(.9 if side=='early' else 1.1)
    bank=ladder(ground,15 if side=='early' else 100,2,side)
    bank='\n'.join(line for line in bank.splitlines() if not line.startswith('Rbottom'))
    ground_id=(0,0,1,1) if routing=='two paired returns' else (0,1,2,3)
    lower=10000*(1.003 if side=='early' else .997)
    components=[]
    for i,node in enumerate(ground_id):
        components.append(f'Rleg{i} tap g{node} {lower}')
    # Different conductors carry the two capacitor returns in both arrangements.
    for cap in (0,1):
        components.append(f'Cguard{cap} tap g{cap} {total_pf}p')
    for n in sorted(set(ground_id)):
        if n==broken:
            components.append(f'Sreturn g{n} 0 control 0 contact')
        else:
            components.append(f'Rreturn{n} g{n} 0 .01')
    deck=f"""Raw monitor return open at normal line, surge then restoration
Vcontrol control 0 PWL(0 1 100u 1 100.05u 0 1.4m 0 1.40005m 1)
.model contact SW(Ron=.01 Roff=1e12 Vt=.5 Vh=0)
Vraw raw 0 PWL(0 440 350u 440 {350+edge}u 550 800u 550 {800+edge}u 0 1.1m 0 {1100+edge}u 440)
{bank}
"""+'\n'.join(components)+f"""
.tran 0 1.8m 0 {min(.1,edge/8)}u
.meas tran lowest MIN V(tap)
.meas tran highest MAX V(tap)
.meas tran surged FIND V(tap) AT=.78m
.meas tran restored FIND V(tap) AT=1.79m
"""
    return dict(routing=routing,opened_leg=broken,edge_us=edge,stage_pF=ground,corner=side,
                **measures(deck,('lowest','highest','surged','restored')))


if __name__=='__main__':
    jobs=[]
    for routing,count in [('two paired returns',2),('four separate returns',4)]:
        jobs+=list(product((routing,),range(count),(.1,100),(0,20),('early','late')))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(simulate,jobs))
    (RESULTS/'raw-return-fault.json').write_text(json.dumps(dict(rows=rows),indent=1)+'\n')
