"""Screen displacement at the driver terminals. Keep the resistor rating independent.
Compare voltage at equal LOW drive. No claim of actual movement outside the linear region.
"""
from itertools import product
import sys
from pathlib import Path
import json
from hashlib import sha256
import numpy as np

import cajun_direct as check
from cajun_direct import direct,fit,ca,sf,pr

BL=11.8
LIMIT_MM=.48
FREQ=[20.60,27.50,30.87,36.71,41.20,43.65,46.25,61.74,73.42,82.41,84.,94.,
      98.,110.,146.83,196.,246.94,329.63,343.,392.,440.,523.,659.,1000.,1319.,
      2000.,3200.,4000.,5000.,10000.,20000.]
TRIAL=(270.,22.,12000.,1.,4.7,2200.,18.)


def scale(freq,m):
    j=2j*np.pi*freq
    z=fit.impedance(j,m)
    zm=1./(1./fit.RM+1./(j*fit.LM)+j*fit.CM)
    # z and zm are in ohms. The real part of 1/Z gives real input power per squared volt.
    x=1e3*2**.5*abs(zm/z)/(abs(j)*BL)
    v=LIMIT_MM/x
    return dict(frequency_Hz=freq,magnitude_ohm=float(abs(z)),angle_deg=float(np.angle(z,deg=True)),
        real_W_per_V2=float((1./z).real),linear_mm_per_Vrms=float(x),
        at_xmax_Vrms=float(v),linear_W_at_xmax=float(v**2*(1./z).real))


def samples(f,y):
    # Interpolate amplitude in dB on log frequency. Keep the original data for the peak scan.
    return 20*np.interp(np.log(FREQ),np.log(f),np.log10(np.maximum(1.e-30,abs(y))))


def one(root,line,cap,pos,tag,ppd):
    load=check.MODELS.get(tag)
    params=sf.front(100000,47000,100.)
    q=dict(line_V=float(line),tap=8,pF=cap,presence=pos,load='rated',theta=TRIAL)
    deck,rx=direct.physical(root,line,params,q)
    if load:deck=check.speaker(deck,load,2.)
    key=dict(deck=sf.p.fixture_hash(deck),rx=sf.p.fixture_hash(rx),PPD=ppd,source=ca.digest(Path(__file__)),
        line=line,cap=cap,presence=pos,model=tag,aux=ca.digest(Path(check.__file__)))
    path=root/('cajun-note-'+sha256(json.dumps(key).encode()).hexdigest()[:20]+'.json')
    if path.exists() and (row:=json.loads(path.read_text()))['key']==key:return row
    f,raw,delta,bridge=direct.direct(root,deck,rx,params['R31_ohm'],ppd)
    x=samples(f,raw[1])
    rel=x-x[FREQ.index(1000.)]
    half=samples(f[::2],raw[1][::2])
    data=dict(key=key,gain_dB=x.tolist(),relative_dB=rel.tolist(),delta_DC_V=delta,
        interpolation_change_dB=float(max(abs(x-half))),loop=sf.test(TRIAL,raw,f))
    if load:
        data['at_xmax_low_mVrms']=[1000.*scale(h,load)['at_xmax_Vrms']/10**(g/20.) for h,g in zip(FREQ,x)]
    path.write_text(json.dumps(data,allow_nan=False))
    return data


def run(root):
    rows=[]
    for line in ('220','108','198','132','242','120','235.4'):
        for p,pos,tag in product((25,50,75,250,275,300),sf.r.KNOBS,('rated',*check.MODELS)):
            row=one(root,line,p,pos,tag,480)
            rows.append(row)
            if len(rows)%12==0:
                print(line,len(rows),max(z['interpolation_change_dB'] for z in rows),row['relative_dB'][9],flush=True)
    i=FREQ.index(82.41)
    selected=[]
    for tag in ('rated',*check.MODELS):
        subset=[r for r in rows if r['key']['model']==tag]
        for r in [min(subset,key=lambda z:z['relative_dB'][i]),max(subset,key=lambda z:z['relative_dB'][i])]:
            k=r['key']
            fine=one(root,k['line'],k['cap'],k['presence'],tag,960)
            shift=float(max(abs(a-b) for a,b in zip(fine['relative_dB'],r['relative_dB'])))
            selected.append(dict(max_shift_dB=shift,fine=fine))
    assert len(rows)==504 and len(selected)==8
    sources=ca.inputs()
    for f in (Path(__file__),Path(check.__file__)):sources[f.name]=ca.digest(f)
    doc=dict(hardware_verified=False,release=False,frequency_Hz=FREQ,knobs=TRIAL,Bl_Tm=BL,Xmax_mm=LIMIT_MM,
        scope='Direct AC solutions. Same LOW node input. Use fixed 4 ohm feedback and the 8 ohm load tap. Resistor only or selected speaker with 2 nF. Report displacement only as linear free-air sensitivity. Do not use the high-frequency lumped mechanical model to set operating levels.',
        models={n:[scale(h,m) for h in FREQ] for n,m in check.MODELS.items()},rows=rows,selected=selected,hashes=sources)
    (fit.E/'cajun-travel.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
