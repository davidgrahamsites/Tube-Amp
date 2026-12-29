"""Vary the B1 parallel bank, C26, L1 and transformer scale separately."""
from itertools import product
from hashlib import sha256
import json, sys
from pathlib import Path
from check_contacts import make, e
import numpy as np

def cases():
    for line in (132,242,108,198):
        for c,film,l,deg in product((-1,1),(-1,1),(-1,1),(0,90)):
            yield (line,c,film,l,deg,1.02 if line in (132,242) else .98,'normal')

    # Supplement with deliberate failures. Keep simulating from fixed commands
    # for diagnostics even when permission should have been removed.
    for line,mode in product((132,242,108,198),('open','weld','early','one_short','half_a','half_b','missing','short','first_weld')):
        yield (line,-1,1,-1,90,1.02,mode)


def alter(net,key,value):
    old,=[s for s in net.splitlines() if s.startswith(key+' ')]
    return net.replace(old+'\n',old.rsplit(' ',1)[0]+' '+str(value)+'\n')

def tune(net,scale):
    for side in 'tab':
        for kind in 'EF':
            key=kind+side
            row,=[s for s in net.splitlines() if s.startswith(key+' ')]
            net=alter(net,key,float(row.split()[-1])*scale)
    return net


def build(args,closure=.406):
    line,c,film,l,phase,scale,fault=args
    net=make(line,-1,phase,True,fault if fault in ('open','weld','early') else 'working',closure=closure)
    for k in ('C29','C30'):
        net=alter(net,k,'67.2u' if c>0 else '44.8u')
    net=alter(net,'C26','55u' if film>0 else '45u')
    net=alter(net,'Lch',9.2 if l>0 else 6.8)
    net=tune(net,scale)
    if fault=='one_short':
        net=alter(net,'Rstartup',336.6)
    if fault=='short':
        net=alter(net,'Rstartup',.5)
    if fault=='missing':
        net=alter(net,'Rlead','1G')
    if fault in ('half_a','half_b'):
        k='D3' if fault=='half_a' else 'D5'
        key,=[line for line in net.splitlines() if line.startswith(k+' ')]
        net=net.replace(key,'Rfault '+' '.join(key.split()[1:3])+' 1G')
    if fault=='first_weld':
        net=net.replace('Sstage0 charge mid0 st0 0 bypass_model','Rweld charge mid0 .5')
        assert 'Rweld ' in net
    return net

def measure(t,ct,heater,drop,hz,start):
    sel=(t>=start-1/hz)&(t<start)
    i=-ct[sel]/.1
    v=drop[sel]
    h=heater[sel]
    pos=float(max(i[h>=0]))
    neg=float(max(i[h<0]))
    return dict(peak_A=max(pos,neg),small_half_A=min(pos,neg),
                peak_V=float(max(abs(v))),time_s=start,samples=int(sel.sum()))

def run(args,step=4e-5,closure=.406):
    line=args[0]
    net=build(args,closure)
    sp=e.simulate.sp
    sp.load(net)
    sp.cmd('save v(htct) v(main) v(heater) v(charge) v(junction) v(mid0) i(lch) v(screen)')
    stop=round(closure+.09,6)
    command=f'tran {step} {str(stop).lstrip(chr(48))} 0 {step} uic'
    sp.cmd(command)
    t=np.asarray(sp.vector('time'))
    assert abs(t[-1]-stop)<1e-12 and np.min(np.diff(t))>0
    def v(name):
        return np.asarray(sp.vector('v('+name+')'))
    hz=60 if line<150 else 50
    ct=v('htct')
    main=v('main')
    drop=v('charge')-main
    lead=v('junction')-main
    coil=np.asarray(sp.vector('i(lch)'))
    marks=[measure(t,ct,v('heater'),drop,hz,s) for s in [.08,round(closure-.006,6),round(closure+.054,6)]]
    idx=int(np.argmax(abs(coil)))
    return dict(case=list(args),marks=marks,L1_A=abs(coil[idx]),at_s=t[idx],peak_V=max(v('screen')),n=len(t),
        htct_peak_A=max(abs(ct))/.1,lead_V=max(abs(lead)),step_s=step,tran=command,
        sha256=sha256(net.encode()).hexdigest())

def key(i):
    return e.HERE/f'front-{i:03d}.json'

if __name__=='__main__':
    assert __debug__
    n=int(sys.argv[1])
    step=float(sys.argv[2])
    rec=run(list(cases())[n],step)
    s=json.dumps(rec,indent=1,allow_nan=False)+'\n'
    if sys.argv[3:]==['--save']:
        key(n).write_text(s)
    assert key(n).read_text()==s
    print(n,rec['case'],rec['L1_A'],rec['marks'][1]['peak_V'])
