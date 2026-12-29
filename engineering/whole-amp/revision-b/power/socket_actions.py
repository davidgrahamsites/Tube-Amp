"""Compare coordinated requests with the same reverse diode, preamp cutoff and contact delay."""
from pathlib import Path
from unittest.mock import patch
import sys
import json
import re
import numpy as np
import socket_dump as scr
import cut_trip as trip
from socket_dump import proposal,corners,loss,bias,E,read,sha,op,floor

TIMINGS=('off','fast','slow','current')


def trace(d,step,nodes):
    sp=bias.hold.SP
    sp.load(d)
    try:
        sp.cmd('option itl4=300')
        sp.cmd('save '+' '.join('v('+n+')' for n in nodes)+' i(vline) i(v.xpre.vrevd)')
        sp.cmd(f'tran {step} 1.8 0 {step}')
        t=np.asarray(sp.vector('time')).copy()
        w={n:np.asarray(sp.vector('v('+n+')')).copy() for n in nodes}
        w['primary_A']=np.asarray(sp.vector('i(vline)')).copy()
        w['reverse']=np.asarray(sp.vector('i(v.xpre.vrevd)')).copy()
        assert np.all(np.diff(t)>0) and all(len(v)==len(t) and np.isfinite(v).all() for v in w.values())
        reason=str(sp.logs[-3:])[:480] if t[-1]<1.8-1.e-8 else None
        return t,w,reason
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def circuit(d,command,when,timing):
    # Keep the controlled drive, reverse diode, both reference backups and the body path.
    d=trip.cutoff(trip.f.instrument(d,True,True),command,True)
    d=op.primary(d,when,command,1.,10.)
    line=next(s for s in d.splitlines() if s.startswith('Vcuttrip '))
    points=' '.join(f'{command+.00014+i*.25e-6:.10f} {1-i/40:.6f}' for i in range(41))
    d=d.replace(line,'Vcuttrip cut_ok 0 PWL(0 1 '+points+')')
    if timing!='off':d=scr.build(d,timing,command)
    return d


def first_window(t,w,end):
    assert t[-1]>=end
    interior=t<end
    return (np.r_[t[interior],end],{n:np.r_[v[interior],np.interp(end,t,v)] for n,v in w.items()})


def run(folder,index,cut,timing,us,preview=False):
    assert index in (12,3) and cut in (30,34) and timing in TIMINGS and us in (35.,17.5)
    compare=scr.previous(index,cut,35.)
    ref=read(compare)
    mode='A' if cut==30 else 'bus'
    x,base,_,_,nodes=corners.make(folder,index,mode,'low')
    if cut==34:x=proposal.allocate(x,'one')
    guess=max(ref['observed']['commands_s'].values())
    old=ref['attempts'][-1]
    seed=old['initial_V'] if cut==30 else old['seed_V']
    base['verification'][1]['requested_V']['hold_cap']=seed
    x,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={seed:.12f}',x)
    assert n==1
    raw=op.primary(x,base['case']['fault'],guess,1.,10.)
    digest=bias.fixture_hash(raw)
    assert digest==(old['deck'] if cut==30 else old['fixture'])
    todo=[Path(__file__),Path(scr.__file__),Path(trip.__file__),Path(trip.f.__file__),Path(scr.limits.__file__),
          Path(proposal.__file__),Path(loss.__file__),Path(floor.__file__),compare]
    q=dict(hardware_verified=False,release=False,case_index=index,cut_V=cut,timing=timing,step_us=us,
        fault=base['case']['fault'],line_V=242,allocation_uA=[20,0],reference=digest,hashes={k.name:sha(k) for k in todo},
        scope='Add the output return diode and 150 µs preamp cutoff to both sides of a comparison. Examine the common window through 180 ms after the command. Also retain the complete result if it reaches 1.8 seconds. An incomplete extension is never used for the final energy or a restart. No switch qualification or physical request follows.')
    path=E/f'pin-action-{index}-{cut}-{timing}-{us:g}.json'
    if path.exists() and not preview:
        data=read(path)
        assert all(data[k]==v for k,v in q.items())
        return data
    signals=tuple(dict.fromkeys(nodes+('cut_ok','cutoff_ma','post_cut','pass_heat','scr_off','xpre.regin')+
                          (() if timing=='off' else ('dump_on','dump_middle'))))
    attempts=[]
    for _ in range(3):
        d=circuit(x,guess,q['fault'],timing)
        key=bias.fixture_hash(d)
        if preview:return key
        print('socket_actions.py',index,cut,timing,us,guess,flush=True)
        t,w,reason=trace(d,us*1e-6,signals)
        assert t[-1]>=guess+.18,(t[-1],reason)
        signals_before=floor.check(d,t,w)
        assert signals_before['possible_with_cap_error'] and 35<=signals_before['hold_cap']['min_V']<=35.007
        cmd=proposal.pickup(t,w,guess,cut)
        attempts.append(dict(fixture=key,command_s=guess,sensed=cmd,samples=len(t),stop_s=float(t[-1]),incomplete=reason))
        actual=max(cmd.values())
        assert actual<guess+.020
        if abs(actual-guess)<1e-9:break
        guess=actual
    else:raise ValueError(attempts)
    def metrics(x,y):
        with patch.object(loss,'fire',lambda t,w,c:proposal.pickup(t,w,c,cut)):
            z=loss.reduce_trace(x,y,guess,'A',base)
        switched=trip.assess(x,y,guess,True)
        if switched['quality']!='accepted':raise ValueError(switched)
        since=x>=bias.FAULT
        m=y['cb506_regdiff'][since]
        assert max(abs(m-y['xpre.regin'][since]+y['b_pre'][since]))<.002
        return dict(observed=z,cutoff=switched,reference_diff_V=[float(min(m)),float(max(m))],
            peak_reverse_A=float(max(y['reverse'][since])),max_feed_W=float(max(680*y['cb506_pass'][since]**2)),
            dump=None if timing=='off' else scr.dissipation(x,y,guess,timing))
    a,b=first_window(t,w,guess+.18)
    q.update(attempts=attempts,prior=signals_before,comparison=metrics(a,b),
             complete=reason is None,full=metrics(t,w) if reason is None else None)
    tmp=path.with_suffix('.pending')
    tmp.write_text(json.dumps(q,allow_nan=False,indent=1)+'\n')
    tmp.replace(path)
    return q


if __name__=='__main__':
    for job in sys.argv[2:]:
        idx,cut,req,step=job.split(':')
        data=run(Path(sys.argv[1]),int(idx),int(cut),req,float(step.rstrip('P')),step.endswith('P'))
        if isinstance(data,str):print(job,data)
        else:
            s=data['comparison']['observed']['sockets']['a']
            print(job,data['complete'],s['plate100_W']['mean'],s['peak']['plate_W'],flush=True)
