"""Find compensation candidates with the smallest change to the 8 ohm response. Validate separately."""
from pathlib import Path
import sys
from itertools import product
import json
import numpy as np
import response as r

# Actual frequencies are taken from the AC grid. Include the 27 kHz region.
HZ=(1000,1800,3000,4000,5000,6500,8000,10000,12000,15000,18000,20000,23000,25000,26000,26500,27120,27500,28000,30000,34000,40000,50000,70000,100000)


def view(folder,line):
    ports=[]
    cases=[]
    for case,d,f,h in r.circuits(folder,line):
        idx=[np.argmin(abs(f-x)) for x in HZ]
        cases.append(case)
        ports.append(h[:,:,idx])
    return np.array(f[idx]),np.stack(ports,axis=2),cases


def first(z,col,row,dy):
    return z+(z[:,col:col+1]*(-dy/(1+dy*z[row,col])))*z[row:row+1]


def screen(folder,line):
    f,z,cases=view(folder,line)
    approved=np.array([c['tap']==8 and c['load']=='rated' for c in cases])
    current=np.array([max(1,25000*(1-c['presence'])) for c in cases])[:,None]
    j=2j*np.pi*f
    # Limit the matrix to the output row and the three modified ports.
    q=z[[0,2,3,4,1]][:,[0,5,6,7,4]]
    result=[]
    for stop in (0,1000,2200,4700,6800,10000):
        sense=first(q,4,4,1/(current+stop)-1/current)[:4,:4]
        for snub in (None,(4.7,330),(6.8,1000),(3.3,1800)):
            w=sense if not snub else first(sense,3,3,1/(snub[0]+1/(j*snub[1]*1.e-9)))
            for pi in (47,82,100,150,220,330,470,680):
                m=first(w[:3,:3],1,1,j*(pi-47)*1.e-12)
                cap=np.array([0,10,12,18,22,33,47,68,82,100,120,150,180,220,270,330,390,470,560,680,820,1000])[:,None,None]
                y=j*cap*1.e-12
                out=m[0,0]-m[0,2]*m[2,0]*y/(1+m[2,2]*y)
                relative=20*np.log10(abs(out/out[:,:,0:1]))
                for fb,db in zip(cap[:,0,0],relative):
                    pos=np.unravel_index(db.argmax(),db.shape)
                    result.append(dict(pi=pi,fb=int(fb),stop=stop,snub=snub,high=float(db.max()),which=cases[pos[0]],at=float(f[pos[1]]),
                        min5=float(db[approved,4].min()),min10=float(db[approved,7].min()),min20=float(db[approved,11].min()),
                        hits=int((db.max(1)<=3.).sum()),over20=float(db[:,11].max()),over10=float(db[:,7].max())))
    target=folder/f'grid-{line}.json'
    target.write_text(json.dumps(result,allow_nan=False))
    for damp in (False,True):
        for stop in (False,True):
            a=[x for x in result if bool(x['snub'])==damp and bool(x['stop'])==stop]
            for key in (lambda x:x['high'],lambda x:30*max(0,x['high']-2.7)-x['min10']):
                t=min(a,key=key)
                print(t['pi'],t['fb'],t['stop'],t['snub'],*[round(t[n],2) for n in ('high','at','min5','min10','min20')],t['hits'])


if __name__=='__main__': screen(Path(sys.argv[1]),sys.argv[2])
