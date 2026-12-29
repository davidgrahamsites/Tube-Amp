"""Check whether reducing one grid or bus contribution can increase plate stress."""
from pathlib import Path
from unittest.mock import patch
import json
import re
import sys
import numpy as np
import pin_matrix as matrix
from pin_matrix import E,p,loss,op,bias,corners,floor,read,sha
from pin_review import reduce,resources
from rating_windows import close

LEVELS={'left':(2,0,18),'right':(0,2,18),'bare':(2,0,0),'both':(2,2,0),'middle':(2,1,8)}
# The existing 242 V R40 left and right records are reused as controls.
TODO=('132:tap:left 132:tap:right 132:tap:bare 132:tap:both 132:tap:middle '
      '242:tap:bare 242:tap:both 132:diode:left 132:diode:bare 132:bank:left 132:bank:bare '
      '242:diode:left 242:diode:bare 242:bank:left 242:bank:bare').split()


def path(line,tag,mode):
    return E/f'pin-asym-{line}-{tag}-{mode}.json'


def local(folder,line,tag,mode):
    assert f'{line}:{tag}:{mode}' in TODO
    parent=matrix.stored(line,tag,'two')
    data=read(parent)
    x,ref,_,initial,nodes,index=matrix.base(folder,line,tag,'two')
    assert bias.fixture_hash(x)==data['source']
    prior=p.allocate(loss.paths.GATE,'two')
    assert x.count(prior)==1
    a,b,bus=LEVELS[mode]
    replacements='\n'.join(f'Btest_{n} 0 {n} I={v}u*min(1,max(0,-V(bias_grid)))'
        for n,v in zip(('bias_grid','EL34_GA','EL34_GB'),(bus,a,b),strict=True) if v)
    deck=x.replace(prior,replacements)
    assert deck.replace(replacements,prior)==x
    if mode in ('left','right'):assert p.allocate(loss.paths.GATE,mode)==replacements
    candidate=max(data['observed']['commands_s'].values())
    # Start at the known command for a 20 uA comparison. Allow a longer time
    # to find the event if the shared current was reduced.
    when=candidate if a+b+bus==20 else (1.56 if tag=='tap' else 1.04)
    proof=data['attempts'][-1]
    seed=proof['seed_V']
    used=[Path(__file__),Path(matrix.__file__),Path(p.__file__),Path(corners.__file__),
        Path(loss.__file__),Path(floor.__file__),parent,E/'grid-faults.json']
    meta=dict(release=False,hardware_verified=False,line_V=line,fault=matrix.FAULTS[tag],
              step_us=35.,cut_V=30.,mode=mode,source=bias.fixture_hash(deck),dose_uA=[a,b,bus],
              parent=parent.name,hashes={v.name:sha(v) for v in used},
              scope='Compare one lower-load allocation at the same low reserve. No monotonicity or hardware conclusion.')
    return deck,ref,nodes,when,seed,meta


def compose(src,ref,fault,seed,when):
    deck,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={seed:.12f}',src)
    assert n==1
    ref['verification'][1]['requested_V']['hold_cap']=seed
    return op.primary(deck,fault,when,1.,10.)


def solve(folder,line,tag,mode,preview=False):
    src,ref,nodes,when,seed,meta=local(folder,line,tag,mode)
    if preview:return meta['source']
    f=path(line,tag,mode)
    if f.exists():
        d=read(f)
        assert all(d[k]==v for k,v in meta.items())
        return d
    attempts=[]
    for _ in range(6):
        deck=compose(src,ref,meta['fault'],seed,when)
        print('pin_balance.py',line,tag,mode,when,seed,flush=True)
        t,w=corners.solve(deck,nodes,35.e-6)
        prior=floor.check(deck,t,w)
        trip=loss.fire(t,w,when)
        actual=max(trip.values())
        assert trip==p.pickup(t,w,when,30) and actual<=when+.009
        low=prior['hold_cap']['min_V']
        attempts.append(dict(when_s=when,seed_V=seed,measured_s=actual,minimum_V=low,
                             samples=len(t),fixture=bias.fixture_hash(deck)))
        err=floor.TARGET-low
        if abs(err)>.0025:seed-=err*np.exp((bias.FAULT-.05)/.8)
        elif abs(actual-when)<1.e-9:break
        when=actual
    else:raise ValueError(attempts)
    assert prior['possible_with_cap_error'] and 35.<=low<=35.007,prior
    with patch.dict(loss.SCENARIOS,{'locations':tuple(meta['dose_uA'][:2])}):
        obs=loss.reduce_trace(t,w,when,'locations',ref)
    meta.update(attempts=attempts,prior=prior,observed=obs)
    tmp=f.with_suffix('.pending')
    tmp.write_text(json.dumps(meta,indent=1,allow_nan=False)+'\n')
    tmp.replace(f)
    return meta


def parse(spec):
    line,tag,mode=spec.split(':')
    return matrix.choose(line),tag,mode


def review(folder,complete):
    rows=[]
    missing=[]
    for spec in TODO:
        args=parse(spec)
        f=path(*args)
        if not f.is_file():
            missing.append(spec)
            continue
        src,ref,_,_,_,identity=local(folder,*args)
        d=read(f)
        assert all(d[k]==v for k,v in identity.items())
        resources(folder,d)
        q=reduce(d)
        last=d['attempts'][-1]
        when=max(d['observed']['commands_s'].values())
        deck=compose(src,ref,d['fault'],last['seed_V'],when)
        assert bias.fixture_hash(deck)==last['fixture']
        close(last['measured_s'],when)
        assert 35<=q['reserve_V']<=35.007 and d['prior']['possible_with_cap_error']
        base=reduce(read(E/d['parent']))
        assert base['fault']==q['fault'] and base['line_V']==q['line_V']
        for i,s in enumerate('ab'):
            close(d['observed']['sockets'][s]['command']['injection_uA'],d['dose_uA'][i])
        q.update(file=f.name,sha256=sha(f),current_uA=d['dose_uA'],
                 change_W=q['plate_W']-base['plate_W'],command_change_ms=q['command_delay_ms']-base['command_delay_ms'])
        rows.append(q)
    if complete:assert len(rows)==len(TODO) and not missing
    return dict(hardware_verified=False,release=False,rows=rows,missing=missing,
        scope='Control against the 2+2+16 uA comparison. Selected imbalances and lighter loads only.',
        hashes={v.name:sha(v) for v in [Path(__file__),E/'grid-faults.json']})


if __name__=='__main__':
    folder=Path(sys.argv[1])
    if sys.argv[2] in ('--available','--check','--write'):
        q=review(folder,sys.argv[2]!='--available')
        print(len(q['rows']),q['missing'])
        if sys.argv[2]!='--available':
            f=E/'grid-balance.json'
            raw=json.dumps(q,indent=1,allow_nan=False)+'\n'
            if sys.argv[2]=='--write':f.write_text(raw)
            assert f.read_text()==raw
    else:
        failed=[]
        for item in (TODO if sys.argv[2]=='--preview' else sys.argv[2:]):
            args=parse(item)
            try:
                d=solve(folder,*args,preview=sys.argv[2]=='--preview')
                print(item,d if isinstance(d,str) else reduce(d)['plate_W'],flush=True)
            except (AssertionError,ValueError) as err:
                import traceback
                traceback.print_exc()
                failed.append(item)
        if failed:raise SystemExit('Incomplete '+str(failed))
