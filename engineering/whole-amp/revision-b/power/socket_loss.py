"""Move the existing 20 µA allowance to the EL34 pins in the recorded quiet fault fixture."""
from pathlib import Path
import sys
import json
import numpy as np

import bias_initial as earlier
import linear_trace as calc
import grid_paths as paths
from grid_paths import pulse_windows as pw
from bias_initial import bias,op
from rating_windows import E,read,sha

REF=E/'bias-quiet.json'
SCENARIOS={'bus':(0,0),'A':(20,0),'both':(10,10),'B':(0,20)}
PICKUPS={0,3,8,10,12}
SAMPLE=.00025


def circuit(folder,index,variant):
    """Bind the source to the previous commanded run before moving any current."""
    assert index in PICKUPS and variant in SCENARIOS
    ref=read(REF)['nominal'][index]
    x,case=earlier.source(folder,index,False)
    assert case['uF']==8. and ref['index']==index and ref['smooth']
    assert all(ref['case'][k]==v for k,v in case.items())
    cmd=max(ref['trip']['commands_s'].values())
    old=op.primary(x,case['fault'],cmd,1.,10.)
    assert bias.fixture_hash(old)==ref['observed']['hash']
    assert abs(ref['observed']['open_s']-cmd-bias.DELAY)<1.e-10
    paths.check_deck(x)
    if variant!='bus':
        a,b=SCENARIOS[variant]
        assert a+b==20
        new='\n'.join(f'Bpin_{leg} 0 EL34_G{leg} I={amount}u*min(1,max(0,-V(bias_grid)))'
                      for leg,amount in zip('AB',(a,b),strict=True) if amount)
        x=x.replace(paths.GATE,new)
        assert paths.GATE not in x and x.replace(new,paths.GATE)==op.idle_only((folder/f"warm-{case['line']}.cir").read_text())
    return x,ref,cmd


def source_files(folder,case):
    modules=(paths,op,op.transition,bias,bias.hold,pw,calc,earlier)
    return [Path(__file__),REF,E/'socket-paths.json',folder/f"basis-{case['line']}.cir",
        folder/f"warm-{case['line']}.cir"]+[Path(v.__file__) for v in modules]


def fire(t,w,when):
    times=np.arange(.6,when+.01,SAMPLE)
    voltage=np.interp(times,t,w['bias_out'])
    assert max(voltage[times<bias.FAULT-.001])<-30.05
    result={}
    for label,edge in (('A',-30.05),('B',-29.95)):
        hits=np.flatnonzero((times>=bias.FAULT)&(voltage>=edge))
        assert hits.size,('Repeat with a longer source monitor',edge,max(voltage))
        result[label]=float(times[hits[0]]+SAMPLE)
    return result


def run_trace(deck,end,step):
    nodes=tuple(dict.fromkeys(bias.SENSE+pw.nodes(deck)+(('tap_feed',) if 'R40 tap_feed' in deck else ())))
    try:
        t,w=bias.hold.traces(deck,end,step,nodes)
    finally:
        bias.hold.SP.cmd('remcirc')
    assert t[0]<1.e-6 and abs(t[-1]-end)<1.e-8 and np.all(np.diff(t)>0)
    assert max(np.diff(t))<step*1.0001 and all(np.isfinite(q).all() for q in w.values())
    return t,w


def cut(t,y,start,end):
    a=(t>start)&(t<end)
    return np.r_[start,t[a],end],np.r_[np.interp(start,t,y),y[a],np.interp(end,t,y)]


def reduce_trace(t,w,when,variant,ref):
    start=bias.FAULT
    opening=when+bias.DELAY
    requested=ref['verification'][1]['requested_V']
    error=max(abs(w[n][0]-v) for n,v in requested.items())
    assert error<.01
    check=fire(t,w,when)
    assert abs(max(check.values())-when)<1e-9
    def average(v,a,b):
        x,y=cut(t,v,a,b)
        return float(np.trapezoid(y,x)/(b-a))
    q=w['bias_grid']
    def one(side,inject):
        k=w['k_'+side]
        pin=w['el34_g'+side]
        a,s,g=w['ot_p'+side]-k,w['el34_s'+side]-k,pin-k
        ia,i2,i1=pw.currents(a,s,g)
        plate=a*ia
        screen=s*i2
        ik=ia+i2+i1
        sense=w['sense_'+side]
        feed=(w['p'+side+'_w']-w['ot_p'+side])/90.52235
        stopper=(w['grid_'+side+'_feed']-pin)/1500.
        source=inject*1.e-6*np.clip(-q,0.,1.)
        err=stopper+source-i1
        names=dict(JP027_1_V=w['bias_out'],JP027_2_V=q,storage_V=w['hold_cap'],B_main_V=w['b_main'],
                   screen_source_V=w['screen_limited'],plate_to_K_V=a,screen_to_K_V=s,
                   cathode_V=k,pin5_V=pin,grid_to_K_V=g,injection_uA=source*1e6,shunt_A=sense,
                   plate_W=plate,screen_W=screen,cathode_A=ik)
        def point(time):
            return dict(time_s=float(time),**{n:float(np.interp(time,t,val)) for n,val in names.items()})
        xx,yy=cut(t,plate,start,t[-1])
        peak=point(xx[np.argmax(yy)])
        top=calc.window(t,plate,start,t[-1])
        right=top['end_s']
        left=right-top['width_s']
        def slope(v):return float(np.diff(np.interp([left,right],t,v))[0]/(right-left))
        errors=dict(plate_A=average(feed-ia,left,right)-(8.4e-12*slope(a)+1.1e-12*slope(a-g)),
            grid_A=average(err,left,right)-(15.4e-12*slope(g)+1.1e-12*slope(g-a)),
            shunt_A=average(sense-ik,left,right)-(8.4e-12*slope(a)+15.4e-12*slope(g)))
        assert abs(average(plate,left,right)-top['mean'])<1.e-6
        assert max(abs(z) for z in errors.values())<2.e-5,errors
        return dict(before_W=average(plate,start-.1,start),before_drift_W=average(plate,start-.1,start)-average(plate,start-.2,start-.1),
            before_shift_V=average(pin-q,start-.1,start),command=point(when),opening=point(opening),
            peak=peak,plate100_W=top,screen100_W=calc.window(t,screen,start,t[-1]),
            cathode100_A=calc.window(t,ik,start,t[-1]),deviation=errors,above25=calc.exceed(xx,yy,25.),
            peak_grid_to_K_V=float(max(g[t>=start])),peak_shunt_A=float(max(sense[t>=start])),
            final100_W=average(plate,t[-1]-.1,t[-1]))
    parts={k:one(k,amp) for k,amp in zip('ab',SCENARIOS[variant],strict=True)}
    return dict(samples=len(t),initial_error_V=float(error),commands_s=check,opening_s=opening,
        last_s=float(t[-1]),B_end_V=float(w['b_main'][-1]),protected_end_V=float(q[-1]),
        primary_end_Arms=average(w['primary_A']**2,t[-1]-.1,t[-1])**.5,sockets=parts)

def study(folder,index,variant,step_us,preview=False):
    x,ref,when=circuit(folder,index,variant)
    case=ref['case']
    assert step_us in (35.,17.5,8.75)
    data=dict(variant=variant,case_index=index,step_us=step_us,reference=ref['observed']['hash'],
        hashes={v.name:sha(v) for v in source_files(folder,case)},line_V=case['line'],fault=case['fault'],
        hardware_verified=False,release=False,allocation_uA=SCENARIOS[variant],
        scope='Warm quiet model. Common and local external current sources are hypotheses. Input buffer removed. Independent monitor and finite transition. No trip setting, physical thermal limit, recharge, restart or component acceptance follows.')
    name=E/f'pin-loss-{index}-{variant}-{step_us:g}.json'
    if preview:return data
    if name.is_file():
        old=read(name)
        assert all(old[k]==v for k,v in json.loads(json.dumps(data)).items()),name
        return old
    # Use the original command only as a starting guess. Before primary release
    # it cannot alter the sensed crossing. Recompute and repeat if the sample moves.
    attempts=[]
    for _ in range(3):
        deck=op.primary(x,case['fault'],when,1.,10.)
        print('socket_loss.py',index,variant,step_us,'command',when,flush=True)
        t,w=run_trace(deck,case.get('end',1.8),step_us*1.e-6)
        commands=fire(t,w,when)
        actual=max(commands.values())
        assert actual<when+bias.DELAY
        attempts.append(dict(guess_s=when,indicated=commands,deck=bias.fixture_hash(deck),samples=len(t)))
        if abs(actual-when)<1.e-9:break
        when=actual
    else:raise AssertionError('No consistent command')
    obs=reduce_trace(t,w,when,variant,ref)
    if variant=='bus' and step_us==35:
        assert attempts[-1]['deck']==data['reference']
        assert max(abs(obs['sockets'][k]['plate100_W']['mean']-ref['observed']['tubes'][k]['plate_W']['mean100_max_after']) for k in 'ab')<.1
    data.update(attempts=attempts,observed=obs)
    tmp=name.with_suffix('.pending')
    tmp.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    tmp.replace(name)
    return data


if __name__=='__main__':
    calc.self_test()
    for task in sys.argv[2:]:
        i,which,dt=task.split(':')
        v=study(Path(sys.argv[1]),int(i),which,float(dt))
        print(task,[(s['plate100_W']['mean'],s['peak']['plate_W']) for s in v['observed']['sockets'].values()],flush=True)
