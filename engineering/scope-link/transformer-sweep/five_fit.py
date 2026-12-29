"""Fit simultaneous P1 minus B+ screens. Used only while both generator channels are off."""
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import sys

import numpy as np
from PIL import Image
from measure_screen import XS, midpoint, check_axes, solve

GLYPH=[66,97,81,73,70,0,96,0,62,81,73,69,62,0,62,81,73,69,62,0,31,32,64]
# Earlier 200 mVpp references, rounded. Use the 80 Hz point only for a broad 82 Hz contact check.
PILOT={1000:2.29,200:2.04,82:1.88,40:1.75,20:1.53}


def fit(path,hz,us):
    with Image.open(path) as im:
        rgb=np.asarray(im.convert('RGB'))
    if rgb.shape!=(234,320,3): raise ValueError("Wrong image dimensions")
    r,g,b=rgb.transpose(2,0,1)
    masks=[(r>160)&(g>150)&(b<94),(r<94)&(g>149)&(b>155)]
    check_axes(rgb,masks,glyph_override=GLYPH)
    (y,oky),(c,okc)=[midpoint(m,10) for m in masks]
    good=oky & okc
    if good.sum()<130:raise ValueError("Insufficient simultaneous columns")
    x=XS[good].astype(float)-137
    w=2*np.pi*hz*us/25e6
    d=(c-y)[good]*.080
    raw,err=solve(x,d,w)
    keep=abs(err-np.median(err))<max(.24,6*np.median(abs(err-np.median(err))))
    if keep.sum()<max(120,len(x)*.88) or np.ptp(x[keep])<190:
        raise ValueError("Poor coverage or large excursions")
    v,e=solve(x[keep],d[keep],w)
    rms=np.linalg.norm(v[1:])/np.sqrt(2)
    def err_at(q):
        return np.std(solve(x[keep],d[keep],w*q)[1])
    factor=min(np.arange(.94,1.061,.002),key=err_at)
    top=min(float(y[good].min()),float(c[good].min()))
    bottom=max(float(y[good].max()),float(c[good].max()))
    return dict(file=path.name,digest=hashlib.sha256(rgb[14:192,16:259].tobytes()).hexdigest(),
                vpp=float(rms*np.sqrt(8)),vrms=float(rms),residual=float(np.std(e)),cols=int(keep.sum()),
                fit_hz=float(hz*factor),top=top,bottom=bottom,plain_vpp=float(2*np.linalg.norm(raw[1:])))


def step(root,code):
    row=next(i for i in csv.DictReader((root/'schedule.csv').open()) if i['step']==code)
    hz,us,mv=(int(row[k]) for k in ['hz','us','mv'])
    one,two=json.loads((root/f'{code}.json').read_text())
    if not (one['channel']==1 and one['outputOn'] and one['waveform']=='SIN' and one['unit']=='VPP'
            and one['frequencyHz']==hz and one['offsetV']==0 and one['loadOhms']=='High Z'
            and abs(1000*one['amplitude']-mv)<.51 and two['channel']==2 and not two['outputOn']):
        raise ValueError("Unexpected generator state")
    frames=[fit(root/f'{code}-{i}.png',hz,us) for i in [1,2]]
    values=list({t['digest']:t for t in frames}.values())
    out=median(v['vpp'] for v in values)
    if code==f'{hz}-1': ref=out
    else:
        first=json.loads((root/f'{hz}-1-fit.json').read_text())
        if any(t['digest']==u['digest'] for t in frames for u in first['frames']) and mv!=200:
            raise ValueError("Stale screen")
        ref=first['vpp']
    if not .77*PILOT[hz]<ref<1.23*PILOT[hz] or out<.3:raise ValueError("Check signal or contacts")
    db=20*math.log10(out/ref*200/mv)
    reasons=[]
    if db<=-1:reasons.append('1 dB drop')
    second=None
    # After manual review at 710 mVpp, a separate repeat uses a second, higher reference.
    # Keep the 200 mVpp comparison. Require agreement with the first ramp at the overlap.
    if (root/'bass.flag').exists():
        if hz not in (40,20):raise ValueError('Wrong repeat frequency')
        if mv<=710:
            prior=json.loads((root.parent/'series'/f'{code}-fit.json').read_text())
            if abs(20*math.log10(out/prior['vpp']))>1.0:reasons.append('overlap mismatch')
        if mv>=710:
            base=json.loads((root/f'{hz}-3-fit.json').read_text())
            second=20*math.log10(out/base['vpp']*500/mv)
            if second>=2 or second<=-1:reasons.append('500 mV reference departure')
            if mv>710:
                prev=json.loads((root/f'{hz}-{int(code.split("-")[1])-1}-fit.json').read_text())
                change=20*math.log10(out/prev['vpp']*prev['mv']/mv)
                if abs(change)>.85:reasons.append('step departure')
        if out>11.8 or db>3.8:reasons.append('bass output guard')
        if mv<=500 and db>=2:reasons.append('early rise')
    elif db>=2:reasons.append('2 dB rise')
    if out>13.0:reasons.append('output guard')
    if max(abs(v['fit_hz']/hz-1) for v in values)>.032:reasons.append('period')
    if any(v['residual']>max(.095,.07*v['vrms']) for v in values):reasons.append('shape')
    if any(v['top']<20 or v['bottom']>208 for v in values):reasons.append('scope range')
    if abs(frames[0]['vpp']-frames[1]['vpp'])>max(.1,.055*out):reasons.append('spread')
    return dict(step=code,hz=hz,us=us,mv=mv,vpp=out,vrms=out/math.sqrt(8),db=db,n=len(values),
                flags=', '.join(reasons),frames=frames)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    if (folder/'bass.flag').exists()!=('--bass' in sys.argv):raise ValueError('Capture mode mismatch')
    item=step(folder,sys.argv[2])
    with (folder/(item['step']+'-fit.json')).open('x') as fp:json.dump(item,fp,indent=2)
    print('%s %d mVpp -> %.4f Vpp, %+.3f dB, %d views %s'%(item['step'],item['mv'],item['vpp'],item['db'],item['n'],item['flags']))
    sys.exit(10 if item['flags'] else 0)

