"""Resolve a dry-end error by recording the command decay longer and testing one-sided inputs."""
from pathlib import Path
from hashlib import sha256
import json
import platform
import sys
import numpy as np
from wet_pulse import SP,SAMPLE,KEY,START,RAMP,FLAT,pulse,prepared,read,E,sha

DT=2.e-7
TAIL=.005
AMP=.0001


def acquire(deck):
    SP.logs.clear()
    SP.load(deck)
    try:
        SP.cmd('save '+' '.join(KEY.values()))
        SP.cmd('optran 0 0 0 1u 300u 0')
        stop=START+TAIL
        SP.cmd(f'tran {DT} {stop} 0 {DT}')
        t=np.array(SP.vector('time'))
        assert t[-1]>=stop-1.e-10 and min(np.diff(t))>0
        cols=[np.array(SP.vector(KEY[n])) for n in SAMPLE]
        assert all(q.shape==t.shape and np.isfinite(q).all()for q in cols)
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')
    x=np.arange(-int(round(10.e-6/DT)),int(round(TAIL/DT))+1)*DT
    return x,np.array([np.interp(x+START,t,v)for v in cols])


def save(folder,dc,closed):
    src=E/'loss-wet.json'
    q,=[v for v in read(src)['rows']if v['command_V']==dc]
    base=prepared(q,closed)
    # Stay inside the 0 to 5 V command range. Keep an identical, undriven baseline.
    decks=[pulse(base,'command',v*AMP) for v in (0.,-1.,-.5)]
    arch=platform.machine()
    dest=folder/f'wet-decay-{arch}-{dc:g}-{int(closed)}.npz'
    stamp={p.name:sha(p) for p in (src,Path(__file__),Path(__file__).with_name('wet_pulse.py'),
                                  Path(__file__).with_name('wet_tone.py'))}
    if dest.exists():
        with np.load(dest)as r:assert json.loads(str(r['inputs']))==stamp
        return
    wave=[]
    for d in decks:
        t,y=acquire(d)
        assert abs(y[5,0])<1.e-9 and abs(y[0,0])<.006 and abs(y[-1,0]-dc)<1.e-8
        assert max(y[-1])<5.+1.e-12 and min(y[-1])>=dc-AMP-1.e-12
        wave.append(y)
    signal=np.maximum(0.,np.minimum(1.,np.minimum(t/RAMP,(2*RAMP+FLAT-t)/RAMP)))
    out=[]
    for scale,q in zip((1.,.5),wave[1:],strict=True):
        z=(wave[0]-q)/(scale*AMP)
        assert np.max(abs(z[-1]-signal))<1.e-5
        out.append(z[:6])
    temp=dest.with_suffix('.part.npz')
    np.savez_compressed(temp,response=np.array(out),dt=DT,source=signal,inputs=json.dumps(stamp),
        decks=[sha256(v.encode()).hexdigest()for v in decks],arch=arch,dc=dc,closed=closed)
    temp.replace(dest)
    print('wet_decay.py',arch,dc,closed,[float(np.max(abs(y[:4,-500:])))for y in out],flush=True)


if __name__=='__main__':
    for dc in (4.995,5.):
        for closed in (False,True):save(Path(sys.argv[1]),dc,closed)
