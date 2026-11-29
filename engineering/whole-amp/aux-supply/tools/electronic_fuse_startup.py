"""Ramp the protected branch into ADI's LT3086 model, including both local capacitors."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json

from u4_current_limit import MODEL, circuit, measures
from protected_input_short import LIMIT_A
from reservoir_delivery import RESULTS

# 22 nF effective +/-10%; TI current and gain extrema. Use the 100 mOhm
# on-state sensitivity because the steady branch current is below 0.6 A.
SLEW = {'slow': 1.775e-6*23.5/24.2e-9,'fast': 2.225e-6*26/19.8e-9}
NORMAL_DEMAND = .3861-.025-.0013  # budgeted U4 input less maximum ground current and preload


def startup(args):
    raw,feed,temp,cap,speed,limit = args
    base = circuit(MODEL,(raw,feed,NORMAL_DEMAND,'fused-bank trial'),temp,1800,cap)
    old = f'Vraw raw 0 PWL(0 0 .0001 {raw})\nRfeed raw src {feed}\nCin src 0 1u Rser=.02'
    ramp_time = raw/SLEW[speed]
    new = f'''Vraw raw 0 {raw}
Vcommand cmd 0 PWL(0 0 .0001 0 {.0001+ramp_time} {raw})
Bswitch raw pass I=limit((V(cmd)-V(eout))/.1,0,{limit})
Vsw pass eout 0
Cef eout 0 1u Rser=.02
Rfeed eout src {feed}
Cin src 0 330n Rser=.02'''
    assert old in base
    deck = base.replace(old,new).replace('PWL(0 0 2m 0 2.01m 1 4m 1 4.01m 0)','0')
    deck = deck.replace('.tran 0 9.3m 0 1u','.tran 0 32m 0 3u')
    deck += f'''
.meas tran peak_a MAX I(Vsw)
.meas tran duration_at_limit_s INTEG if(I(Vsw)>{.99*limit},1,0) FROM=0 TO=32m
.meas tran output_final_v FIND V(res) AT=31.9m
.meas tran peak_switch_w MAX (V(raw,eout)*I(Vsw))
.meas tran energy_switch_j INTEG (V(raw,eout)*I(Vsw)) FROM=0 TO=32m
.meas tran input_final_v FIND V(src) AT=31.9m
.meas tran end_time MAX time
'''
    values=measures(deck,['peak_a','duration_at_limit_s','output_final_v','peak_switch_w',
                          'energy_switch_j','input_final_v','end_time'])
    assert abs(values['end_time']-.032)<1e-7
    return dict(raw_V=raw,feed_ohm=feed,ambient_C=temp,output_uF=cap,slew=speed,
                limit_A=limit,ramp_s=ramp_time,deck_sha256=sha256(deck.encode()).hexdigest(),**values)


def main():
    feed = json.loads((RESULTS/'fused-bank-feed.json').read_bytes())
    low_case = next(s for s in feed['scenarios'] if s['name']=='2 A delivery and 10 A charge')
    low_raw = min(r['board_positive_min_V'] for r in low_case['rows'])
    # Round down to the nearest 50 mV so startup includes the loaded supply floor.
    raw_floor = int(low_raw*20)/20
    tolerance = 1.01*1.006*(1.005+.1/7.8)-1
    jobs=list(product((raw_floor,27.),(7.8*(1-tolerance),7.8*(1+tolerance)),(25,70),(10,22),SLEW,LIMIT_A))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(startup,jobs))
    report=dict(checkpoint='CB-147', circuit='1 uF at electronic fuse output, 330 nF after series pair, LT3086 T7 model and 1.80k limit network.',
                scope='Start from an energised stiff bank. The electronic fuse imposes a voltage ramp and an instantaneous forward current limit. It has no thermal feedback, timer, reverse current or wiring inductance. Peak loss and injected energy need a physical thermal bound. Load is full budget scaled with output voltage. This is not a cold winding ramp, rearm, or rail-loss trial.',
                LT3086_model_sha256=sha256(MODEL.read_bytes()).hexdigest(),normal_demand_A=NORMAL_DEMAND,
                slew_V_per_s=SLEW,cases=rows)
    (RESULTS/'electronic-fuse-startup.json').write_text(json.dumps(report,indent=2)+'\n')
    print('cases',len(rows),'minimum final output',min(r['output_final_v'] for r in rows),
          'max at limit s',max(r['duration_at_limit_s'] for r in rows),
          'max switch energy',max(r['energy_switch_j'] for r in rows))


if __name__=='__main__':
    main()
