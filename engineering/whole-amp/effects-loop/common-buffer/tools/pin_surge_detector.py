"""CB-100. Evaluate the independent PA-pin comparator on the same raw fault waveform."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json

from raw_surge_sensor import measures
from supply_detector import MODEL
from output_thermal_budget import RESULTS, read


def detect(args,resistance=855):
    final,edge,initial,stage_pf,tap_pf,logic=args
    cap=read('tight-cutoff')['rows'][0]['surviving_uF']
    upper=322000*1.001
    stage=[]
    last='pa'
    for i in range(4):
        pin=f'j{i}' if i<3 else 'sense'
        stage.append(f'R{i} {last} {pin} {upper/4}')
        if i<3 and stage_pf:
            stage.append(f'C{i} {pin} 0 {stage_pf}p')
        last=pin
    network='\n'.join(stage)
    deck=f"""Late PA sensor with series pass and guard failed
.lib "{MODEL}"
Vlogic logic 0 {logic}
Vref ref 0 2.5265
Vraw raw 0 PWL(0 440 .2m 440 {200+edge}u {final})
Vgate gate 0 PWL(0 0 199.99u 0 .2m 1)
Vclosed close 0 1
Srun raw feed gate 0 sw
Rfeed feed pa {resistance}
Vinitial pre 0 {initial}
Sinit pre pa close gate sw
.model sw SW(Ron=.001 Roff=1e12 Vt=.5 Vh=0)
Cbank pa 0 {cap}u
{network}
Rbottom sense 0 {2490*.999}
Cprobe sense 0 {tap_pf}p
Ibias sense 0 62.5n
Xpin ref sense logic 0 valid LM2903B
Rpull logic valid 4.7k
Cout valid 0 100p
.tran 0 32m 0 1u
.meas tran initial FIND V(pa) AT=190u
.meas tran healthy FIND V(valid) AT=190u
.meas tran validlow WHEN V(valid)={logic*.3} FALL=1
.meas tran trip_pin FIND V(pa) WHEN V(valid)={logic*.3} FALL=1
.meas tran aftertrip FIND V(valid) WHEN V(pa)=331 RISE=1
.meas tran finish FIND V(valid) AT=31.9m
"""
    v=measures(deck,('initial','healthy','validlow','trip_pin','aftertrip','finish'))
    assert abs(v['initial']-initial)<.005 and v['healthy']>logic*.7 and v['aftertrip']<logic*.3,v
    assert .0002<v['validlow']<.032 and 320<v['trip_pin']<333,v
    return dict(raw_V=final,edge_us=edge,initial_V=initial,stage_pF=stage_pf,tap_pF=tap_pf,
                logic_V=logic,detect_s=v['validlow']-.0002,PA_at_detect_V=v['trip_pin'],output_at_331_V=v['aftertrip'],output_at_end_V=v['finish'])


if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(detect,product((440,475,550),(1,100),(310,320),
                                          (0,20),(900,1100),(4.75,5.25))))
    (RESULTS/'pin-surge-detector.json').write_text(json.dumps(dict(model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
        rows=rows),indent=1)+'\n')
