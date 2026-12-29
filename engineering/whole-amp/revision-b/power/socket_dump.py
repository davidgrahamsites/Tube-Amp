"""Trial only. Compare an additional latched screen-dump request during an armed bias fault."""
from pathlib import Path
from unittest.mock import patch
import numpy as np
import re
import sys
import json
import socket_policy as proposal
import screen_limits as limits
from socket_policy import E,corners,loss,op,bias,read,sha,floor

TIMES={'fast':(25.780e-6,1620,1944,1.95),'slow':(.002,1620,1944,1.95),
       'current':(25.780e-6,1380,1656,0.)}


def previous(i,cut,dt):
    assert i in (3,12) and cut in (30,34)
    return E/(f'pin-corner-{i}-A-low-{dt:g}.json' if cut==30 else f'pin-policy-{i}-one-{cut}-{dt:g}.json')


def build(src,timing,at):
    delay,r1,r2,drop=TIMES[timing]
    assert (r1,r2) in limits.DUMPS and drop in (0.,limits.SCR)
    before='Rdumpoff screen_mon scr_off 3300'
    assert src.splitlines().count(before)==1
    assert src.splitlines().count('Bscrleak scr_off 0 I=100u*min(1,max(0,V(scr_off)))')==1
    # Add a sustained command. The behavioral element approximates a unidirectional
    # on-state branch. Keep the old 100 µA parallel leakage term in every run.
    begin=at+delay-1e-6
    insert=f"""Rdump1 screen_mon dump_middle {r1}
Rdump2 dump_middle scr_off {r2}
Vrequest dump_on 0 PWL(0 0 {begin} 0 {at+delay} 1)
Bauxdump scr_off 0 I=max(0,V(scr_off)-{drop})*V(dump_on)/.1"""
    result=src.replace(before,insert)
    assert result.replace(insert,before)==src and result.count('Vrequest ')==1
    return result


def dissipation(t,w,at,timing):
    delay,r1,r2,drop=TIMES[timing]
    real=(w['screen_mon']-w['scr_off'])/(r1+r2)
    gate=np.clip(w['dump_on'],0.,1.)
    device=real-100.e-6*np.clip(w['scr_off'],0.,1.)
    calc=np.maximum(w['scr_off']-drop,0.)*gate/.1
    on=t>=at+delay+2e-6
    assert max(abs(gate[on]-1))<1.e-6
    assert max(abs(real-(w['dump_middle']-w['scr_off'])/r2))<1.e-5
    assert max(device[on])>.04 and max(abs(device[on]-calc[on]))<.002
    start=at+delay
    def stat(u):
        x,y=loss.cut(t,u,start,t[-1])
        return dict(maximum_W=float(max(y)),minimum_W=float(min(y)),signed_J=float(np.trapezoid(y,x)))
    def first(mask):
        q=np.flatnonzero(on&mask)
        return float(t[q[0]]) if q.size else None
    feed={}
    for side in 'ab':
        v=w['screen_limited']-w['el34_s'+side]
        feed[side]=stat(v**2/1726.)
    return dict(start_s=start,end_s=float(t[-1]),reference_V=drop,first_below_5mA_s=first(device<.005),
         first_below_6mA_s=first(device<.006),minimum_scr_A=float(min(device[on])),
         maximum_scr_A=float(max(device[on])),model_current_difference_A=float(max(abs(device[on]-calc[on]))),
         scr_V_initial=float(np.interp(at,t,w['scr_off'])),bank_end_V=float(w['b_main'][-1]),
         feeds=feed,dump_1=stat(real**2*r1),dump_2=stat(real**2*r2),
         scr=stat(w['scr_off']*device),pass_element=stat(w['pass_heat']),
         screen_monitor_V=[float(min(w['screen_mon'][on])),float(max(w['screen_mon'][on]))])


def study(folder,i,cut,timing,dt,preview=False):
    old=previous(i,cut,dt)
    control=read(old)
    assert control['step_us']==dt and control['case_index']==i and not control['release']
    mode='A' if cut==30 else 'bus'
    src,ref,_,_,nodes=corners.make(folder,i,mode,'low')
    if cut==34:src=proposal.allocate(src,'one')
    v=control['prior']['first_ic_V']['hold_cap']
    seed=control['attempts'][-1]
    init=seed['initial_V'] if cut==30 else seed['seed_V']
    assert abs(v-init)<.01
    ref['verification'][1]['requested_V']['hold_cap']=init
    src,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={init:.12f}',src)
    assert n==1
    cmd=max(control['observed']['commands_s'].values())
    baseline=op.primary(src,ref['case']['fault'],cmd,1.,10.)
    assert bias.fixture_hash(baseline)==(seed['deck'] if cut==30 else seed['fixture'])
    x=build(baseline,timing,cmd)
    files=[Path(__file__),Path(proposal.__file__),Path(limits.__file__),old]
    base=dict(case_index=i,line_V=242,cut_V=cut,timing=timing,step_us=dt,enabled_s=TIMES[timing][0],
        reference=bias.fixture_hash(baseline),fixture=bias.fixture_hash(x),fault=ref['case']['fault'],
        parts=list(TIMES[timing][1:]),hashes={p.name:sha(p) for p in files},upstream=control['hashes'],
        release=False,hardware_verified=False,
        scope='Proposed additional request at the main bias decision. Independent monitor retained. Sustained ideal conductance with a forward drop. No latch, pulse energy, contact, gate supply, thermal or turn-off qualification. Energy covers only the recorded interval. No hardware or threshold change follows.')
    if preview:return base
    file=E/f'pin-dump-{i}-{cut}-{timing}-{dt:g}.json'
    if file.exists():
        row=read(file)
        assert all(row[k]==v for k,v in base.items())
        return row
    print('socket_dump.py',i,cut,timing,dt,cmd,flush=True)
    fields=nodes+('scr_off','dump_middle','dump_on','pass_heat')
    attempts=[]
    guess=cmd
    for rel in (.001,.0005,.00025):
        for _ in range(3):
            raw=build(op.primary(src,ref['case']['fault'],cmd,1.,10.),timing,cmd)
            x=raw if rel==.0005 else raw.replace('.end\n',f'.options reltol={rel}\n.end\n')
            record=dict(reltol=rel,fixture=bias.fixture_hash(x),command_s=cmd)
            attempts.append(record)
            try:t,w=corners.solve(x,fields,dt*1e-6)
            except bias.IncompleteTransient as exc:
                record.update(incomplete=str(exc)[:450])
                print('Independent solver control',i,cut,timing,dt,rel,record['incomplete'][:95],flush=True)
                break
            pre=floor.check(x,t,w)
            assert pre['possible_with_cap_error'] and 35.<=pre['hold_cap']['min_V']<=35.007
            trip=proposal.pickup(t,w,cmd,cut)
            record.update(samples=len(t),sensed=trip)
            if abs(max(trip.values())-cmd)<1e-9:break
            cmd=max(trip.values())
        if 'sensed' in record and abs(record['command_s']-max(record['sensed'].values()))<1e-9:break
        cmd=guess
    else:
        (E/f'pin-dump-{i}-{cut}-{timing}-{dt:g}-failed.json').write_text(json.dumps(dict(**base,attempts=attempts),indent=1)+'\n')
        raise ValueError('No complete consistent capture')
    base.update(attempts=attempts,solved_fixture=record['fixture'],solved_reltol=rel)
    with patch.object(loss,'fire',lambda t,w,h:proposal.pickup(t,w,h,cut)):
        obs=loss.reduce_trace(t,w,cmd,'A',ref)
    heat=dissipation(t,w,cmd,timing)
    earlier=control['observed']['sockets']['a']
    base.update(prior=pre,observed=obs,dump=heat,original_peak_W=earlier['peak']['plate_W'],
             original_mean100_W=earlier['plate100_W']['mean'])
    f=file.with_suffix('.pending')
    f.write_text(json.dumps(base,indent=1,allow_nan=False)+'\n')
    f.replace(file)
    return base


if __name__=='__main__':
    for spec in sys.argv[2:]:
        i,cut,timing,step=spec.split(':')
        p=study(Path(sys.argv[1]),int(i),int(cut),timing,float(step.rstrip('P')),step.endswith('P'))
        if step.endswith('P'):
            print(spec,p['fixture'])
        else:
            q=p['observed']['sockets']['a']
            print(spec,q['plate100_W']['mean'],q['peak']['plate_W'],p['dump']['minimum_scr_A'],flush=True)
