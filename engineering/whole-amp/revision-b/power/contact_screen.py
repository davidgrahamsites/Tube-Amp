"""Delay primary opening to 40 ms. Check a separate 2 ms screen action on the same event."""
from pathlib import Path
from itertools import product
from unittest.mock import patch
import sys
import json
import numpy as np
import contact_wait as control
from contact_wait import E,j,actions,source,close,sha,read,gate

SPECS=tuple(f'{l}:{k}:{s}' for s,l,k in product((35,17.5),(132,242),('bank','diode')))


def output(spec):
    return E/('pin-delayed-'+spec.replace(':','-')+'.json')


def prepare(folder,spec):
    assert spec in SPECS
    line,tag,us=spec.split(':')
    key=f'{line}:{tag}:0:40'
    root=control.path(key)
    other=j.output(f'{line}:{tag}:slow:35')
    z=read(root)
    raw,ref,names,meta=control.prepare(folder,key)
    assert all(z[k]==v for k,v in meta.items())
    last=z['attempts'][-1]
    when=last['indicated_s']
    seed=last['seed_V']
    assert when==last['guess_s']
    old=control.deck(raw,meta,when,seed)
    assert source.bias.fixture_hash(old)==last['fixture']
    assert gate.phase_bounds(z['phases'])['B']==when
    assert seed==meta['initial_V']
    new=j.ramp.finite(old,'slow',when)
    card=next(v for v in old.splitlines() if v.startswith('Vpermit '))
    usual=card.replace(str(when+.04+10.*1e-6),str(when+.02+10.*1e-6)).replace(str(when+.04)+' ',str(when+.02)+' ')
    regular=read(other)
    assert when==regular['attempts'][-1]['guess_s']
    assert source.bias.fixture_hash(new.replace(card,usual))==regular['attempts'][-1]['fixture']
    ref['verification'][1]['requested_V']['hold_cap']=seed
    paths=[root,other,Path(__file__),Path(j.ramp.__file__),Path(control.__file__),Path(gate.__file__)]
    return new,ref,names+('dump_on','dump_middle'),dict(line_V=int(line),fault=meta['fault'],tag=tag,
        spec=spec,step_us=float(us),hardware_verified=False,release=False,command_s=when,contact_ms=40,
        screen_ms=2,window_s=.18,fixture=source.bias.fixture_hash(new),parent=last['fixture'],
        hashes={p.name:sha(p) for p in paths},scope='One 40 ms contact opening delay following the source change test. Complete screen discharge turn-on at 2 ms. Compare through command plus 180 ms. No latching, thermal or recovery inference.')


def run(folder,spec,preview=False):
    d,ref,names,meta=prepare(folder,spec)
    if preview:return meta['fixture']
    path=output(spec)
    if path.exists():
        old=read(path)
        assert all(old[k]==v for k,v in meta.items())
        return old
    when=meta['command_s']
    print('contact_screen.py',spec,when,flush=True)
    t,w=j.trace(d,names,when+.18,meta['step_us']*1.e-6)
    prior=source.floor.check(d,t,w)
    assert prior['possible_with_cap_error'] and 35<=prior['hold_cap']['min_V']<=35.007
    scans=source.clocks(t,w)
    actual=gate.phase_bounds(scans)
    close(when,actual['B'])
    close(float(np.interp(when+.04,t,w['permit'])),1.,1.e-4)
    close(float(np.interp(when+.04+10.e-6,t,w['permit'])),0.,1.e-4)
    with patch.object(actions.loss.bias,'DELAY',.040),patch.object(actions.loss,'fire',lambda t,w,c:source.command(source.clocks(t,w))):
        obs=actions.loss.reduce_trace(t,w,when,'A',ref)
    assert obs['commands_s']==actual
    close(obs['opening_s'],when+.04)
    switch=actions.trip.assess(t,w,when,True)
    assert switch['quality']=='accepted'
    dump=j.ramp.measure(t,w,when,'slow')
    gate.discharge(dump,when,'slow',dict(end_s=when+.18,storage_V=obs['B_end_V']))
    result=dict(**meta,phases=scans,prior=prior,observed=obs,cutoff=switch,dump=dump)
    tmp=path.with_suffix('.pending')
    tmp.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    tmp.replace(path)
    return result


if __name__=='__main__':
    failures=[]
    for spec in sys.argv[2:]:
        try:
            q=run(Path(sys.argv[1]),spec.rstrip('P'),spec.endswith('P'))
            if isinstance(q,str):print(spec,q)
            else:print(spec,q['observed']['sockets']['a']['plate100_W']['mean'],flush=True)
        except (AssertionError,ValueError):
            import traceback
            traceback.print_exc()
            failures.append(spec)
    if failures:raise SystemExit('Incomplete '+str(failures))
