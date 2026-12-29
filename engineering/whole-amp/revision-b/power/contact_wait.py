"""Change fault timing or primary delay. Keep the early source check and preamp cutoff."""
from contextlib import ExitStack
from itertools import product
from pathlib import Path
from unittest.mock import patch
import sys
import json
import re
import numpy as np
import long_window as long
from long_window import j,actions,source,E,read,sha,close,gate

# Compare a slower primary contact against the original command. At 20 ms
# move the short by one, two or three quarters of its actual line period.
DELAY=(10,30,40)
PHASE=(90,180,270)
SPEC=tuple(f'{l}:{tag}:{angle}:{lag}' for l,tag in product((132,242),('bank','diode'))
            for angle,lag in [(a,20) for a in PHASE]+[(0,v) for v in DELAY])


def path(spec):
    return E/('pin-contact-'+spec.replace(':','-')+'.json')


def parse(spec):
    assert spec in SPEC
    line,tag,phase,delay=spec.split(':')
    return int(line),tag,int(phase),int(delay)


def prepare(folder,spec):
    l,tag,angle,lag=parse(spec)
    hz=60 if l==132 else 50
    old=f'{l}:{tag}:off:35'
    q=read(long.path(old))
    raw,ref,names,_,meta=j.base(folder,l,tag,'off',35.)
    prior=j.output(old)
    assert q['hashes'][prior.name]==sha(prior) and not q['release'] and not q['hardware_verified']
    oldtime=q['command_s']
    original=j.combined(raw,oldtime,tag,'off')
    assert source.bias.fixture_hash(original)==q['fixture']
    assert '.8 ' in original and 'Vfault trigger 0 PWL(0 0 0.8 ' in original
    assert f' {hz} 0 0 -90)' in original
    change=angle/(360.*hz)
    fault=.8+change
    before=source.floor.FAULT
    assert before==source.bias.FAULT==.8 and source.bias.DELAY==.02
    paths=[Path(__file__),Path(long.__file__),Path(j.__file__),Path(gate.__file__),
           Path(source.__file__),Path(actions.__file__),prior,long.path(old)]
    info=dict(hardware_verified=False,release=False,line_V=l,fault=meta['fault'],tag=tag,step_us=35.,hz=hz,
        shift_deg=angle,fault_s=fault,contact_ms=lag,initial_V=meta['seed_V'],initial_request_s=oldtime+change,
        parent=q['fixture'],sources={f.name:sha(f) for f in paths},
        scope='No additional screen command. Move the fault relative to the negative line peak, or change only the delay between the command and primary contact opening. Keep the 1 us fault edge, 10 us opening edge, warm bias history and 150 us preamp cutoff.')
    return raw,ref,tuple(dict.fromkeys(names+('line','permit','trigger'))),info


def deck(raw,meta,when,seed):
    x,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={seed:.12f}',raw)
    assert n==1
    baseline=j.combined(x,when,meta['tag'],'off')
    hit=meta['fault_s']
    trip=when+meta['contact_ms']*.001
    old=when+.020
    def fault(u):return f'Vfault trigger 0 PWL(0 0 {u} 0 {u+1e-6} 1)'
    def contact(u):return f'Vpermit permit 0 PWL(0 1 {u} 1 {u+10.*1e-6} 0)'
    d=baseline
    for line,new in [(fault(.8),fault(hit)),(contact(old),contact(trip))]:
        assert d.splitlines().count(line)==1,line
        d=d.replace(line,new)
    assert d.replace(fault(hit),fault(.8)).replace(contact(trip),contact(old))==baseline
    return d


def solve(folder,spec,preview=False):
    raw,ref,names,meta=prepare(folder,spec)
    when=meta['initial_request_s']
    seed=meta['initial_V']
    at=meta['fault_s']
    delay=meta['contact_ms']*.001
    target=path(spec)
    if preview:return source.bias.fixture_hash(deck(raw,meta,when,seed))
    if target.exists():
        q=read(target)
        assert all(q[k]==v for k,v in meta.items())
        return q
    attempts=[]
    for _ in range(6):
        d=deck(raw,meta,when,seed)
        print('contact_wait.py',spec,when,seed,flush=True)
        t,w=j.trace(d,names,1.8,35e-6)
        with patch.object(source.floor,'FAULT',at):
            check=source.floor.check(d,t,w)
        scans=source.clocks(t,w)
        bounds=gate.phase_bounds(scans)
        actual=bounds['B']
        assert bounds['A']>at and actual<when+.012
        low=check['hold_cap']['min_V']
        attempts.append(dict(seed_V=seed,fixture=source.bias.fixture_hash(d),guess_s=when,
            indicated_s=actual,reserve_V=low,samples=len(t)))
        error=source.floor.TARGET-low
        if abs(error)>.0025:seed-=error*np.exp((at-.05)/.8)
        elif abs(when-actual)<1.e-9:break
        when=actual
    else:raise ValueError(attempts)
    assert check['possible_with_cap_error'] and 35<=low<=35.007
    close(np.interp(at,t,w['trigger']),0.,1.e-4)
    close(np.interp(at+1.e-6,t,w['trigger']),1.,1.e-4)
    close(np.interp(when+delay,t,w['permit']),1.,1.e-4)
    close(np.interp(when+delay+10.e-6,t,w['permit']),0.,1.e-4)
    line=float(np.interp(at,t,w['line']))
    close(line,-meta['line_V']*2**.5*np.cos(np.pi*meta['shift_deg']/180),.01)
    ref['verification'][1]['requested_V']['hold_cap']=seed
    with ExitStack() as stack:
        for module in set((actions.loss.bias,actions.trip.bias,source.bias)):
            stack.enter_context(patch.object(module,'FAULT',at))
            stack.enter_context(patch.object(module,'DELAY',delay))
        stack.enter_context(patch.object(actions.loss,'fire',lambda t,w,c:source.command(source.clocks(t,w))))
        obs=actions.loss.reduce_trace(t,w,when,'A',ref)
        switch=actions.trip.assess(t,w,when,True)
    assert switch['quality']=='accepted',switch
    assert obs['commands_s']==bounds and abs(obs['opening_s']-when-delay)<1.e-9
    q=dict(**meta,attempts=attempts,phases=scans,prior=check,observed=obs,cutoff=switch,source_at_fault_V=line)
    tmp=target.with_suffix('.pending')
    tmp.write_text(json.dumps(q,indent=1,allow_nan=False)+'\n')
    tmp.replace(target)
    return q


if __name__=='__main__':
    folder=Path(sys.argv[1])
    bad=[]
    for spec in (list(s+'P' for s in SPEC) if sys.argv[2]=='--preview' else sys.argv[2:]):
        try:
            q=solve(folder,spec.rstrip('P'),spec.endswith('P'))
            if isinstance(q,str):print(spec,q)
            else:print(spec,len(q['attempts']),q['observed']['sockets']['a']['plate100_W']['mean'],flush=True)
        except (AssertionError,ValueError):
            import traceback
            traceback.print_exc()
            bad.append(spec)
    if bad:raise SystemExit('Incomplete '+str(bad))
