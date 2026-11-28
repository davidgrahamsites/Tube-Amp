"""CB-102. Compare startup, powered regulation and post-trip charge with a specified feed pair."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from itertools import product
from unittest.mock import patch
import json

from interruption_charge import charged, check
from monitored_regulator import build, load_step, probe, rail
from output_thermal_budget import RESULTS, read
from pin_surge_detector import detect
from precharge_stress import startup

RLOW, RHIGH = 2*470*.975, 2*470*1.025


if __name__=='__main__':
    cap=read('interruption-charge')['surviving_F']
    loads=read('cold-monitor-inputs')['max_monitor_charge_A']
    starts=[startup(raw,6800,.02673,135,1.07,feed_scale=RHIGH/900,extra_load_A=loads) for raw in range(340,441)]
    # Explicitly recompute the hard comparator near its late corner with the new resistor.
    detectors=list(product((440,475,550),(1,100),(310,320),(0,20),(900,1100),(4.75,5.25)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        pins=list(pool.map(partial(detect,resistance=RLOW),detectors))
        raw_sensor=read('raw-surge-sensor')['timing']
        trials=[]
        for raw,initial in product((440,475,550),(310,320)):
            hi=max(p['PA_at_detect_V'] for p in pins if (p['raw_V'],p['initial_V'])==(raw,initial))
            paths={'PA pin only':hi}
            if raw>440:
                slow=max(r['since_edge_s'] for r in raw_sensor if r['final_V']==raw)
                paths['raw only']=charged(initial,raw,slow,cap,RLOW)
            paths['both']=min(paths.values())
            trials += [(raw,initial,name,start,delay,tail,cap) for (name,start),delay,tail in
                       product(paths.items(),(.5,2,10),(0,5))]
        interruption=list(pool.map(partial(check,resistance=RLOW),trials))
    storage=(127.2525,188,207.27)
    steps=[load_step(raw,ctr,c,load,r) for raw,ctr,c,load,r in
           product((340,440),(.4,2),(storage[0],storage[-1]),(8,16.5),(RLOW,RHIGH))]
    loops=[]
    for r in (RLOW,RHIGH):
        with patch.object(rail.supply_loop,'regulator',partial(build,resistance=r)):
            for raw,ctr,c in product((340,390,440),(.4,1,2),storage):
                loops.append(dict(feed_ohm=r,**probe(raw,True,ctr,c)))
    stress=[]
    for r1,r2,mode in product((RLOW/2,RHIGH/2),(RLOW/2,RHIGH/2),('regulated','both limits short')):
        current=.048115 if mode=='regulated' else 550/(r1+r2)
        stress.append(dict(R1_ohm=r1,R2_ohm=r2,mode=mode,I_A=current,R1_V=current*r1,
                           R1_peak_W=current**2*r1,R1_J_at_1s=current**2*r1))
    (RESULTS/'feed-interruption-margin.json').write_text(json.dumps(dict(part='HSA50470RF',quantity=2,
          resistance_range_ohm=[RLOW,RHIGH],starts=starts,pins=pins,interruption=interruption,
          steps=steps,loops=loops,stress=stress),indent=1)+'\n')
