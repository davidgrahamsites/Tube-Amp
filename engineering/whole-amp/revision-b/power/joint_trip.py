"""Add the preamp cutoff and a separate screen command to the proposed source detector.
Compare a defined interval through 180 ms after the command. No latch or release inference.
"""
from pathlib import Path
from unittest.mock import patch
from itertools import product
import re
import json
import sys
import numpy as np
import pin_change as source
import screen_ramp as ramp
from screen_ramp import actions,scr,E,read,sha

TRIALS=tuple(f'{line}:{tag}:{timing}:35' for line,tag,timing in product((132,242),('tap','diode','bank'),('off','fast','slow')))
EXTRA=tuple(f'{line}:{tag}:fast:17.5' for line,tag in product((132,242),('tap','diode','bank')))
WINDOW=.18


def parts(spec):
    assert spec in TRIALS+EXTRA
    line,tag,timing,step=spec.split(':')
    return int(line),tag,timing,float(step)


def output(spec):
    return E/('pin-joint-'+spec.replace(':','-')+'.json')


def base(folder,line,tag,timing,step):
    prior=source.target(line,tag,35.)
    reference=read(prior)
    assert reference['fault']==source.FAULTS[tag] and reference['dose_uA']==[20,0,0]
    x,ref,nodes,*_=source.source(folder,line,tag)
    assert source.bias.fixture_hash(x)==reference['source']
    when=max(reference['observed']['commands_s'].values())
    seed=reference['attempts'][-1]['seed_V']
    old=source.prepare(x,ref,tag,when,seed)
    assert source.bias.fixture_hash(old)==reference['attempts'][-1]['fixture']
    x,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={seed:.12f}',x)
    assert n==1
    names=tuple(dict.fromkeys(nodes+('cut_ok','cutoff_ma','post_cut','pass_heat','scr_off','xpre.regin')+
              (() if timing=='off' else ('dump_on','dump_middle'))))
    inputs=[prior,Path(__file__),Path(source.__file__),Path(actions.__file__),Path(actions.trip.__file__),
            Path(actions.trip.f.__file__),Path(scr.__file__),Path(ramp.__file__),Path(actions.loss.__file__)]
    meta=dict(line_V=line,hardware_verified=False,release=False,timing=timing,step_us=step,
        fault=source.FAULTS[tag],tag=tag,allocation_uA=[20,0,0],window_s=WINDOW,
        hashes={p.name:sha(p) for p in inputs},prior_circuit=reference['source'],seed_V=seed,
        scope='Keep both preamp protections and the same 20 ms primary opening delay. Add only the indicated screen discharge request. The warm record ends 180 ms after the calculated request. No physical, heat-cycle or late discharge conclusion.')
    return x,ref,names,when,meta


def combined(x,when,tag,timing):
    with patch.object(scr,'build',ramp.finite):
        return actions.circuit(x,when,source.FAULTS[tag],timing)


def trace(deck,names,end,dt):
    solver=source.bias.hold.SP
    solver.logs.clear()
    solver.load(deck)
    try:
        solver.cmd('option itl4=300')
        solver.cmd('save '+' '.join('v('+n+')' for n in names)+' i(vline) i(v.xpre.vrevd)')
        solver.cmd(f'tran {dt} {end} 0 {dt}')
        t=np.array(solver.vector('time'))
        assert len(t)>20000 and t[0]<1.e-6 and abs(t[-1]-end)<1.e-8,(t[-1],solver.logs[-3:])
        assert np.all(np.diff(t)>0) and max(np.diff(t))<dt*1.0001
        w={k:np.array(solver.vector('v('+k+')')) for k in names}
        w['primary_A']=np.array(solver.vector('i(vline)'))
        w['reverse']=np.array(solver.vector('i(v.xpre.vrevd)'))
        assert all(len(v)==len(t) and np.isfinite(v).all() for v in w.values())
        return t,w
    finally:
        solver.cmd('destroy all')
        solver.cmd('remcirc')


def run(folder,spec,preview=False):
    line,tag,timing,step=parts(spec)
    x,ref,names,when,meta=base(folder,line,tag,timing,step)
    file=output(spec)
    if not preview and file.exists():
        record=read(file)
        assert all(record[k]==v for k,v in meta.items())
        return record
    tries=[]
    for _ in range(4):
        deck=combined(x,when,tag,timing)
        key=source.bias.fixture_hash(deck)
        if preview:return key
        print('joint_trip.py',spec,when,key,flush=True)
        t,w=trace(deck,names,when+WINDOW,step*1.e-6)
        checks=source.floor.check(deck,t,w)
        assert checks['possible_with_cap_error'] and 35<=checks['hold_cap']['min_V']<=35.007
        scans=source.clocks(t,w)
        decision=source.command(scans)
        actual=decision['B']
        tries.append(dict(fixture=key,guess_s=when,observed_s=actual,samples=len(t)))
        assert actual<when+.010
        if abs(when-actual)<1.e-9:break
        when=actual
    else:raise ValueError(tries)
    with patch.object(actions.loss,'fire',lambda t,w,v:source.command(source.clocks(t,w))):
        observed=actions.loss.reduce_trace(t,w,when,'A',ref)
    switched=actions.trip.assess(t,w,when,True)
    assert switched['quality']=='accepted',switched
    on=t>=source.bias.FAULT
    assert max(abs(w['xpre.regin'][on]-w['b_pre'][on]-w['cb506_regdiff'][on]))<.002
    response=dict(observed=observed,cutoff=switched,dump=None if timing=='off' else ramp.measure(t,w,when,timing),
        peak_reverse_A=float(max(w['reverse'][on])),
        reference_diff_V=[float(min(w['cb506_regdiff'][on])),float(max(w['cb506_regdiff'][on]))])
    meta.update(attempts=tries,phases=scans,prior=checks,comparison=response)
    temp=file.with_suffix('.pending')
    temp.write_text(json.dumps(meta,indent=1,allow_nan=False)+'\n')
    temp.replace(file)
    return meta


if __name__=='__main__':
    root=Path(sys.argv[1])
    failures=[]
    for spec in sys.argv[2:]:
        try:
            record=run(root,spec.rstrip('P'),spec.endswith('P'))
            if isinstance(record,str):print(spec,record)
            else:
                a=record['comparison']['observed']['sockets']['a']
                print(spec,a['plate100_W']['mean'],a['peak']['plate_W'],flush=True)
        except (AssertionError,ValueError):
            import traceback
            traceback.print_exc()
            failures.append(spec)
    if failures:raise SystemExit('Excluded '+str(failures))
