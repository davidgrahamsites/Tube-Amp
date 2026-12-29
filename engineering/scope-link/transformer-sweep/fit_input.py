"""Input sweep. Read yellow LCD pixels from each unscaled Siglent display."""
import csv
import json
import math
from pathlib import Path
from hashlib import sha256
import statistics as st
import sys
import numpy as np
from PIL import Image

# SDS1062CM English 100mV/div footer. The screen includes the 10x probe factor.
GLYPH=[66,127,64,0,62,81,73,69,62,0,62,81,73,69,62,0,124,4,124,4,120,0,31,32,64,32,31]
STEP_V=0.1/25


def estimate(pic,hz,us,width=7,*,step_v=STEP_V,glyph=GLYPH):
    rgb=np.asarray(pic.convert('RGB'))
    assert rgb.shape==(234,320,3)
    r,g,b=rgb.transpose((2,0,1))
    yellow=(r>160)&(g>150)&(b<94)
    if list((1<<np.arange(7)) @ yellow[217:224,30:57])!=glyph:
        raise ValueError('Check the CH1 scale.')
    gray=np.all(rgb==111,axis=2)
    if (gray[39:190:25,20:259:5].sum(axis=1)>27).sum()<6:
        raise ValueError('Grid check failed.')
    x0=np.arange(16,259)
    roi=yellow[16:192,16:259]
    hits=int(np.count_nonzero(roi[:2].any(axis=0)))
    n=roi.sum(axis=0)
    top=np.argmax(roi,axis=0)
    bottom=len(roi)-1-np.argmax(roi[::-1],axis=0)
    use=(n>0)&(bottom-top<width)
    x=x0[use]-137.0
    y=-step_v*(top[use]+bottom[use])*0.5
    if len(x)<72: raise ValueError('Too few visible columns.')
    omega=2*np.pi*hz*us/25e6

    def fit(factor,keep):
        a=x*omega*factor
        basis=np.column_stack((np.ones_like(x),np.sin(a),np.cos(a)))
        coef=np.linalg.lstsq(basis[keep],y[keep],rcond=None)[0]
        err=y-basis@coef
        return 2*np.hypot(*coef[1:]),err,np.sqrt(np.mean(err[keep]**2))

    keep=np.ones(len(x),dtype=bool)
    raw=fit(1,keep)[0]
    for _ in range(3):
        peak,err,rms=fit(1,keep)
        center=np.median(err[keep])
        mad=np.median(abs(err[keep]-center))
        keep=abs(err-center)<max(2.2*step_v,5.5*mad)
    v,err,res=fit(1,keep)
    freq=np.arange(0.94,1.061,0.002)
    best=freq[np.argmin([fit(f,keep)[2] for f in freq])]
    phase=np.mod(x[keep]*omega/(2*np.pi),1)
    coverage=np.histogram(phase,np.linspace(0,1,13))[0]
    if keep.sum()<70 or (coverage>=2).sum()<11: status='coverage'
    elif abs(best-1)>.0221: status='frequency'
    elif res>max(0.004,0.10*v) or v<0.012: status='signal'
    else: status='ok'
    return dict(vpp=v,rms=v/math.sqrt(8),residual_mV=res*1000,columns=int(keep.sum()),
                peak_pixels=v/step_v,raw_vpp=raw,fit_rate_hz=best*hz,edge_columns=hits,flag=status)


def read_frames(base):
    rows=[]
    hashes=set()
    for step in csv.DictReader((base/'schedule.csv').open()):
        code=step['step']
        gen=base/(code+'.json')
        if not gen.exists():continue
        hz=float(step['hz'])
        us=int(step['us_per_div'])
        assert json.loads(gen.read_text())==[dict(outputOn=True,channel=1,frequencyHz=hz,
            unit='VPP',waveform='SIN',amplitude=0.2,offsetV=0,loadOhms='High Z')]
        for p in sorted(base.glob(code+'-?.png')):
            with Image.open(p) as im:
                digest=sha256(im.convert('RGB').tobytes()).hexdigest()
                try:
                    values=estimate(im,hz,us)
                    for width in [5,10]:
                        try: values['vpp_w'+str(width)]=estimate(im,hz,us,width)['vpp']
                        except ValueError: pass
                except ValueError as exc:
                    values={'flag':str(exc)}
            rows.append(dict(**step,file=p.name,duplicate=digest in hashes,**values))
            hashes.add(digest)
    return rows


def pair(frames,out_levels):
    results=[]
    for row in csv.DictReader(out_levels.open()):
        key=row['step']
        pick=[r for r in frames if r['step']==key and not r['duplicate'] and r['flag']=='ok']
        if not pick: continue
        assert all(float(r['hz'])==float(row['hz']) and r['us_per_div']==row['us_per_div'] for r in pick)
        v=[r['vpp'] for r in pick]
        vin=st.mean(v)
        vout=float(row['vpp'])
        gain=vout/vin
        results.append(dict(step=key,hz=float(row['hz']),input_Vpp=vin,output_Vpp=vout,
            gain=gain,gain_dB=20*math.log10(gain),input_count=len(pick),output_count=int(row['distinct_used']),
            input_spread_pct=(max(v)-min(v))/vin*100 if len(v)>1 else None,
            input_frame=pick[0]['file'],output_frame=row['files'].split()[0]))
    ref=next((r['gain'] for r in results if r['step']=='19'),None)
    for row in results:
        row['relative_dB']=20*math.log10(row['gain']/ref) if ref else None
    return results


def save_table(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        w.writeheader()
        w.writerows(rows)


if __name__=='__main__':
    base,outfile,save=map(Path,sys.argv[1:])
    rows=read_frames(base)
    results=pair(rows,outfile)
    for d in results:
        print(d['step'],'%g Hz  %.2f mVpp    %.3f x   %d distinct'%(d['hz'],1000*d['input_Vpp'],d['gain'],d['input_count']))
    print('Flagged',[(r['file'],r['flag']) for r in rows if r['flag']!='ok'])
    save_table(save/'input-screen-fits.csv',rows)
    save_table(save/'paired-levels.csv',results)

