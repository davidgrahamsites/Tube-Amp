"""Check the additional 13.2 V fault envelope from the U5 study against K3. No native changes."""
from pathlib import Path
from itertools import product
from hashlib import sha256
import json
import numpy as np
import k3 as k
from k3_transients import groups,simulate

STUDY={'SMBJ16A':(14.4,28.6),'SMBJ18A':(16.2,32.2),'SMBJ20A':(18.,35.7)}


def corner(rail,floor):
    result=[]
    for i,row in enumerate(k.BASE):
        if row['rail_V']!=max(k.CONFIG['voltage_V']):continue
        b=dict(row,rail_V=rail,initial_A=rail/row['coil_ohm'],L_H=row['L_H']+.0001)
        for path,(a,c) in k.DAMPNET.items():
            resistance=sum(1/n for n in (a,c) if n)
            if resistance:
                electrical=k.old.release(b,820*.98/resistance,None if path.startswith('suppressor') else floor)
            else:
                current=np.geomspace(b['dropout_trial_A'],b['initial_A'],2049)
                electrical=float(np.trapezoid(b['L_H']/(b['coil_ohm']*current+floor-rail),current))
            for charge in (100,200):
                p=k.pull(k.R342,charge*1.e-9)
                total=k.COMMAND+.005+p['tail_s']+electrical
                result.append(dict(row=i,rail_V=rail,floor_V=floor,path=path,charge_nC=charge,settled_s=total,
                   margin_s=.025-total,peak_A=b['initial_A'],peak_J=.5*b['L_H']*b['initial_A']**2))
    return result


def analysis():
    bounds=[]
    for name,(floor,top) in STUDY.items():
        for rail in (12.6,13.2):
            trial=corner(rail,floor)
            worst=max(trial,key=lambda t:t['settled_s'])
            driver=k.pull(k.R342)
            shorted=max(q['peak_A'] for q in trial)+rail/(1640*.98)
            bounds.append(dict(name=name,low= floor,high=top,worst=worst,rows=len(trial),
                 min_s=min(q['margin_s'] for q in trial),one_short_A=shorted,
                 min_100nC_s=min(q['margin_s'] for q in trial if q['charge_nC']==100),
                 forced_ratio=shorted/driver['minimum_base_A'],over=sum(q['margin_s']<0 for q in trial)))
    return bounds


def run():
    bounds=analysis()
    for q in bounds:
        print(q['name'],q['worst']['rail_V'],q['min_s'],q['min_100nC_s'],q['forced_ratio'],flush=True)
    select=next(q for q in bounds if q['min_s']>.0005 and q['worst']['rail_V']==13.2)
    initial=select['worst']['row']
    samples=[]
    for path,lead,var in product([*k.DAMPNET,'D341 short','D342 short','TVS short'],(1,10,100),('slow','voltage')):
        samples.append(simulate((len(samples),dict(case=initial,rail_V=13.2,path=path,uH=lead,variant=var,lower_V=select['low'],
                      upper_V=select['high'],charge_nC=200))))
    good=[q for q in samples if not q['held_due_to_fault']]
    data=dict(hardware_verified=False,source_sha256=sha256((k.REV/'evidence/k3.json').read_bytes()).hexdigest(),
         method='Compare the normal 12.6 V ceiling and the 13.2 V logic-branch stress case. Use 90 percent of each stand-off rating as a lower clamp sensitivity and 110 percent of each published maximum rounded up as the high sensitivity. No minimum or maximum pulse clamp at this current is assumed guaranteed.',
         bounds=bounds,selection=select,peak_V=max(q['collector_peak_V'] for q in samples),
         peak_W=max(q[tag]['peak_per_resistor_W'] for tag in ('local','remote') for q in samples),
         latest_s=max(q['settled_trial_s'] for q in good),failures=len(samples)-len(good),samples=samples)
    print(select['name'],data['peak_V'],data['peak_W'],data['latest_s'],data['failures'])
    (k.REV/'evidence/k3-high.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    run()
