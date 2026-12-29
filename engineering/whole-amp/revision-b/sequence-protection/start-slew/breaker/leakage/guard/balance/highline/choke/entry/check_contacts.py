"""Replay only the charge interval of the B1 high-line deck."""
from pathlib import Path
import sys,json
from hashlib import sha256
import numpy as np
import entry_trial as e
import charge_gate as gate

def make(line,corner,phase,extra=True,step_mode='working',closure=.406):
    L=6.8 if corner<0 else 9.2
    R=65.4925 if corner<0 else 88.6075
    text=e.test.expected(line,L,R)
    if corner>0:
        for k in ('C29','C30','C26','C25','C12','C13','Rstartup','Rstage0'):
            row,=[s for s in text.splitlines() if s.startswith(k+' ')]
            part={'Rstartup':'686.8','Rstage0':'181.8','C29':'67.2u','C30':'67.2u'}.get(k,'55u')
            text=text.replace(row+'\n',row.rsplit(' ',1)[0]+' '+part+'\n')
    if phase:
        cmd,=[s for s in text.splitlines() if s.startswith('Vline ')]
        assert cmd.endswith(' 0 0 0)')
        text=text.replace(cmd+'\n',cmd[:-2]+str(phase)+')\n')
    if extra:
        text=e.entry(text,extra=686.8 if corner>0 else 673.2,mode=step_mode,when=closure)
    assert 'Rct htct 0 .1' in text
    return text

def run(case,closure=.406):
    line,c,p,extra,mode=case
    sp=e.simulate.sp
    text=make(*case,closure=closure)
    sp.load(text)
    sp.cmd('save v(htct) v(main) v(heater) v(charge) v(mid0) i(lch) v(screen)'+(' v(junction)' if extra else ''))
    sp.cmd('tran 4e-05 3.1 0 4e-05 uic')
    t=np.asarray(sp.vector('time'))
    assert t[-1]==3.1 and np.min(np.diff(t))>0
    def v(name):
        return np.asarray(sp.vector('v('+name+')'))
    hz=60 if line<150 else 50
    ct=v('htct')
    main=v('main')
    drop=v('charge')-main
    coil=np.asarray(sp.vector('i(lch)'))
    marks=[gate.measure(t,ct,v('heater'),drop,hz,start,i) for i,start in enumerate([1.5,3.])]
    m=1+.01*c
    result=dict(case=list(case),gates=marks,L1_A=max(abs(coil)),peak_V=max(v('screen')),n=len(t),
                sha256=sha256(text.encode()).hexdigest())
    if extra:
        result['duty']=e.readings(t,v('junction')-main,drop,v('mid0')-main,
                                   coil,hz,(680*m,680*m,180*m),(closure,1.506,3.006),mode=mode)
    return result

def cases():
    from itertools import product
    for l,c,p in product((132,242,108,198),(-1,1),(0,90)):
        yield (l,c,p,True,'working')
    for l,c in product((132,242,108,198),(-1,1)):
        yield (l,c,90,False,'working')
    for l,m in product((132,242,108,198),('open','weld','early')):
        yield (l,-1,90,True,m)


def key(i):
    return e.HERE/f'gate-{i:02d}.json'


if __name__=='__main__':
    assert __debug__
    n=int(sys.argv[1])
    rec=run(list(cases())[n])
    s=json.dumps(rec,indent=1,allow_nan=False)+'\n'
    if sys.argv[2:]==['--save']:
        key(n).write_text(s)
    assert key(n).read_text()==s
    print(n,rec['case'],rec['L1_A'],[a['accepted'] for a in rec['gates']])
