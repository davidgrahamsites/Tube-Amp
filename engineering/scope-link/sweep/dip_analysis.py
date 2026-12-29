"""Fit a single sine and a constant to each CH1 raw trace. No code-to-volt calibration."""
from pathlib import Path
from math import sin, cos, tau, hypot, sqrt, log10
from statistics import mean
from functools import lru_cache
import csv
import json
import re
import sys

@lru_cache(maxsize=24)
def basis(cycles):
    omega = tau * cycles / 15000
    u = [cos(omega*i) for i in range(15000)]
    v = [sin(omega*i) for i in range(15000)]
    x0, y0 = sum(u)/len(u), sum(v)/len(v)
    x = [t-x0 for t in u]
    y = [t-y0 for t in v]
    return x, y, dot(x,x), dot(x,y), dot(y,y)

def dot(x,y):
    return sum(a*b for a,b in zip(x,y))

def ratio(value, ref):
    return 20*log10(value/ref)

def fit(data, hz, ms):
    if len(data)!=15000 or 0 in data or 255 in data:
        raise ValueError('Incomplete or clipped record')
    cycles=hz*12*ms/1000
    x,y,xx,xy,yy=basis(cycles)
    sx,sy=dot(x,data),dot(y,data)
    d=xx*yy-xy*xy
    a=(sx*yy-sy*xy)/d
    b=(sy*xx-sx*xy)/d
    signal=hypot(a,b)/sqrt(2)
    dc=sum(data)/len(data)
    err=sqrt(sum((z-dc-a*u-b*v)**2 for z,u,v in zip(data,x,y))/len(data))
    if signal<=0 or err/signal>0.08:
        raise ValueError(f'Check frequency or settling at {hz} Hz. Residual / amplitude {err/signal:.4f}')
    return signal,err

def analyze(root, channel=1):
    if channel not in (1,2): raise ValueError("Rigol source must be CH1 or CH2")
    src=root/'readings'
    log=(root/'readings.log').read_text()
    rows=[]
    for name in re.findall(r' Checked ([^\n ]+)',log):
        block,step,mv,ms,hz=map(int,re.fullmatch(r'(\d+)-(\d+)-(\d+)mV-(\d+)ms-(\d+)Hz',name).groups())
        [setting]=json.loads((src/(name+'.json')).read_text())
        expected=dict(channel=channel,waveform="SIN",amplitude=0.2,unit="VPP",loadOhms="High Z",offsetV=0,outputOn=True,frequencyHz=hz)
        if setting!=expected or not (src/(name+'.png')).is_file():
            raise ValueError(name)
        for n in (1,2,3):
            key=f'{name}-{n}'
            if not re.search(r'^.+ '+re.escape(key)+rf' period .* {mv} mV/div, {ms} ms/div$',log,re.M):
                raise ValueError('Missing scale evidence at '+key)
            signal,err=fit((src/(key+'.bin')).read_bytes(),hz,ms)
            rows.append(dict(block=block,step=step,mV_per_div=mv,ms_per_div=ms,Hz=hz,read=n,
                             RMS_codes=signal,residual_codes=err,trace=key+'.bin'))
    for b in sorted(set(i['block'] for i in rows)):
        group=[r for r in rows if r['block']==b]
        ref=[r['RMS_codes'] for r in group if r['Hz']==1000]
        if not ref:continue
        for r in group:r['dB_re_1k']=ratio(r['RMS_codes'],mean(ref))
        print(b,group[0]['mV_per_div'],group[0]['ms_per_div'],len(group),'reads',end='  ')
        for f in sorted(set(r['Hz'] for r in group)):
            print(f,round(ratio(mean(i['RMS_codes'] for i in group if i['Hz']==f),mean(ref)),4),end=' | ')
        print()
    return rows

def write(root,out,rows):
    rec=root/'readings'
    for phase in ('before','after'):
        pair=json.loads((rec/(phase+'.json')).read_text())
        if [r['outputOn'] for r in pair] != [False,False]:raise ValueError(phase)
    if len(rows)!=69 or len(set(r['trace'] for r in rows))!=69 or not (rec/'off.png').exists():
        raise ValueError("Incomplete run")
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    parser.add_argument("out",type=Path,nargs="?")
    parser.add_argument("--source",type=int,choices=(1,2),default=1)
    args=parser.parse_args()
    readings=analyze(args.path,args.source)
    if args.out: write(args.path,args.out,readings)

