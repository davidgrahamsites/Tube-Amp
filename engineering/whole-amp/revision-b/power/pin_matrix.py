"""Extend the low-reserve sensitivity to 3 loss mechanisms at all seven line settings."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import re
import numpy as np
import socket_policy as p
from socket_policy import loss,corners,floor,read,sha,E,op,bias
from rating_windows import LINES

FAULTS={'tap':'R40 open','diode':'D7 short','bank':'C28 short'}
PRIOR={('tap',242):12,('bank',242):3,('tap',235.4):10,('bank',235.4):0}


def choose(name):
    line,=[v for v in LINES if str(v)==name]
    return line


def base(folder,line,tag,variant='two'):
    # All stored quiet sources use the same operating network for a given line.
    # Select a matching fault first. For the eight new combinations, retain the
    # C28 source and change only the injected fault and its command time.
    defs=list(bias.cases())[:13]
    choices=[i for i,z in enumerate(defs) if z['line']==line]
    code=next((i for i in choices if defs[i]['fault']==FAULTS[tag]),choices[0])
    with patch.object(loss,'PICKUPS',set(range(13))):
        src,ref,when,init,nodes=corners.make(folder,code,'bus','low')
    assert 'tap_feed' not in src and ref['case']['line']==line
    if ref['case']['fault']!=FAULTS[tag]:
        assert ref['case']['fault']=='C28 short'
        when=1.35 if tag=='tap' else .86
    nodes=tuple(z for z in nodes if z!='tap_feed')+(('tap_feed',) if tag=='tap' else ())
    src=p.allocate(src,variant)
    assert p.PAIRS[variant] in ((2,2),(20,0))
    return src,ref,when,init,nodes,code


def stored(line,tag,variant):
    if variant=='two' and (tag,line) in PRIOR:
        return E/f'pin-policy-{PRIOR[tag,line]}-two-30-35.json'
    return E/f'pin-sweep-{line}-{tag}-{variant}.json'


def run(folder,line,tag,variant='two',preview=False):
    target=stored(line,tag,variant)
    src,ref,cmd,seed,nodes,index=base(folder,line,tag,variant)
    active=FAULTS[tag]
    sources=loss.source_files(folder,ref['case'])+[Path(__file__),Path(corners.__file__),Path(loss.__file__),
               Path(floor.__file__),Path(floor.threshold.__file__),Path(p.__file__),corners.HOLD,corners.GUARD]
    l,r=p.PAIRS[variant]
    info=dict(source_index=index,variant=variant,line_V=line,fault=active,hardware_verified=False,
      same_fault=ref['case']['fault']==active,step_us=35.,release=False,cut_V=30,guard_ohm=78400,screen_ohm=1726,
      grid_ohm=223715,reserve_uF=8.,pin_uA=[l,r],common_uA=20-l-r,
      scope='Low reserve, quiet warm model with 2 µA per socket and 16 µA at the bus or a separate 20 µA one-pin control. Use measured input data before acceptance.',
      hashes={v.name:sha(v) for v in sources},source=bias.fixture_hash(src))
    if preview:return info
    if target.exists():
        old=read(target)
        for k in info:
            if k in ('source_index','same_fault','scope','hashes') and target.name.startswith('pin-policy-'):continue
            assert old[k]==info[k],(k,target.name)
        return old
    assert not target.name.startswith('pin-policy-'),target
    trials=[]
    for _ in range(5):
        d,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={seed:.12f}',src)
        assert n==1
        ref['verification'][1]['requested_V']['hold_cap']=seed
        x=op.primary(d,active,cmd,1.,10.)
        print('pin_matrix.py',line,tag,variant,cmd,seed,flush=True)
        t,w=corners.solve(x,nodes,35.e-6)
        check=floor.check(x,t,w)
        trigger=loss.fire(t,w,cmd)
        assert trigger==p.pickup(t,w,cmd,30)
        actual=max(trigger.values())
        assert actual<cmd+.02
        trials.append(dict(fixture=bias.fixture_hash(x),guess_s=cmd,seed_V=seed,
             indicated_s=trigger,low_V=check['hold_cap']['min_V'],samples=len(t)))
        err=floor.TARGET-check['hold_cap']['min_V']
        if abs(err)>.0025:seed-=err*np.exp((bias.FAULT-.05)/.8)
        elif abs(cmd-actual)<1.e-9:break
        cmd=actual
    else:raise ValueError(trials)
    assert check['possible_with_cap_error'] and 35<=check['hold_cap']['min_V']<=35.007
    with patch.dict(loss.SCENARIOS,{variant:(l,r)}):
        obs=loss.reduce_trace(t,w,cmd,variant,ref)
    assert abs(obs['opening_s']-max(trigger.values())-.020)<1.e-9
    info.update(attempts=trials,prior=check,observed=obs)
    f=target.with_suffix('.pending')
    f.write_text(json.dumps(info,indent=1,allow_nan=False)+'\n')
    f.replace(target)
    return info


if __name__=='__main__':
    WORK=Path(sys.argv[1])
    if sys.argv[2:]==['--preview']:
        for line in LINES:
            print(line,[run(WORK,line,k,preview=True)['same_fault'] for k in FAULTS])
    else:
        for spec in sys.argv[2:]:
            label,key,test=spec.split(':')
            z=run(WORK,choose(label),key,test)
            print(spec,[q['plate100_W']['mean'] for q in z['observed']['sockets'].values()],flush=True)
