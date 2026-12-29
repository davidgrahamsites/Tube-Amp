"""Evaluate normal-drive detector openings with an extra 1 ms of reference coverage."""
from math import sqrt
from divider import ph,np,ARCHIVE
import observe as o
import floor

def forward(grid,stim,ref):
    source=ph.read(ARCHIVE/'opening-train-132-400-256.json')
    channels=[]
    n=o.N
    first=3*n
    for ix,(t,v,r)in enumerate(ph.s.adc_samples(grid,stim,ref)):
        assert len(t)==9*n+32
        err,masks,*_=list(ph.masks(r))[-1]
        assert err==.01
        for y,mask in enumerate(masks):channels.append((ix,y,v,mask))
    assert len(channels)==4
    out={}
    for key in ph.LABELS:
        gain=source['options'][key]['gain']
        paths=[]
        for row in channels:
            q=floor.channel(row,gain)
            seed=sqrt(float(q[first-n:first].mean()))+ph.b.SPREAD
            state=ph.monitor.state(q[first:],o.RATE,seed**2)
            actual=[seed]+np.sqrt(state[n-1::n]).tolist()
            assert len(actual)==7
            win=round(o.RATE/60)
            fast=ph.s.rolling(q,win)[first-win+1:]
            # 7 separate hundred-millisecond records, including the initial window.
            blocks=q[2*n:9*n].reshape(7,n)
            bound=floor.section(blocks,seed,60,400)
            assert max(actual)<=bound['open_A']+1.e-10
            paths.append(dict(phase=row[0],half=row[1],direct_A=actual,open_A=bound['open_A'],
                  slow_A=max(sqrt(float(state.max())),bound['slow_A']),
                  fast_A=max(sqrt(float(fast.max())),bound['fast_A']),
                  fixed_A=bound['fixed_A'],worst_record=bound['worst_record']))
        peaks={k:max(r[k]for r in paths)for k in o.LIMITS}
        out[key]=dict(gain=gain,actual_A=list(map(max,zip(*(r['direct_A']for r in paths),strict=True))),
           bounds=peaks,flags=o.flags(peaks),paths=paths)
    return out
