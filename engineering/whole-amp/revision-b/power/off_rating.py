"""Re-rate with two off-state shunt models. Test both channel conditions at every solver sample."""
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
import sys
import json

import cutoff
import integrated as model
from integrated import c,p

SOLVE=p.rated.run_transient
ACCESS=c.amended
MONITOR={}
STAMP=sha256(Path(__file__).read_bytes()+Path(cutoff.__file__).read_bytes()+
     Path(model.__file__).read_bytes()+Path(c.__file__).read_bytes()).hexdigest()


def modified(root,line,loop):
    d=ACCESS(root,line,loop)
    d=cutoff.off_channel(d)
    return d.replace('\n.end\n',f'\n* cutoff study {STAMP}\n.end\n')


def checked(d,nodes,duration,steps,keep):
    t,w=SOLVE(d,tuple(nodes)+cutoff.INNER,duration,steps,duration)
    assert t[0]<1.e-6 and t[-1]>=duration-1e-9
    MONITOR.clear()
    MONITOR.update(inner=cutoff.verify(w),samples=len(t),first=float(t[0]),last=float(t[-1]))
    ix=t.searchsorted(duration-keep)
    assert ix>0 or keep==duration
    ix=max(0,ix-1)
    return t[ix:],{n:w[n][ix:] for n in nodes}


def capture(t,w,end,frequency):
    z=model.drive_capture(t,w,end,frequency)
    z['cutoff']=MONITOR.copy()
    return z


def jobs(folder,option,lines):
    key='off'+option
    add=tuple(n for n in model.NODES if n not in p.LATE+p.rated.NODES)
    with patch.dict(c.OPTIONS,{key:model.VERSIONS[option]}),patch.object(c,'NET',model.trial_input),patch.object(p,'net',modified),\
         patch.object(p,'capture',capture),patch.object(p,'LATE',p.LATE+add),patch.object(p.rated,'run_transient',checked):
        for token in lines:
            s=token.split(':')
            line=float(s[0]) if '.' in s[0] else int(s[0])
            drive=float(s[1])
            if len(s)>2:
                ref=json.loads((p.m.OUT/f'playing-{line}.json').read_text())['runs'][-1]
                start=p.next_seed(ref)
                start['grade_half']=start['cl_p1']/2
                end=float(s[2])
                rec=p.analyze(folder,line,drive,start,128,end=end,loop=key)
                print('spot',line,rec['steady_winding_sensor']['cutoff'],flush=True)
            else:
                c.trial(folder,line,key,drive)


if __name__=='__main__':jobs(Path(sys.argv[1]),sys.argv[2],sys.argv[3:])
