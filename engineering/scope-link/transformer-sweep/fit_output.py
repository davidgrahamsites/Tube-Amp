"""Read paired Siglent SDS1062CM displays, one instant per screen column."""
import csv
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from measure_screen import check_axes, midpoint, measure_screen, XS


def fit_pair(file, hz, us):
    """Estimate the differential fundamental before testing common-mode pickup."""
    with Image.open(file) as im:
        rgb=np.asarray(im.convert('RGB'))
    assert rgb.shape == (234,320,3)
    r,g,b=rgb.transpose(2,0,1)
    masks=((r>160)&(g>150)&(b<94), (r<94)&(g>149)&(b>155))
    check_axes(rgb,masks)
    period=25e6/(hz*us)
    om=2*np.pi/period
    traces=[midpoint(m,max(9,int(np.ceil(90*om))+3)) for m in masks]
    valid=traces[0][1]&traces[1][1]
    x=XS[valid].astype(float)-137
    if len(x)<120 or np.ptp(x)<190:
        raise ValueError('insufficient paired samples')
    channels=-np.column_stack([t[0][valid] for t in traces])*0.020
    d=channels[:,0]-channels[:,1]
    # Both reference markers contribute a constant to d. Fit the constant separately.
    def solve(angle,keep):
        basis=np.column_stack((np.ones_like(x),np.sin(x*angle),np.cos(x*angle)))
        c=np.linalg.lstsq(basis[keep],d[keep],rcond=None)[0]
        err=d-basis@c
        return c,err,np.sqrt(np.mean(err[keep]**2))
    allcols=np.ones_like(x,dtype=bool)
    c0,e0,rawres=solve(om,allcols)
    keep=abs(e0-np.median(e0))<=max(0.07,6*np.median(abs(e0-np.median(e0))))
    c,e,res=solve(om,keep)
    peak=np.hypot(c[1],c[2])
    # A new display at an old frequency must not be mistaken for attenuation.
    trial=np.arange(0.92,1.0801,0.002)
    best=trial[np.argmin([solve(om*k,keep)[2] for k in trial])]
    coverage=np.histogram((x[keep]/period)%1,np.linspace(0,1,13))[0]
    if keep.sum()<max(120,0.9*len(x)) or (coverage>=3).sum()<11: flag='trace coverage'
    elif peak<0.04 or res>max(0.04,0.12*peak): flag='residual'
    elif abs(best-1)>0.0161: flag='period'
    else: flag='ok'
    # Common residual after separate sine fits helps detect shared pickup.
    X=np.column_stack((np.ones_like(x),np.sin(x*om),np.cos(x*om)))
    coef=np.linalg.lstsq(X[keep],channels[keep],rcond=None)[0]
    errs=channels[keep]-X[keep]@coef
    common=np.sqrt(np.mean(np.mean(errs,axis=1)**2))
    return dict(vpp=2*peak,rms=peak/np.sqrt(2),residual_rms=res,common_rms=common,
                period_fit_hz=best*hz,cols=int(keep.sum()),available=len(x),
                all_vpp=2*np.hypot(c0[1],c0[2]),flag=flag)


def analyze(base):
    rows=[]
    for step in csv.DictReader((base/'schedule.csv').open()):
        key=step['step']
        hz=float(step['hz'])
        us=int(step['us_per_div'])
        if not (base/(key+'.json')).exists(): continue
        gen=json.loads((base/(key+'.json')).read_text())[0]
        assert gen==dict(channel=1,frequencyHz=hz,amplitude=0.2,loadOhms='High Z',offsetV=0,unit='VPP',outputOn=True,waveform='SIN')
        for frame in sorted(base.glob(key+'-?.png')):
            try:
                m=fit_pair(frame,hz,us)
            except ValueError as exc:
                m=dict(flag=str(exc))
            alt=measure_screen(frame,hz,us)
            rows.append(dict(**step,file=frame.name,**m,channel_check=alt['vpp'],channel_note=alt['reason']))
    return rows


if __name__=='__main__':
    base=Path(sys.argv[1])
    rows=analyze(base)
    if len(sys.argv)>2 and rows:
        with open(sys.argv[2],'w') as out:
            w=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
            w.writeheader()
            w.writerows(rows)
    for key in dict.fromkeys(r["step"] for r in rows):
        points=[r for r in rows if r['step']==key]
        print(key,points[0]['hz'],'Hz',', '.join(("%.3f"%r['vpp'] if 'vpp' in r else '?')+' '+r['flag'] for r in points),'resid/common mV',round(1000*points[0].get('residual_rms',0),1),round(1000*points[0].get('common_rms',0),1))

