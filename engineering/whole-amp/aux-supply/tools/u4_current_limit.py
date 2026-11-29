"""Check the LT3086 T7 current-limit connection, short current and rail recovery."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
import re
import subprocess
from math import isfinite
from pathlib import Path
import sys

from logic_heatsink import MODULE

sys.path.insert(0,str(MODULE.parent/'effects-loop/common-buffer/tools'))
from raw_surge_sensor import measures

MODEL = Path.home()/'Library/Application Support/LTspice/lib/sub/LT3086.sub'
BUDGETED_GROUND_AND_PRELOAD_A = .025 + .0013   # Remove budgeted U4 ground current and explicit preload.


def branches():
    raw=json.loads((MODULE/'results/raw-monitor-load.json').read_text())['rows']
    rail=json.loads((MODULE/'results/monitor-u4-margin.json').read_text())['rows']
    weak=min(rail,key=lambda r:r['U4_min_V'])
    strong=max(rail,key=lambda r:r['junction_C']['U4'])
    corners={}
    for name,row,edge,sign in [('low',weak,'min',1),('high',strong,'max',-1)]:
        source=next(r for r in raw if r['deck']==row['deck'])
        corners[name]=(source['positive'][edge],7.5*(1+sign*row['tolerance']),
                       row['current_A']-BUDGETED_GROUND_AND_PRELOAD_A,row['deck'])
    unloaded=max(r['positive']['max'] for r in raw)
    corners['unloaded-bound']=(unloaded,*corners['high'][1:3],'stiff maximum across raw decks; high-load demand applied')
    return corners


def circuit(model,corner,temp,resistance,cap_uF):
    raw,feed,demand,_=corner
    if resistance=='ground':
        limit='Vmon mon 0 0'
    elif resistance=='lifted':
        limit='Rlift mon 0 1e9\nClift mon 0 10p'
    else:
        limit=f'Rlim mon 0 {resistance}\nRcomp mon lag 976\nCcomp lag 0 12n'
    return f"""LT3086 at U4, failed and restored 12 V output
Vraw raw 0 PWL(0 0 .0001 {raw})
Rfeed raw src {feed}
Cin src 0 1u Rser=.02
Vin src inp 0
Xreg gndpin ilim ilim cdc pgref set out 0 0 inp 0 inp temp track pg LT3086 Rpkg=4 Tpkg=10 Rsink=2.5 Tsink=250
Vground gndpin 0 0
Vsense ilim mon 0
{limit}
Rcdc cdc 0 1T
Rpg pg 0 1Meg
Rtemp temp 0 10Meg
Rtrack track 0 1G
Rpgref pgref 0 1k
Vout out res 0
Rset res set 232k
Cout res 0 {cap_uF}u Rser=.02
Rbleed res 0 10k
Bload res 0 I={demand}*limit(V(res)/11.4,0,1)
Vfault ctl 0 PWL(0 0 2m 0 2.01m 1 4m 1 4.01m 0)
Vshort res faultload 0
Bshort faultload 0 I=V(faultload)*(1e-12+10*V(ctl))
.lib "{model}"
.options plotwinsize=0 method=gear
.temp {temp}
.tran 0 9.3m 0 1u
"""


def simulate(spec):
    case,corner,temp,resistance,cap=spec
    deck=circuit(MODEL,corner,temp,resistance,cap)
    # Chip input and output probes exclude the input/output capacitor branch currents.
    watts='(V(inp)*I(Vin)-V(out)*I(Vout)+V(set)*I(Rset)-V(ilim)*I(Vsense))'
    expressions={'run_V':'V(res)','run_in_A':'I(Vin)','run_out_A':'I(Vout)',
                 'run_pin1_V':'V(ilim)','run_feed_W':'V(raw,src)*I(Rfeed)','fault_feed_W':'V(raw,src)*I(Rfeed)','run_ground_A':'I(Vground)','run_monitor_A':'I(Vsense)','run_W':watts,
                 'fault_in_A':'I(Vin)','fault_out_A':'I(Vout)','fault_V':'V(res)','fault_W':watts}
    for name,expr in expressions.items():
        window='FROM=3m TO=3.9m' if name.startswith('fault') else 'FROM=1.5m TO=1.9m'
        deck+=f'.meas tran {name} AVG {expr} {window}\n'
    deck+=f'''.meas tran fault_energy_J INTEG {watts} FROM=2.005m TO=4.005m
.meas tran short_peak_A MAX I(Vshort) FROM=2m TO=4m
.meas tran reg_peak_A MAX I(Vout) FROM=2m TO=4m
.meas tran restored_min_V MIN V(res) FROM=8m TO=9m
.meas tran final_V FIND V(res) AT=8.95m
'''
    names=list(expressions)+['fault_energy_J','short_peak_A','reg_peak_A','restored_min_V','final_V']
    metadata=dict(case=case,raw_V=corner[0],feed_ohm=corner[1],demand_A=corner[2],
                  source_deck=corner[3],ambient_setting_C=temp,pin1_ohm=resistance,cap_uF=cap,
                  deck_sha256=sha256(deck.encode()).hexdigest())
    try:
        measured=measures(deck,[n.lower() for n in names])
    except (RuntimeError,subprocess.TimeoutExpired) as error:
        # A truncated log can retain valid pre-fault windows. Never accept a partial run.
        tail=str(error)
        usable={}
        for n in names:
            match=re.search(rf'(?mi)^{n}: [^\r\n]*?=([-+.\deE]+)',tail)
            if match:
                usable[n]=float(match[1])
        return dict(**metadata,status='incomplete',partial=usable,
                    solver_message='timeout' if isinstance(error,subprocess.TimeoutExpired) else 'missing LTspice measurement')
    values={n:measured[n.lower()] for n in names}
    assert all(isfinite(v) for v in values.values()),spec
    return dict(**metadata,status='finished',**values)


def main():
    cases=branches()
    jobs=[(name,cases[name],temp,r,c) for name,temp,r,c in
          product(cases,(25,70),('ground','lifted',1500,1800),(10,22))]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(simulate,jobs))
    result=dict(model=MODEL.name,model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                circuit_source='Analog Devices LT3086 Rev C, pages 2–5, 13 and 18',
                model_time_constants_s=[10,250],short_ohm=.1,rows=rows)
    (MODULE/'results/u4-current-limit.json').write_text(json.dumps(result,indent=1)+'\n')


if __name__=='__main__':
    main()
