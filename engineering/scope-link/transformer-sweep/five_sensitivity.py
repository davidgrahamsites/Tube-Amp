"""Sensitivity check for FB-486. Use alternate trace widths and a 50 Hz nuisance term."""
from math import log10
import csv
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from measure_screen import XS,midpoint
from fit_input import save_table


def fit(path,hz,us,width):
    with Image.open(path) as im:rgb=np.asarray(im.convert('RGB'))
    r,g,b=rgb.transpose(2,0,1)
    y,a=midpoint((r>160)&(g>150)&(b<94),width)
    c,d=midpoint((r<94)&(g>149)&(b>155),width)
    k=a&d
    if k.sum()<125:raise ValueError('Coverage')
    t=(XS[k]-137)*us/25e6
    angle=t*2*np.pi*hz
    basis=[np.ones(len(t)),np.cos(angle),np.sin(angle)]
    if hz<=200:basis.extend([np.cos(2*np.pi*t*50),np.sin(2*np.pi*t*50)])
    A=np.column_stack(basis)
    if np.linalg.cond(A)>8:raise ValueError('Basis separation')
    coef=np.linalg.lstsq(A,(c-y)[k]*.08,rcond=None)[0]
    return 2*np.hypot(coef[1],coef[2])


def analyze(folder):
    output=[]
    for name in ['series','bass']:
        root=folder/name
        refs={}
        for row in csv.DictReader((root/'points.csv').open()):
            k=row['step']
            hz=int(row['hz'])
            vals={}
            for width in [7,14]:
                scores=[fit(root/f'{k}-{i}.png',hz,int(row['us']),width) for i in (1,2)]
                val=np.mean(scores)
                reference=refs.setdefault((hz,width),val)
                change=20*log10((val/reference)*200/float(row['mv']))
                vals[f'Vpp_width{width}']=val
                vals[f'dB_width{width}']=change
                vals[f'delta_dB_width{width}']=change-float(row['db'])
            output.append(dict(run=name,step=k,**vals))
    save_table(folder/'sensitivity.csv',output)
    print('Largest absolute shift in dB',max(abs(r[k]) for r in output for k in r if k.startswith('delta_')))
    for r in output:
        if r['step'].endswith('-6'):print(r['run'],r['step'],round(r['dB_width7'],3),round(r['dB_width14'],3))


if __name__=='__main__':analyze(Path(sys.argv[1]))
