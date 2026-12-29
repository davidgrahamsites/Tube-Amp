"""Exercise early restarts with residual charge, before any bypass command."""
import json
from itertools import product
from hashlib import sha256
from pathlib import Path
import numpy as np
from restart_study import build,clamp,DEFAULT,measure,e

def cases():
    for v,c,load,delay in product((132,242,108,198),(-1,1),('muted_idle','playing_load'),(.05,.1,.25,.5,1.,2.,5.,10.)):
        yield v,90,c,load,delay

def net(args,model):
    line,phase,c,load,off=args
    # Keep two full seconds before loss. Suppress every post-loss command.
    text,_=build((line,phase,c,load),model)
    restored=2.+off
    for k,new in [
        ('Vlive',f'PWL(0 1 1.9999 1 2.0 0 {restored} 0 {round(restored+.0001,7)} 1)'),
        ('Vlead','0'),('Vstage0','0'),('Vallow','PWL(0 1 1.9999 1 2.0 0)')]:
        old,=[s for s in text.splitlines()if s.startswith(k+' ')]
        text=text.replace(old+'\n',' '.join(old.split()[:3])+' '+new+'\n')
    return text,restored
def run(case,model,step,permit=.4):
    body,start=net(case,model)
    sp=e.simulate.sp
    sp.load(body)
    sp.cmd('save v(main) v(charge) v(htct) v(heater) i(lch) v(screen)')
    end=start+round(permit+.003,6)
    sp.cmd(f'tran {step} {end} 0 {step} uic')
    times=np.asarray(sp.vector('time'))
    assert abs(times[-1]-end)<1e-8 and min(np.diff(times))>0,sp.logs[-4:]
    ix=times>=start
    t=times[ix]-start
    def read(key):
        return np.asarray(sp.vector(key))[ix]
    bank=read('v(main)')
    drop=read('v(charge)')-bank
    hz=60 if case[0]<150 else 50
    marks=[measure(t,read('v(htct)'),read('v(heater)'),drop,hz,s)
           for s in (.08,.16,.24,.32,permit)]
    return dict(case=list(case),n=len(t),marks=marks,peak_A=max(abs(read('i(lch)'))),
                start_V=bank[0],end_V=bank[-1],highest_V=max(bank),step_s=step,
                sha256=sha256(body.encode()).hexdigest())

def key(i):
    return e.HERE/f'off-{i:03d}.json'

if __name__=='__main__':
    import sys
    assert __debug__
    i=int(sys.argv[1])
    rec=run(list(cases())[i],clamp.read_model(DEFAULT),float(sys.argv[2]))
    text=json.dumps(rec,indent=1,allow_nan=False)+'\n'
    if sys.argv[3:]==['--save']:
        key(i).write_text(text)
    assert text==key(i).read_text()
    print(i,rec['case'],rec['peak_A'],[round(z['peak_V'],2)for z in rec['marks']])
