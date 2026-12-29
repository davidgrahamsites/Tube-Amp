"""Compare a lead network across R31 with a simple capacitor. Leave the 4 ohm tap fixed."""
from itertools import product
import sys
import json
from pathlib import Path
import numpy as np

import search_loop as grid
from search_loop import r


def branch(j,fb,lim):
    return 1./(lim+1./(j*fb*1.e-12)) if fb else 0.


def shape(h,j,v,pi,fb,lim,stop,snub):
    rp=max(1.,25000*(1-v))
    if stop:h=r.pr.change(h,1,1/(rp+stop)-1/rp)
    if fb:h=r.pr.change(h,3,branch(j,fb,lim))
    return r.pr.components(h,j,pi,0,snub)


def brief(folder,line):
    f,z,cases=grid.view(folder,line)
    ok=np.array([c['tap']==8 and c['load']=='rated' for c in cases])
    pot=np.array([max(1,25000*(1-c['presence'])) for c in cases])[:,None]
    j=2j*np.pi*f
    q=z[[0,2,3,4,1]][:,[0,5,6,7,4]]
    seq=[]
    caps=np.array([18,33,47,68,82,100,120,150,180,220,270,330,390,470,560,680,820,1000,1500,2200])[:,None,None]
    for stop in (2200,4700,6800,10000,15000):
        sense=grid.first(q,4,4,1/(pot+stop)-1/pot)[:4,:4]
        for snub in (None,(4.7,330),(4.7,820),(5.6,1500),(6.8,3300),(10,4700)):
            w=sense if not snub else grid.first(sense,3,3,1/(snub[0]+1/(j*snub[1]*1.e-9)))
            for pi in (47,82,100,150,220,330,470,680):
                m=grid.first(w[:3,:3],1,1,j*(pi-47)*1.e-12)
                for lim in (10000,22000,33000,47000,68000,100000,150000):
                    y=1./(lim+1./(j*caps*1.e-12))
                    out=m[0,0]-m[0,2]*m[2,0]*y/(1+m[2,2]*y)
                    db=20*np.log10(abs(out/out[:,:,0:1]))
                    vectors=[db.max((1,2)),db[:,ok,4].min(1),db[:,ok,7].min(1),db[:,ok,11].min(1)]
                    for cap,peak,m5,m10,m20 in zip(caps[:,0,0],*vectors):
                        seq.append([pi,int(cap),lim,stop,snub,*map(float,(peak,m5,m10,m20))])
    target=folder/f'lead-{line}.json'
    target.write_text(json.dumps(seq,allow_nan=False,separators=(',',':')))
    print('first pass',len(seq),flush=True)
    return seq


def validate(folder,line,items):
    a=list(r.circuits(folder,line))
    for cfg in items:
        rows=[]
        for setting,d,f,h in a:
            t=shape(h,2j*np.pi*f,setting['presence'],*cfg[:5])
            rows.append(dict(**setting,**r.metric(f,*r.pr.read(t))))
        yield dict(config=cfg,stats=r.summary(rows))


def sample(items,n=1):
    best=[]
    for sn in (False,True):
        for lim in (10000,22000,33000,47000,68000,100000,150000):
            q=[c for c in items if bool(c[4])==sn and c[2]==lim]
            for key in (lambda c:c[5],lambda c:20*max(0,c[5]-2.7)-c[7],lambda c:14*max(0,c[5]-2.7)-c[6]-.25*c[7]+c[3]*.00008):
                for z in sorted(q,key=key)[:n]:
                    if z not in best:best.append(z)
    return best


if __name__=='__main__':
    folder=Path(sys.argv[1])
    line=sys.argv[2]
    items=brief(folder,line)
    key=sample(items)
    result=[]
    for q in validate(folder,line,key):
        t=q['stats']
        print(*q['config'][:5],t['passed'],*[round(t[k],2) if t[k] is not None else None for k in ('peak','angle','margin','peak_from_return')],flush=True)
        result.append(q)
    (folder/f'lead-check-{line}.json').write_text(json.dumps(result))
