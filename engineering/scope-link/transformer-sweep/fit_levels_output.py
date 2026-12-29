"""P1 minus B+ from paired screen columns only. Separate raw files are for acquisition checks."""
from pathlib import Path
import csv
import json
import sys
from hashlib import sha256
from statistics import median
import numpy as np
from PIL import Image
from measure_screen import midpoint, check_axes, XS
from fit_input import save_table

ONE_V=[66,127,64,0,96,0,62,81,73,69,62,0,62,81,73,69,62,0,31,32,64,32,31]
STEPS={'low':[0,50,100,150,200,250],
       'wide':[0,100,200,250,300,330,350,358,350,300,200,100,0,0,200,358,200,0]}


def screen(im,div,us,width):
    r,g,b=im.transpose(2,0,1)
    masks=[(r>160)&(g>150)&(b<94),(r<94)&(g>149)&(b>155)]
    check_axes(im,masks,glyph_override=ONE_V if div==1 else None)
    (y,keep1),(c,keep2)=[midpoint(m,width) for m in masks]
    common=keep1 & keep2
    x=XS[common].astype(float)-137
    d=(c-y)[common]*div/25
    w=2*np.pi*us/25000
    def fit(rate,valid,n=1):
        angle=x*w*rate
        A=np.column_stack([np.ones(len(x))]+[fn(angle*j) for j in range(1,n+1) for fn in (np.cos,np.sin)])
        v=np.linalg.lstsq(A[valid],d[valid],rcond=None)[0]
        residual=d-A@v
        return np.hypot(v[1::2],v[2::2])/np.sqrt(2),residual,np.std(residual[valid])
    allcols=np.ones(x.shape,bool)
    _,e,_=fit(1,allcols)
    keep=np.abs(e-np.median(e))<max(3.5*div/25,6*np.median(abs(e-np.median(e))))
    if keep.sum()<120 or np.ptp(x[keep])<190 or np.histogram((x[keep]*w/(2*np.pi))%1,12,range=(0,1))[0].min()<2:
        raise ValueError('insufficient screen coverage')
    a,_,rms=fit(1,keep)
    h,_,_=fit(1,keep,10)
    best=min((fit(q/1000,keep)[2],q) for q in range(970,1031,2))[1]
    return dict(Vrms=a[0],Vpp=np.sqrt(8)*a[0],columns=keep.sum(),residual_mV=rms*1000,
                fitted_Hz=best,H2_10_pct=100*np.linalg.norm(h[1:])/h[0],
                H2_5_pct=100*np.linalg.norm(h[1:5])/h[0],H2_pct=100*h[1]/h[0],
                H3_pct=100*h[2]/h[0],harmonics_mV=1000*np.linalg.norm(h[1:]))


def points(path,run,preview):
    base=path/run
    div={'low':.5,'wide':1}[run]
    plan=list(csv.DictReader((base/'schedule.csv').open()))
    seen=set()
    for row,mv in zip(plan,STEPS[run]):
        k=row['step']
        us=int(row['us_per_div'])
        assert int(row['set_mVpp'])==mv and row['hz']=='1000' and us in [250,500]
        if preview and not (base/f'{k}-1.png').exists(): continue
        one,two=json.loads((base/f'{k}.json').read_text())
        assert one['channel']==1 and two['channel']==2 and not two['outputOn'] and one['outputOn']==bool(mv)
        if mv:
            assert one['loadOhms']=='High Z' and one['offsetV']==0 and one['frequencyHz']==1000
            assert one['unit']=='VPP' and one['waveform']=='SIN' and abs(one['amplitude']*1000-mv)<0.5
        for ch in [1,2]:
            for i in [0,1,2]:
                raw=(base/f'{k}-ch{ch}-{i}.bin').read_bytes()
                assert len(raw)==15000 and min(raw)>0 and max(raw)<255
        files=sorted(base.glob(k+'-?.png'))
        if not preview: assert len(files)==(2 if not mv else 5 if mv in [200,350,358] else 3)
        for f in files:
            with Image.open(f) as image:
                im=np.asarray(image.convert('RGB'))
            digest=sha256(im[14:192,16:259].tobytes()).hexdigest()
            if digest in seen: continue
            seen.add(digest)
            width=7 if us==250 else 11
            mid=screen(im,div,us,width)
            variants=[mid]
            for alt in [width-2,width+4]:
                try: variants.append(screen(im,div,us,alt))
                except ValueError: pass
            if mv:
                assert abs(mid['fitted_Hz']-1000)<=16 and mid['residual_mV']<max(50,mid['Vrms']*100)
                mid['min_H_pct']=min(t['H2_10_pct'] for t in variants)
                mid['max_H_pct']=max(t['H2_10_pct'] for t in variants)
                mid['width_delta_mV']=max(abs(t['Vrms']-mid['Vrms']) for t in variants)*1000
            else:
                for name in ['H2_10_pct','H2_5_pct','H2_pct','H3_pct','fitted_Hz']:del mid[name]
            yield dict(run=run,step=k,mVpp=mv,us=us,file=f.name,**mid)
    if not preview:
        for f in ['before.json']+(['after.json'] if run=='wide' else []):
            assert [d['outputOn'] for d in json.loads((base/f).read_text())]==[False,False]
        assert [d['outputOn'] for d in json.loads((base/'independent.jsonl').read_text())['reading']]==[False,False]


def summarize(frames,inputs):
    # Prefer the highest input sensitivity that includes the requested setting.
    volts={}
    for sub in ('target','range',''):
        for r in csv.DictReader((inputs/sub/'levels.csv').open()):
            if not int(r['set_mVpp']) or r['us_per_div']!='250': continue
            volts.setdefault(int(r['set_mVpp']),(float(r['lcd_mVrms']),sub+'/'+r['step']))
    table=[]
    for name,k in dict.fromkeys((f['run'],f['step']) for f in frames):
        batch=[f for f in frames if (f['run'],f['step'])==(name,k)]
        row=batch[0]
        mv=row['mVpp']
        out={field:row[field] for field in ['run','step','mVpp','us','file']}
        out.update(n=len(batch),lo_Vpp=min(f['Vpp'] for f in batch),hi_Vpp=max(f['Vpp'] for f in batch))
        for field in ['Vpp','Vrms','residual_mV','harmonics_mV']:
            out[field]=median(f[field] for f in batch)
        if mv:
            level,source=volts[mv]
            out.update(input_mVrms=level,input_step=source,gain=1000*out['Vrms']/level,
                H2_10_pct=median(f['H2_10_pct'] for f in batch),H2_5_pct=median(f['H2_5_pct'] for f in batch),
                min_H_pct=min(f['min_H_pct'] for f in batch),max_H_pct=max(f['max_H_pct'] for f in batch))
        table.append(out)
    ref=next((r['gain'] for r in table if r['run']=='wide' and r['step']=='03'),None)
    for i in table:
        if ref and 'gain' in i:i['relative_dB']=20*np.log10(i['gain']/ref)
    return table


def main(base,inputs,preview):
    frames=[r for run in STEPS for r in points(base,run,preview)]
    table=summarize(frames,inputs)
    for i in table:
        print(i['run'],i['step'],i['mVpp'],i['n'],' '.join('%.4f'%i.get(t,0) for t in
              ['Vpp','Vrms','gain','relative_dB','H2_10_pct','min_H_pct','max_H_pct','residual_mV']))
    if not preview:
        assert len(table)==24 and all(i['n']>=2 for i in table if i['mVpp'])
        save_table(base/'frames.csv',frames)
        save_table(base/'results.csv',table)


if __name__=='__main__': main(Path(sys.argv[1]),Path(sys.argv[2]),'--preview' in sys.argv)

