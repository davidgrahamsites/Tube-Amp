"""Replay the 33.1 ms reading decision and the unchanged full-start limits."""
from contextlib import contextmanager
import live_trial as live
import joint_trial as j
import verify_joint as replay
from live_trial import path,check,E,sys,json,patch,controlled
import switch_test as switches
from collections import Counter

def full(partial=False):
    trials=[]
    for i in range(20):
        if partial and not path(i).exists():continue
        x=json.loads(path(i).read_bytes())
        before=json.loads(j.path(i).read_bytes())
        margin=check(i,x)
        dt=x['result']['max_dt']*1e9
        assert margin>0 and dt<200
        t=x['conditional']
        assert t['permits']==[1.,1.] and t['rec']['command_off']
        trials.append(dict(index=i,name=j.loaded.SPEC[i][0],margin_mV=margin,
            peak_A=x['result']['max_A'],pilot_step_ns=dt,method=x['method'],
            pilot_delta_mV=margin-j.check(i,before),
            current_delta_mA=1.e3*(x['result']['max_A']-before['result']['max_A'])))
    if partial:return trials
    assert len(trials)==20
    original=j.joined
    @contextmanager
    def wrap(i):
        with controlled(),original(i):
            yield
    with patch.object(j,'joined',wrap),patch.object(j,'path',path):
        runs=replay.replay()
    # This version has a software decision in the active simulation.
    # It still has no automatically operated physical disconnect circuit.
    return dict(replay=runs,changes=trials,starts=20,highest_step_ns=max(x['pilot_step_ns']for x in trials),
        change_mA=max(trials,key=lambda x:abs(x['current_delta_mA']))['current_delta_mA'],
        software_permission=True,physical_interlock=False,approval=False)

def matrix(partial=False):
    cases=Counter()
    line_count=Counter()
    misses=[]
    ok=[]
    failures=[]
    for i,settings in enumerate(switches.CASES):
        if partial and not switches.path(i).exists():continue
        data=json.loads(switches.path(i).read_bytes())
        start=switches.check(i,data)
        line,n,idx,mode=settings
        label=switches.code.t.specs[idx][0] if mode=='normal'else mode
        line_count[line]+=1
        cases[label]+=1
        (ok if start else failures).append(data)
        if not start and data['trial']['line_peak_V']>=1.e-6:misses.append(i)
        assert not (label.startswith('weld_') and sum(data['trial']['permits'])!=1)
    if partial:return len(ok),len(failures)
    assert not misses and len(ok)==16 and len(failures)==336
    assert all(cases[x]==8 for x in switches.RECORD)
    assert len(cases)==14+15 and all(cases[x]==16 for x in cases if x not in switches.RECORD)
    return dict(cases=cases,voltage=sorted(line_count.items()),started=len(ok),rejected=len(failures),
        wrong=misses,max_leak_V=max(r['trial']['line_peak_V']for r in failures),
        max_choke_A=max(r['choke']for r in failures),max_bank_V=max(r['bank']for r in failures),
        min_available_V=min(r['trial']['available_V']for r in ok+failures),
        timer_s=[switches.PAUSE/1.e6,switches.ENABLE/1.e6,.066],
        hardware=False,common_rollback_detected=False)

if __name__=='__main__':
    assert __debug__
    if sys.argv[1:]==['--partial']:
        starts=full(True)
        print('Long runs',len(starts),[row['index']for row in starts])
        print('Short runs',matrix(True))
    else:
        for name,fn in [('switch',matrix),('live',full)]:
            review=fn()
            target=E/(name+'-review.json')
            s=json.dumps(review,allow_nan=False,indent=1,sort_keys=True)+'\n'
            if sys.argv[1:]==['--save']:target.write_text(s)
            assert target.read_text()==s
            print(name,{k:v for k,v in review.items()if k not in ('changes','replay')})
            if name=='live':
                print('Model',{k:v for k,v in review['replay'].items()if k not in ('cases','startup')})
