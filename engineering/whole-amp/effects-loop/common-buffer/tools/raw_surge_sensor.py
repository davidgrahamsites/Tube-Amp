"""CB-098/099. Measure distributed raw-divider pickup and the delay to a valid low output."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import re
import subprocess

from output_thermal_budget import RESULTS, read
from regulator_bank import EXE


def ladder(ground_pf, tap_pf, pickup_pf, corner, fault=None):
    upper, lower = (1.003, .997) if corner=='late' else (.997, 1.003)
    parts=[]
    node='raw'
    for idx in range(8):
        dest=f'j{idx}' if idx<7 else 'tap'
        r=57600*upper
        if fault==f'upper {idx} open': r=1e15
        if fault==f'upper {idx} short': r=.001
        parts.append(f'R{idx} {node} {dest} {r}')
        if idx<7 and ground_pf:
            parts.append(f'C{idx} {dest} 0 {ground_pf}p')
        node=dest
    bottom=2500*lower*(4/3 if fault=='one lower open' else 1)
    if fault in ('one lower short','one capacitor short'): bottom=.001
    parts += [f'Rbottom tap 0 {bottom}', f'Ctap tap 0 {tap_pf}p']
    if pickup_pf:
        parts.append(f'Cpickup raw tap {pickup_pf}p')
    return '\n'.join(parts)


def measures(deck,names,*,timeout=60):
    with TemporaryDirectory(prefix='renegade-raw-surge-') as directory:
        path=Path(directory)/'surge.cir'
        path.write_text(deck+'\n.end\n')
        result=subprocess.run([EXE,'-b',str(path)],capture_output=True,timeout=timeout)
        log=path.with_suffix('.log').read_bytes().decode('utf-16le')
        if result.returncode:
            raise RuntimeError(log[-2400:])
        values={}
        for name in names:
            line=next((s for s in log.splitlines() if s.startswith((name+':',name+'='))),None)
            if not line: raise RuntimeError(log[-2500:])
            # LTspice prints WHEN times after "at" and MAX/MIN values after "=".
            if re.search(rf'(?im)^\.meas tran {name} WHEN ',deck):
                match=re.search(r'\bat\s*(?:=\s*)?([-+.\deE]+)',line,re.IGNORECASE)
            else:
                match=re.search(r'=\s*([-+.\deE]+)',line)
            if not match: raise RuntimeError(line)
            values[name]=float(match[1])
        return values


def passive(args,fault=None):
    ground,tap,pickup,edge_us,corner=args
    # Ramp from zero and then return to zero after full settling. With logic
    # off, omit the macro and clamps so a bad pin voltage remains visible.
    deck=f"""Unpowered raw window input
Vraw raw 0 PWL(0 0 100u 0 {100+edge_us}u 550 1m 550 {1000+edge_us}u 0)
{ladder(ground,tap,pickup,corner,fault)}
.tran 0 1.8m 0 {min(.1,edge_us/10)}u
.meas tran highest MAX V(tap)
.meas tran lowest MIN V(tap)
"""
    return dict(ground_pF=ground,tap_pF=tap,pickup_pF=pickup,edge_us=edge_us,corner=corner,
                **measures(deck,('highest','lowest')))


def powered(args):
    model,ground,tap,pickup,edge_us,logic,final=args
    # The failed upper channel releases permanently. The surviving upper channel
    # and the healthy lower comparator share the pull-up. Take no voting benefit.
    deck=f"""Late raw veto with one surviving upper comparator
.lib "{model}"
Vraw raw 0 PWL(0 440 .1m 440 {100+edge_us}u {final})
{ladder(ground,tap,pickup,'late')}
Ibias tap 0 60n
Vlogic logic 0 {logic}
Vlimit hi 0 2.5285
Vlow lo 0 1.25
Xhigh hi tap logic 0 valid TLV9022
Xlow tap lo logic 0 valid TLV9022
Rpull logic valid 5.1k
Cout valid 0 100p
.tran 0 .8m 0 .05u
.meas tran initial FIND V(valid) AT=90u
.meas tran accepted WHEN V(valid)={logic*.3} FALL=1
.meas tran finish FIND V(valid) AT=.79m
"""
    values=measures(deck,('initial','accepted','finish'))
    assert .0001<values['accepted']<.0008
    assert values['initial']>.7*logic and values['finish']<.3*logic,values
    raw_crossing=.0001+edge_us*1e-6*(read('raw-reference-faults')['window']['high_trip_V'][1]-440)/(final-440)
    return dict(ground_pF=ground,tap_pF=tap,pickup_pF=pickup,edge_us=edge_us,
                logic_V=logic,final_V=final,raw_crossing_s=raw_crossing,
                since_edge_s=values['accepted']-.0001,since_dc_trip_s=values['accepted']-raw_crossing,**values)


def normal(args):
    model,ground,tap,pickup,edge,logic=args
    deck=f"""Valid raw line, two rising and falling edges
.lib "{model}"
Vraw raw 0 PWL(0 340 100u 340 {100+edge}u 450 500u 450 {500+edge}u 340
+ 900u 340 {900+edge}u 450 1.3m 450 {1300+edge}u 340)
{ladder(ground,tap,pickup,'early')}
Ibias 0 tap 60n
Vlogic logic 0 {logic}
Vhi ref 0 2.4715
Vlo lo 0 1.27
Xhigh ref tap logic 0 valid TLV9022
Xlow tap lo logic 0 valid TLV9022
Rpull logic valid 5.1k
Cout valid 0 100p
.tran 0 1.6m 0 {min(.05,edge/8)}u
.meas tran minimum MIN V(valid) FROM=90u TO=1.59m
.meas tran pinpeak MAX V(tap) FROM=90u TO=1.59m
"""
    return dict(ground_pF=ground,tap_pF=tap,pickup_pF=pickup,edge_us=edge,logic_V=logic,
                **measures(deck,('minimum','pinpeak')))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',type=Path)
    args=parser.parse_args()
    model=args.model.resolve()
    digest=sha256(model.read_bytes()).hexdigest()
    assert digest==read('qualified-monitor')['model_sha256']
    with ThreadPoolExecutor(max_workers=4) as pool:
        pins=list(pool.map(passive,product((0,20),(15,100,915,1200),(0,2),(.1,1,100),('early','late'))))
        timing=list(pool.map(powered,product((model,),(0,20),(915,1200),(0,2),(1,100),(4.75,5.25),(475,550))))
        healthy=list(pool.map(normal,product((model,),(0,20),(915,1200),(0,2),(.1,100),(4.75,5.25))))
    (RESULTS/'raw-surge-sensor.json').write_text(json.dumps(dict(model_sha256=digest,pins=pins,timing=timing,normal=healthy),indent=1)+'\n')
