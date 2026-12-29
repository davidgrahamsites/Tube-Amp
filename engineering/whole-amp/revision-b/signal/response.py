"""Score passband rise and global feedback with unchanged definitions across all windings."""
import sys
import json
from pathlib import Path
from itertools import product
import numpy as np
import port_bank as b

pr=b.pr
p=b.p
POINTS=(20.,82.4,1000.,5000.,10000.,20000.,40000.,60000.)
KNOBS=(0.,.5,1.)


def metric(f,T,out,fx):
    # Match CB-370 interpolation. Add exact hits at grid points. Keep the actual maxima.
    assert np.isfinite(T).all() and np.isfinite(out).all()
    g=20*np.log10(np.maximum(abs(T),1.e-30))
    neg=np.flatnonzero((T[1:].imag*T[:-1].imag<0)&(T[:-1].real<0)&(T[1:].real<0))
    gm=[]
    for i in neg:
        u=-T[i].imag/(T[i+1].imag-T[i].imag)
        gm.append(float(-g[i]-u*(g[i+1]-g[i])))
    gm+=list(map(float,-g[(T.imag==0)&(T.real<0)]))
    pm=[]
    phi=np.angle(T,deg=True)
    for i in np.flatnonzero(g[1:]*g[:-1]<0):
        u=-g[i]/(g[i+1]-g[i])
        theta=phi[i]+u*((phi[i+1]-phi[i]+180)%360-180)
        pm.append(float(180-abs((theta+180)%360-180)))
    pm+=list(map(float,180-abs(phi[g==0])))
    angle=min(pm,default=None)
    margin=min(gm,default=None)
    ix=[int(np.argmin(abs(f-hz))) for hz in POINTS]
    gain=np.maximum(abs(out),1.e-30)
    response=20*np.log10(gain/gain[ix[2]])
    peak=np.flatnonzero((f>=1e3)&(f<=1e5))
    n=peak[np.argmax(response[peak])]
    local=20*np.log10(gain/np.maximum(abs(fx),1.e-30))
    top=float(max(local[peak])-local[ix[2]])
    q=bool((angle is None or angle>=45) and (margin is None or margin>=10) and response[n]<=3)
    return dict(pm_deg=angle,gm_dB=margin,peak_dB=float(response[n]),peak_Hz=float(f[n]),
        from_return_peak_dB=top,unity=len(pm),negative_real=len(gm),gain_V_V=float(gain[ix[2]]),
        points_dB=list(map(float,response[ix])),passed=q)


def circuits(folder,line,create=False,ppd=120):
    point=b.read(folder,line)
    source,copper=p.source(folder,point)
    for w,deck,err in p.options(source,copper,False):
        tap=w['tap']
        f,z,dc,diff=b.get(folder,deck,ppd,create=create)
        j=2j*np.pi*f
        for v in KNOBS:
            for l in p.loads(tap):
                config=dict(line_V=point['line_V'],tap=tap,pF=round(w['cap_pF']),presence=v,load=l)
                h=pr.load_ports(z,j,tap,v,l)
                yield config,deck,f,h


def solve(folder,line,cases):
    rows={k:[] for k in cases}
    for cfg,d,f,h in circuits(folder,line):
        j=2j*np.pi*f
        for label,(pi,fb,snubber) in cases.items():
            t=pr.components(h,j,pi,fb,snubber)
            r=metric(f,*pr.read(t))
            rows[label].append(dict(**cfg,**r))
    return rows


def summary(rows):
    def where(r):
        return [r[k] for k in ('line_V','tap','pF','presence','load')]
    worst=max(rows,key=lambda r:r['peak_dB'])
    weak=min((r for r in rows if r['pm_deg'] is not None),key=lambda r:r['pm_deg'],default=None)
    gm=min((r for r in rows if r['gm_dB'] is not None),key=lambda r:r['gm_dB'],default=None)
    return dict(cases=len(rows),passed=sum(r['passed'] for r in rows),
        peak=worst['peak_dB'],hz=worst['peak_Hz'],worst=where(worst),
        angle=weak['pm_deg'] if weak else None,angle_case=where(weak) if weak else None,
        margin=gm['gm_dB'] if gm else None,gain_case=where(gm) if gm else None,
        peak_from_return=max(r['from_return_peak_dB'] for r in rows),
        failures={k:sum(r[k] is not None and not test(r[k]) for r in rows)for k,test in
           {'peak_dB':lambda x:x<=3.,'pm_deg':lambda x:x>=45.,'gm_dB':lambda x:x>=10.}.items()})


if __name__=='__main__':
    folder=Path(sys.argv[1])
    tests={'native':(47,0,None),'CB-370':(100,12,None),'more':(220,22,None),
           'trim':(330,33,None),'heavy':(470,47,None),'snub':(100,12,(4.7,1000))}
    results=solve(folder,sys.argv[2],tests)
    for k,rows in results.items():
        print(k,summary(rows))
    (folder/f'rough-{sys.argv[2]}.json').write_text(json.dumps(results,allow_nan=False))
