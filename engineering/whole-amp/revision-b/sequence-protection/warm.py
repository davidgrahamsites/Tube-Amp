"""Build one isolated copy of the warm input deck and retain only sampled data."""
from pathlib import Path
import os
import sys
import json
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE/'power'))
import winding_capture as wc
import shunt_phase as ph

p=ph.d.single.p
assert p.rated.TONE==1000 and ph.K==9600
NODES=('htct','heater','speaker','envelope')

def case(root,line,ms,steps,attack,recovery):
    assert line in (132,220,242) and ms in (400,800,4000)
    assert 50<=recovery<=100<=attack<=200
    deck,meta=wc.fixture(root,line,steps)
    old=p.rated.one_line(deck,'Vdrive_env ')
    assert old=='Vdrive_env envelope 0 PWL(0 0 .1 0 .104 1 .3 1 .30004 2.0 .4 2.0 .40004 1 .7 1 .70004 2 .8 2 .80004 1)'
    amp=p.rated.one_line(deck,'Bsource PICKUP 0 V=')
    assert amp.endswith('*V(envelope)*sin(6283.185307179586*time)') and 'RLOAD SPEAKER 0 8.0' in deck
    end=.3+3*ms/1000
    schedule=[.300+i*ms/1000 for i in range(3)]
    sequence=old.split(' .3 1')[0]
    for i,t in enumerate(schedule):
        if (attack,recovery)==(200,100) and i==0:
            sequence=old.split(' .7 1')[0]
        else:
            sequence+=f' {t:.5f} 1 {t+.00004:.5f} {attack/100:g} {t+.1:.5f} {attack/100:g} {t+.10004:.5f} {recovery/100:g}'
            if recovery!=100:
                sequence+=f' {t+.2:.5f} {recovery/100:g} {t+.20004:.5f} 1'
        if i==1:
            paired=p.fixture_hash(p.parallel.change(deck,old,sequence+')'))
    new=sequence+')'
    trial=p.parallel.change(deck,old,new)
    assert trial.replace(new,old)==deck
    return trial,dict(base=meta,paired=paired,fixture=p.fixture_hash(trial),command=new,attack=attack,
       recovery=recovery,period_ms=ms,source_Vpk=float(amp.split('V=')[1].split('*')[0]),end_s=end,
       schedule_s=schedule,load_ohm=8,hardware_verified=False,release=False,operation_authorized=False)

def output(t,v,start):
    a,b=round(start,4),round(start+.1,4)
    i,j=np.searchsorted(t,a,side='right'),np.searchsorted(t,b,side='left')
    x=np.r_[a,t[i:j],b]
    y=np.r_[np.interp(a,t,v),v[i:j],np.interp(b,t,v)]
    left,right=y[:-1],y[1:]
    dt=np.diff(x)/.1
    dc=np.sum(dt*(left+right)*.5)
    ac=(np.sum(dt*(left**2+left*right+right**2)/3)-dc**2)/8
    # 100 cycles. Compare two sampling grids on the same linear interpolant.
    def harmonic(points):
        s=np.interp(a+np.arange(points*100)/(1000*points),x,y)
        return np.abs(np.fft.rfft(s)[100:1001:100])**2*2/(8*len(s)**2)
    h=harmonic(512)
    err=abs(h[0]-harmonic(256)[0])
    assert h[0]>5 and abs(err)<.01 and ac>=h[0]-.01
    return dict(start_s=a,ac_W=float(ac),fundamental_W=float(h[0]),grid_delta_W=float(err),
                THD2_10_percent=float(100*(sum(h[1:])/h[0])**.5))

def name(line,ms,steps,attack,recovery):
    return f'{line}-{ms}-{steps}-{attack}-{recovery}'

def solve(root,line,ms,steps,attack,recovery):
    trial,meta=case(root,line,ms,steps,attack,recovery)
    stem=name(line,ms,steps,attack,recovery)
    print('warm.py start',stem,meta['fixture'],flush=True)
    end,schedule=meta['end_s'],meta['schedule_s']
    t,w=p.rated.run_transient(trial,NODES,end,steps,end)
    assert t[0]<1.e-6 and abs(t[-1]-end)<1.e-9 and np.all(np.diff(t)>0)
    assert np.max(np.diff(t))<=1.0001/(1000*steps) and all(np.isfinite(v).all() for v in w.values())
    for a in schedule:
        assert np.allclose(np.interp([a-.001,a+.05,a+.15,a+.25],t,w['envelope']),[1,attack/100,recovery/100,1])
    meta.update(accepted=len(t),pre=output(t,w['speaker'],.2),events=[dict(
         attack=output(t,w['speaker'],a),recovery=output(t,w['speaker'],a+.1),
         tail=output(t,w['speaker'],a+ms/1000-.1))for a in schedule])
    grid=np.arange(round(end/ph.s.STEP)+1)*ph.s.STEP
    result=dict(grid=grid,stim=np.interp(grid,t,w['htct']),ref=np.interp(grid,t,w['heater']/12))
    meta['source_hash']=ph.sha(Path(__file__))
    print('warm.py finish',stem,len(t),[round(e['attack']['fundamental_W'],4)for e in meta['events']],flush=True)
    np.savez_compressed(HERE/'evidence'/('.sample-'+stem+'.npz'),meta=json.dumps(meta),**result)

if __name__=='__main__':
    for arg in sys.argv[2:]:
        solve(Path(sys.argv[1]),*map(int,arg.split(':')))
