"""Compare output networks. Report the full loop and both references at every setting."""
from itertools import product
from pathlib import Path
import sys
import json
import numpy as np
import lead
from lead import r

# C22 (pF), R31 parallel capacitance (pF), series resistor on RV9 (ohms),
# series RC resistance (ohms), capacitor (nF) and RV9 scale.
NOMINAL={
 'as_drawn':(47,0,0,0,0,1),
 'prior_pilot':(100,12,0,0,0,1),
 'A':(270,18,10000,5.6,2200,1),
 'B':(270,22,10000,5.6,2200,1)
}


def corners(q):
    pi,fb,stop,rd,cd,_=q
    return product((pi*.95,pi*1.05+3),(fb-1,fb+3),(stop*.98,stop*1.02),
        (.9*rd,1.1*rd),(.9*cd,1.1*cd),(.8,1.2))


def modify(h,j,v,c):
    pi,fb,stop,rd,cd,trim=c
    old=max(1,25000*(1-v))
    new=max(1,25000*(1-v)*trim)+stop
    if old!=new:h=r.pr.change(h,1,1/new-1/old)
    return r.pr.components(h,j,pi,fb,(rd,cd) if cd else None)


def point(h,j,v,c,f):
    current=modify(h,j,v,c)
    T,out,fx=r.pr.read(current)
    k=r.metric(f,T,out,fx)
    # This finite positive-frequency test does not count unstable open-loop poles.
    dist=abs(1+T)
    idx=int(np.argmin(dist))
    k['d_min']=float(dist[idx])
    k['d_Hz']=float(f[idx])
    k['negative_danger_hits']=int(np.count_nonzero((T[:-1].real<-1)&(T[1:].real<-1)&(T[:-1].imag*T[1:].imag<0)))
    return k


def run(folder,line,selection,include_corners=True,ppd=120):
    groups={k:[q]+(list(corners(q)) if include_corners and q[4] else []) for k,q in selection.items()}
    counts={k:[[] for q in group] for k,group in groups.items()}
    for ix,(cfg,d,f,h) in enumerate(r.circuits(folder,line,ppd=ppd)):
        j=2j*np.pi*f
        v=cfg['presence']
        for name,changes in groups.items():
            for i,c in enumerate(changes):
                counts[name][i].append(dict(**cfg,**point(h,j,v,c,f)))
        if ix%18==0:print('checked',line,ix,flush=True)
    results={}
    for key,changes in groups.items():
        answer=[]
        for q,rows in zip(changes,counts[key]):
            assert len(rows)==162
            rated=[x for x in rows if x['tap']==8 and x['load']=='rated']
            fresh=r.summary(rows)
            answer.append(dict(config=q,score=fresh,
                 minimum_distance=min(z['d_min'] for z in rows),
                 crossings=sum(z['negative_danger_hits'] for z in rows),
                 rated_minimum=[min(z['points_dB'][k] for z in rated) for k in (3,4,5)]))
        results[key]=dict(samples=counts[key][0],summary=answer)
        print(key,'nominal',answer[0]['score'],flush=True)
        print('total',len(changes)*162,sum(a['score']['passed'] for a in answer),
            max(a['score']['peak'] for a in answer),min(a['minimum_distance'] for a in answer),flush=True)
    return results


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for line in sys.argv[2:]:
        out=run(folder,line,NOMINAL)
        (folder/('corners-'+line+'.json')).write_text(json.dumps(out,allow_nan=False,separators=(',',':')))
