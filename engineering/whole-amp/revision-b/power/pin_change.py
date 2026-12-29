"""Test a change detector on JP027.1 with the existing absolute detector still active.
All actions belong only to a solved warm transient. No live control or firmware.
"""
from pathlib import Path
from unittest.mock import patch
import json
import re
import sys
import numpy as np
import pin_matrix as matrix
from pin_matrix import loss,p,corners,bias,op,floor,E,read,sha
from rating_windows import close,LINES

RATE=4000
LOOKBACK=800
PER_READING=.05
ABSOLUTE=-30.
CHANGE=1.2
START=2400
EVENT=3200
FAULTS=matrix.FAULTS
TARGETS=('132:tap:35 242:tap:35 132:diode:35 242:diode:35 132:bank:35 242:bank:35 '
         '132:tap:17.5 242:tap:17.5 198:tap:35 108:tap:35').split()
assert START>=LOOKBACK and EVENT==int(bias.FAULT*RATE)


def source(folder,line,tag):
    x,ref,_,_,nodes,i=matrix.base(folder,line,tag,'one')
    prior=matrix.stored(line,tag,'two')
    typical=read(prior)
    assert p.PAIRS['one']==(20,0)
    assert x.count('Btest_EL34_GA 0 EL34_GA I=20u')==1 and 'Btest_EL34_GB' not in x
    assert (typical['line_V'],typical['fault'])==(line,FAULTS[tag])
    return x,ref,nodes,typical['attempts'][-1]['seed_V'],max(typical['observed']['commands_s'].values()),prior


def crossings(y,offset=0.,start=START):
    """Return bounds on the first command with ±50 mV on each of two independent samples."""
    assert y.ndim==1 and len(y)>start+2 and np.isfinite(y).all()
    assert start>=LOOKBACK
    n=np.arange(start,len(y))
    present=y[n]
    difference=present-y[n-LOOKBACK]
    early={}
    evidence={}
    for name,error in (('A',PER_READING),('B',-PER_READING)):
        absolute=present+error>=ABSOLUTE
        changed=difference+2*error>=CHANGE
        hits=np.flatnonzero(absolute|changed)
        if not hits.size:raise ValueError('No command within record')
        i=int(hits[0])
        assert i>0 and active_ok(absolute,changed,i)
        now=int(n[i])
        early[name]=(now+1)/RATE+offset
        evidence[name]=dict(sample=now,prior_sample=now-LOOKBACK,source_V=float(present[i]),
            previous_V=float(y[now-LOOKBACK]),increase_V=float(difference[i]),
            absolute=bool(absolute[i]),change=bool(changed[i]))
    before=n<EVENT
    return early,evidence,dict(max_level_V=float(max(present[before])),
                 max_change_V=float(max(difference[before])),first_test_s=start/RATE+offset)


def active_ok(a,b,index):
    return bool((a[index] or b[index]) and not a[:index].any() and not b[:index].any())


def clocks(t,w,n=16):
    """Compare fixed sample phases, without changing the solved primary trajectory."""
    scans=[]
    for i in range(n):
        offset=i/(n*RATE)
        x=np.arange(int((t[-1]-offset)*RATE)+1)/RATE+offset
        y=np.interp(x,t,w['bias_out'])
        times,details,before=crossings(y,offset)
        assert before['max_level_V']+PER_READING<ABSOLUTE
        assert before['max_change_V']+2*PER_READING<CHANGE
        assert times['A']<=times['B'] and times['A']>bias.FAULT
        scans.append(dict(offset_s=offset,times=times,details=details,before=before))
    return scans


def command(scans):
    return dict(A=min(a['times']['A'] for a in scans),B=max(a['times']['B'] for a in scans))


def target(line,tag,step):
    return E/f'pin-change-{line}-{tag}-{step:g}.json'


def prepare(x,ref,tag,when,seed):
    d,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={seed:.12f}',x)
    assert n==1
    ref['verification'][1]['requested_V']['hold_cap']=seed
    return op.primary(d,FAULTS[tag],when,1.,10.)


def run(folder,line,tag,step,preview=False):
    assert f'{line}:{tag}:{step:g}' in TARGETS
    x,ref,nodes,seed,when,prior=source(folder,line,tag)
    path=target(line,tag,step)
    files=[Path(__file__),Path(matrix.__file__),Path(p.__file__),Path(corners.__file__),
           Path(loss.__file__),Path(op.__file__),Path(floor.__file__),prior]
    row=dict(release=False,hardware_verified=False,line_V=line,fault=FAULTS[tag],tag=tag,
        duration_s=1.8,step_us=step,source=bias.fixture_hash(x),dose_uA=[20,0,0],cut_V=30,
        change_V=CHANGE,history_samples=LOOKBACK,rate=RATE,per_sample_V=PER_READING,
        hashes={f.name:sha(f) for f in files},
        scope='Study only. Keep the existing absolute comparison. A 200 ms change estimate includes both errors. The two timestamps bound a model command over 16 clock phases. No real voting or controller delay is verified.')
    if preview:return row['source']
    if path.exists():
        stored=read(path)
        assert all(stored[k]==v for k,v in row.items())
        return stored
    attempts=[]
    for _ in range(6):
        deck=prepare(x,ref,tag,when,seed)
        print('pin_change.py',line,tag,step,when,seed,flush=True)
        t,w=corners.solve(deck,nodes,step*1.e-6)
        before=floor.check(deck,t,w)
        scans=clocks(t,w)
        times=command(scans)
        actual=times['B']
        assert actual<when+.010
        attempts.append(dict(fixture=bias.fixture_hash(deck),guess_s=when,seed_V=seed,
             observed_s=actual,low_V=before['hold_cap']['min_V'],samples=len(t)))
        err=floor.TARGET-before['hold_cap']['min_V']
        if abs(err)>.0025:seed-=err*np.exp((bias.FAULT-.05)/.8)
        elif abs(when-actual)<1.e-9:break
        when=actual
    else:raise ValueError(attempts)
    assert before['possible_with_cap_error'] and 35<=before['hold_cap']['min_V']<=35.007
    assert actual+1.e-8<when+bias.DELAY
    # Every decision uses samples strictly before the modeled primary opens.
    for phase in scans:
        for side,d in phase['details'].items():
            now=d['sample']/RATE+phase['offset_s']
            assert now<phase['times'][side]<=actual and now>=bias.FAULT
            close(now+1/RATE,phase['times'][side])
    with patch.object(loss,'fire',lambda t,w,v:command(clocks(t,w))):
        obs=loss.reduce_trace(t,w,when,'A',ref)
    row.update(prior=before,attempts=attempts,observed=obs,phases=scans)
    tmp=path.with_suffix('.pending')
    tmp.write_text(json.dumps(row,indent=1,allow_nan=False)+'\n')
    tmp.replace(path)
    return row


def arguments(spec):
    line,tag,step=spec.split(':')
    return matrix.choose(line),tag,float(step)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    errors=[]
    for item in (TARGETS if sys.argv[2]=='--preview' else sys.argv[2:]):
        try:
            result=run(folder,*arguments(item),preview=sys.argv[2]=='--preview')
            if isinstance(result,str):print(item,result)
            else:
                a=result['observed']['sockets']['a']
                print(item,result['observed']['commands_s'],a['plate100_W']['mean'],a['peak']['plate_W'],flush=True)
        except (ValueError,AssertionError):
            import traceback
            traceback.print_exc()
            errors.append(item)
    if errors:raise SystemExit('Check rejected time histories '+str(errors))
