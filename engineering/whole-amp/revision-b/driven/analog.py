"""Capture the upstream analog command on the independent ideal rails for a continuous PWM run."""
from pathlib import Path
import json,sys
import numpy as np
import fitted as fit
from fitted import h,read,sha

CODES={**fit.STAMP,Path(__file__).name:sha(Path(__file__))}
HZ=h.HZ


def isolate(deck):
    # There is no signal path back from the two ideal dependent voltage sources.
    lines=deck.splitlines()
    def take(prefix):
        idx,=[i for i,l in enumerate(lines)if l.startswith(prefix)]
        return idx
    start=take('* END MODEL PA340')+1
    stop=take('Rbridgep ')
    branch=[l for l in lines[start:stop] if not l.startswith(('RBLEED port ','VMON port '))]
    assert not any(k in ' '.join(branch).lower().split() for k in ('port','driver8','fx_return','fp','fn'))
    assert all(any(l.startswith(k+' ')for l in branch)for k in ['RLOW1','RLOW2','VLV','VNEG','Veqsense','Bsrcp','Bsrcn','Bpedal'])
    assert len([l for l in branch if l.startswith('.include ')])==2
    return '\n'.join(['T05 isolated drive with ideal rails',lines[take('.options method=gear ')],*branch,'.end',''])


def capture(deck,n,count):
    sp=h.SP
    dt=1/HZ/n
    stop=count/HZ
    sp.load(deck)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save v(signal) v(srcp) v(srcn)')
        sp.cmd(f'tran {dt:.12g} {stop:.12g} 0 {dt:.12g}')
        t=np.array(sp.vector('time'))
        assert abs(t[-1]-stop)<1.e-10 and np.min(np.diff(t))>0 and np.max(np.diff(t))<=dt*1.0001
        v=np.array(sp.vector('v(srcp)'))-np.array(sp.vector('v(srcn)'))
        y=np.array(sp.vector('v(signal)'))
        assert v.shape==y.shape==t.shape and np.max(np.abs(v))<15
        return t,v,y
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def name(work,key,n,count):return fit.address(work,f'analog-{key}-{n}-{count}')


def read_source(work,key,n,count):
    path=name(work,key,n,count)
    row=read(path.with_suffix('.json'))
    source=path.with_suffix('.npz')
    assert row['code']==CODES and row['trace']==sha(source)
    assert row['steps']==n and row['cycles']==count and row['key']==key
    assert not row['release'] and not row['hardware_verified']
    with np.load(source,allow_pickle=False)as z:return row,z['t'],z['command']


def simulate(work,ix,n,count,verify):
    assert n in (600,1200,2400) and count in (18,180,360,720,1440)
    key=fit.NAMES[ix]
    meta,d,t,w=fit.load(fit.address(work,key))
    case=isolate(d)
    path=name(work,key,n,count)
    dest=path.with_suffix('.json')
    print('analog.py start',key,n,count,h.rm.fixture_hash(case)[:12],flush=True)
    if not verify and not dest.exists():
        time,v,signal=capture(case,n,count)
        gain=float(next(l for l in d.splitlines()if l.startswith('Bsrcp ')).split('7.5+(')[1].split(')*v(signal)')[0])*2
        assert np.max(np.abs(v-gain*signal))<1.e-6
        x=np.linspace(0,t[-1],43201)
        reference=w['srcp']-w['srcn']
        delta=np.interp(x,time,v)-np.interp(x,t,reference)
        first=max(abs(delta))
        late=max(abs(delta[x>13/HZ]))
        sample=path.with_suffix('.npz')
        np.savez(sample,t=time,command=v)
        info=dict(key=key,code=CODES,steps=n,cycles=count,trace=sha(sample),fixture=meta['fixture'],
                  script=h.rm.fixture_hash(case),raw=meta['trace'],initial_abs_V=float(first),tail_abs_V=float(late),
                  hardware_verified=False,release=False)
        dest.write_text(json.dumps(info,indent=1,allow_nan=False)+'\n')
    doc,ts,ys=read_source(work,key,n,count)
    assert doc['script']==h.rm.fixture_hash(case) and doc['fixture']==meta['fixture'] and doc['raw']==meta['trace']
    assert ts[0]==0 and abs(ts[-1]-count/HZ)<1.e-10
    print('analog.py done',key,n,count,len(ts),doc['initial_abs_V'],doc['tail_abs_V'],max(abs(ys)),flush=True)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        if arg!='--check':simulate(Path(sys.argv[1]),*map(int,arg.split(':')),'--check'in sys.argv)
