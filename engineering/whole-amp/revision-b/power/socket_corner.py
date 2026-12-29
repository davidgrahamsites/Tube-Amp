"""Run local grid current with the 78.4 kΩ guard, selected screen range and actual reserve history."""
from pathlib import Path
from copy import deepcopy
import re
import sys
import json
import numpy as np
import socket_loss as loss
import bias_floor as floor
from socket_loss import E,op,bias,sha,read

HOLD=E/'bias-floor.json'
GUARD=E/'guard-power.json'
MODES={'ref':(1874.,220000.,1500.,False),'hot':(1726.,222200.,1515.,False),
       'low':(1726.,222200.,1515.,True)}


def make(folder,index,variant,mode):
    x,history,command=loss.circuit(folder,index,variant)
    ref=deepcopy(history)
    case=ref['case']
    rs,rg,rstop,low=MODES[mode]
    data=read(GUARD)['eight_at_375_with_100uA']
    assert data['nominal_ohm']*(1.-data['tolerance'])==78400
    assert x.count('/86100')==3 and 'Boldmonitor b_screen 0 I=max(0,V(b_screen)-8)/76950' in x
    x=x.replace('/86100','/78400')
    # Keep the original 1.5 kΩ section as the current probe. Place the 15 Ω
    # tolerance increment in series without adding an electrical connection at the tap.
    for i,leg in enumerate('AB'):
        feed=f'GRID_{leg}_FEED'
        assert x.count(feed)==3
        stop=f'R{36+i} {feed} EL34_G{leg} 1500.0'
        assert x.splitlines().count(stop)==1
        old=f'R{33+i} {feed} bias_grid 220000.0'
        screen=f'R{41+i} screen_limited EL34_S{leg} 1874'
        assert x.splitlines().count(old)==x.splitlines().count(screen)==1
        x=x.replace(screen,screen[:-4]+str(int(rs)))
        x=x.replace(old,old.replace('220000.0',str(rg)))
        if rstop>1500:
            board=f'BOARD_{leg}_FEED'
            x=x.replace(feed,board).replace(stop.replace(feed,board),
                       f'Rinc_{leg} {board} {feed} {rstop-1500:g}\n'+stop)
            assert x.count(board)==3 and x.count(feed)==2
        assert x.splitlines().count(stop)==1
    if low:
        seed=next(z for z in read(HOLD)['rows'] if z['key']['index']==index and z['key']['case']['step']==35e-6)
        command=max(seed['trip']['commands_s'].values())
        init=seed['advancing_seed_V']
        assert -36<init<-30
    else:
        init=ref['verification'][1]['requested_V']['hold_cap']
    nodes=tuple(dict.fromkeys(bias.SENSE+('grid_a_feed','grid_b_feed','sense_a','sense_b')+
                ('p440','proof_shunt','fallback_ma','old_monitor_ma')+
                (('tap_feed',) if 'R40 tap_feed' in x else ())))
    return x,ref,command,init,nodes


def solve(deck,nodes,step):
    try:t,w=bias.hold.traces(deck,1.8,step,nodes)
    finally:bias.hold.SP.cmd('remcirc')
    assert t[0]<1e-6 and abs(t[-1]-1.8)<1.e-8 and np.all(np.diff(t)>0)
    assert np.max(np.diff(t))<step*1.00001 and all(np.isfinite(v).all() for v in w.values())
    for key,drop,r in [('fallback_ma',10,78.4),('old_monitor_ma',8,76.95)]:
        assert max(abs(np.maximum(w['b_screen']-drop,0)-r*w[key]))<.001
    return t,w


def history(folder,index,variant,mode,step_us):
    x,ref,cmd,init,nodes=make(folder,index,variant,mode)
    assert step_us in (35.,17.5,8.75)
    seed=ref['verification'][1]['requested_V']
    files=loss.source_files(folder,ref['case'])+[GUARD,HOLD,Path(__file__),Path(loss.__file__),
        Path(floor.__file__),Path(floor.threshold.__file__)]
    rs,rg,stop,low=MODES[mode]
    out=dict(variant=variant,case_index=index,mode=mode,step_us=step_us,reference=ref['observed']['hash'],
        line_V=ref['case']['line'],fault=ref['case']['fault'],hardware_verified=False,release=False,
        allocation_uA=list(loss.SCENARIOS[variant]),hashes={v.name:sha(v) for v in files},
        parts_ohm=dict(guard=78400,screen=rs,grid_return=rg,grid_stopper=stop),
        scope='Warm quiet sensitivity. External current kept at 20 µA total for negative bias below −1 V. Upper initial grid resistance and lower screen range in hot and low cases. Low cases target a reserve near the physical proof limit over the last 50 ms before failure. No component or startup approval. No magnetic or thermal validation.')
    name=E/f'pin-corner-{index}-{variant}-{mode}-{step_us:g}.json'
    if name.exists():
        old=read(name)
        assert all(old[k]==v for k,v in out.items())
        return old
    attempts=[]
    for i in range(6):
        if low:
            src,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={init:.12f}',x)
            assert n==1
            seed['hold_cap']=init
        else:src=x
        deck=op.primary(src,ref['case']['fault'],cmd,1.,10.)
        print('socket_corner.py',index,variant,mode,step_us,init,cmd,flush=True)
        t,w=solve(deck,nodes,step_us*1.e-6)
        guess=loss.fire(t,w,cmd)
        actual=max(guess.values())
        assert actual<cmd+bias.DELAY
        start=floor.check(deck,t,w)
        attempts.append(dict(guess_s=cmd,sensed=guess,deck=bias.fixture_hash(deck),samples=len(t),initial_V=init,
           first_error_V=start['ic_error_V'],low_reserve_V=start['hold_cap']['min_V']))
        error=floor.TARGET-start['hold_cap']['min_V']
        if low and abs(error)>.0025:
            init-=error*np.exp((bias.FAULT-.05)/.8)
        elif abs(actual-cmd)<1.e-9:break
        cmd=actual
    else:raise ValueError(attempts)
    if low:
        assert start['possible_with_cap_error'] and 35<=start['hold_cap']['min_V']<=35.007,start
    row=loss.reduce_trace(t,w,cmd,variant,ref)
    assert abs(max(row['commands_s'].values())-row['opening_s']+bias.DELAY)<1.e-9
    out.update(attempts=attempts,prior=start,observed=row)
    pending=name.with_suffix('.pending')
    pending.write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    pending.replace(name)
    return out


if __name__=='__main__':
    for task in sys.argv[2:]:
        i,which,model,dt=task.split(':')
        if dt=='preview':
            x,h,c,initial,nodes=make(Path(sys.argv[1]),int(i),which,model)
            y=op.primary(x,h['case']['fault'],c,1.,10.)
            print(task,initial,bias.fixture_hash(y),flush=True)
            continue
        v=history(Path(sys.argv[1]),int(i),which,model,float(dt))
        print(task,[(s['plate100_W']['mean'],s['peak']['plate_W']) for s in v['observed']['sockets'].values()],flush=True)
