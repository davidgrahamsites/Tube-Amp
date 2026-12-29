"""Compare an earlier cutoff with bounded pin current using the same 20 µA total."""
from pathlib import Path
from unittest.mock import patch
import re
import json
import sys
import numpy as np
import socket_corner as corners
from socket_corner import loss,floor,op,bias,E,read,sha

# The two grid current sources are external to the device. Any remaining
# current stays at the original common node and causes no pin voltage drop.
PAIRS={'one':(20,0),'both':(10,10),'five':(5,5),'two':(2,2),'left':(2,0),'right':(0,2)}
CUTS=(30,32,33,34,35)


def pickup(t,w,original,threshold):
    assert threshold in CUTS
    a=np.arange(.6,original+.01,.00025)
    u=np.interp(a,t,w['bias_out'])
    assert np.max(u[a<bias.FAULT-.001])<-threshold-.05
    times={}
    for key,edge in (('A',-threshold-.05),('B',-threshold+.05)):
        j=np.flatnonzero((a>=bias.FAULT)&(u>=edge))
        assert j.size,(threshold,original,u[-1])
        times[key]=float(a[j[0]]+.00025)
    return times


def allocate(d,variant):
    g=loss.paths.GATE
    assert d.splitlines().count(g)==1
    l,r=PAIRS[variant]
    rest=20-l-r
    assert min(l,r,rest)>=0
    active=[]
    for n,u in [('bias_grid',rest),('EL34_GA',l),('EL34_GB',r)]:
        if not u:continue
        active.append(f'Btest_{n} 0 {n} I={u}u*min(1,max(0,-V(bias_grid)))')
    net=d.replace(g,'\n'.join(active))
    assert sum(int(re.search(r'I=(\d+)u',v)[1]) for v in active)==20
    assert net.replace('\n'.join(active),g)==d
    return net


def adapt(folder,index,variant,cut,us,preview=False):
    assert index in (0,3,8,10,12) and cut in CUTS and us in (35.,17.5,8.75)
    src,ref,cmd,init,nodes=corners.make(folder,index,'bus','low')
    src=allocate(src,variant)
    line=ref['case']['line']
    paths=loss.source_files(folder,ref['case'])+[corners.GUARD,corners.HOLD,Path(__file__),
           Path(loss.__file__),Path(corners.__file__),Path(floor.__file__),Path(floor.threshold.__file__)]
    a,b=PAIRS[variant]
    control=dict(case_index=index,variant=variant,cut_V=cut,step_us=us,line_V=line,fault=ref['case']['fault'],
        guard_ohm=78400,screen_ohm=1726,grid_ohm=223715,reserve_uF=8.,
        pin_uA=[a,b],common_uA=20-a-b,source=bias.fixture_hash(src),hashes={x.name:sha(x) for x in paths},
        hardware_verified=False,release=False,
        scope='Quiet hot fixture. A source threshold trial is conditional on the armed operating state. No change to the proof pulse, prototype thresholds, physical harness or hardware is authorized.')
    if preview:return control
    target=E/f'pin-policy-{index}-{variant}-{cut}-{us:g}.json'
    if target.exists():
        old=read(target)
        assert all(old[k]==v for k,v in control.items()),target
        return old
    trials=[]
    # Use the earlier 30 V fallback to find a first command. Until isolation
    # starts, the two primary controls have the same conductance.
    for i in range(6):
        x,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={init:.12f}',src)
        assert n==1
        ref['verification'][1]['requested_V']['hold_cap']=init
        deck=op.primary(x,ref['case']['fault'],cmd,1.,10.)
        print('socket_policy.py',index,variant,cut,us,init,cmd,flush=True)
        t,w=corners.solve(deck,nodes,us*1.e-6)
        pre=floor.check(deck,t,w)
        indicated=pickup(t,w,cmd,cut)
        actual=max(indicated.values())
        assert actual<cmd+bias.DELAY
        trials.append(dict(fixture=bias.fixture_hash(deck),samples=len(t),indicated_s=indicated,
               guess_s=cmd,seed_V=init,low_V=pre['hold_cap']['min_V']))
        err=floor.TARGET-pre['hold_cap']['min_V']
        if abs(err)>.0025:init-=err*np.exp((bias.FAULT-.05)/.8)
        elif abs(cmd-actual)<1.e-9:break
        cmd=actual
    else:raise ValueError(trials)
    assert 35.<=pre['hold_cap']['min_V']<=35.007 and pre['possible_with_cap_error']
    with patch.dict(loss.SCENARIOS,{'tested':(a,b)}),patch.object(loss,'fire',lambda t,w,h:pickup(t,w,h,cut)):
        obs=loss.reduce_trace(t,w,cmd,'tested',ref)
    assert abs(obs['opening_s']-max(obs['commands_s'].values())-.020)<1.e-10
    assert obs['primary_end_Arms']<.0001
    control.update(attempts=trials,prior=pre,observed=obs)
    pending=target.with_suffix('.pending')
    pending.write_text(json.dumps(control,indent=1,allow_nan=False)+'\n')
    pending.replace(target)
    return control


if __name__=='__main__':
    for job in sys.argv[2:]:
        case,pins,threshold,step=job.split(':')
        q=adapt(Path(sys.argv[1]),int(case),pins,int(threshold),35. if step=='preview' else float(step),step=='preview')
        if step=='preview':
            print(job,q['pin_uA'],q['common_uA'],q['source'])
        else:
            z=q['observed']
            print(job,z['opening_s'],[(k['plate100_W']['mean'],k['peak']['plate_W']) for k in z['sockets'].values()],flush=True)
