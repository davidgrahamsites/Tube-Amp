"""Check the fixed-time variables against the previous two decisions and the independent analog readings."""
from collections import Counter
import json
import active as act
import timing as t
import confirm
import relay_load

def read(path):
    return json.loads(path.read_bytes())


def limit(rows):
    out={}
    for k in ('A','V'):
        v,key,n,stage=min((x,key,i,j)for i,d in rows for j,b in enumerate(d)
                     for key,x in b['margins'].items()if key.endswith('_'+k))
        out[k]=dict(value=v,check=key,index=n,stage=stage)
    return out

def stress(reports):
    def pick(k,i):
        return {u:max(d[k][i][u]for d in reports)for u in reports[0][k][i]}
    for d in reports:
        for v in d['contacts']:
            assert v['pre_V']*v['post_A']==v['limit_W']<200
            assert v['pre_V']<200 and v['post_A']<3
    return {k:[pick(k,i)for i in range(3)]for k in ('contacts','resistors')}

def fixed_passive(option):
    votes=[];duties=[];misses=[];peaks=[];blocked=0
    for i,args in enumerate(t.ALL[option]):
        row=read(t.path(option,i))
        v=t.verify(row,args,option)
        if args[3]=='playing_load':
            assert not v[0]['possible']
            blocked+=1
            continue
        votes.append((i,v))
        duties.append(row['duty'])
        peaks.append(row['peak_A'])
        if not all(q['always']for q in v):
            misses.append(dict(index=i,case=args,miss=[(j,k,w)for j,x in enumerate(v)
                          for k,w in x['margins'].items()if w<=0]))
    assert len(misses)==(0 if option=='fixed' else 8)
    assert len(votes)==48 and blocked==16 and max(peaks)<.15
    return dict(count=len(votes)+blocked,blocked=blocked,misses=misses,
                peak_A=max(peaks),limits=limit(votes),stress=stress(duties))


def full():
    bank=act.e.simulate.boot.cold.startup501.mains.startup.m.bank
    reports=[];votes=[];duty=[];delta=Counter()
    for i,(_,spec)in enumerate(act.ALL['fixed']):
        row=read(act.path('fixed',i))
        margin=act.check_hash('fixed',i,row)
        actual=act.vote(row)
        assert all(v['always']for v in actual)
        votes.append((i,actual))
        result=row['result'];assert result['limits_met']and result['charge_screen']
        assert result['max_A']<.15 and result['above_150mA_s']==0
        q=row['sampler']
        for label,expected in [('original',[True,False]),('specified',[True,True])]:
            pair=q[label]
            assert pair['ratios']==[bank.decide(m,j,1.)for j,m in enumerate(pair['marks'])]
            assert [r['always']for r in pair['ratios']]==expected
        # At 3.00 s the two sampled marks must match. They test different states.
        assert q['original']['marks'][1]==q['specified']['marks'][0]
        from itertools import product
        for stage,nominal,native in zip(('first','final'),q['specified']['marks'],
                                        row['observed']['permission'][3:]):
            for key,x in nominal.items():
                gap=abs(native[key]-x)
                delta[key]=max(gap,delta[key])
            # Bound every combination of native and resampled voltage, current
            # and half-cycle extrema. All must meet the original component budgets.
            assert set(nominal)=={'peak_A','small_half_A','peak_V'}
            for data in product(*((nominal[k],native[k])for k in nominal)):
                trial=dict(zip(nominal,data))
                assert t.gate.check(trial,stage)['always']
                assert bank.decide(trial,int(stage=='final'),1.)['always']
        reports.append(dict(case=spec,peak_A=result['max_A'],margin_mV=margin))
        duty.append(row['observed']['entry'])
    assert len(reports)==20
    return dict(cases=reports,limits=limit(votes),stress=stress(duty),max_difference=delta,paired_limits=20*2*8)

def independent(k):
    votes=[];blocked=0;peaks=[];failures=[];early=[]
    for i,z in enumerate(confirm.ALL[k]):
        r=read(confirm.path(k,i))
        confirm.check_hash(k,i,r)
        marks=r['marks'][-1:]if k=='loss' else r['marks'][1:]
        v=[t.gate.check(m,s)for m,s in zip(marks,('delayed','confirm'))]
        if k=='front':
            assert [round(m['time_s'],6)for m in marks]==[1.1,1.16]
        good=z[3]=='muted_idle' if k=='loss' else z[-1]=='normal'
        peak=r['peak_A' if k=='loss' else 'L1_A']
        if good:
            assert all(m['always']for m in v)and peak<.15
            for mark,stage in zip(marks,('delayed','confirm')):
                for kw in [dict(current_scale=.5),dict(sensor=.5),dict(current_scale=0),dict(sensor=0)]:
                    assert not t.gate.check(mark,stage,**kw)['possible']
            votes.append((i,v));peaks.append(peak)
        else:
            index=next(j for j,m in enumerate(v) if not m['possible'])
            assert index==(1 if k=='front' and z[-1]=='open' else 0)
            blocked+=1
            failures.append(dict(index=i,case=z,rejected=index,peak_A=peak))
            if peak>.15:early.append(dict(index=i,at_s=r['at_s'],peak_A=peak))
    if k=='front':
        assert len(early)==22 and sum(row['at_s']<t.EDGE for row in early)==18
        assert [x['index']for x in early if x['at_s']>=t.EDGE]==[70,79,88,97]
        assert all(confirm.ALL[k][x['index']][-1]=='missing' and x['at_s']>1.106
                   for x in early if x['at_s']>=t.EDGE)
    else:assert not early
    assert len(votes)==64 and blocked==dict(front=36,loss=64)[k]
    return dict(normal=len(votes),blocked=blocked,peak_A=max(peaks),faults=failures,
                over_150mA=early,limits=limit(votes))


def review():
    return dict(passive={k:fixed_passive(k) for k in t.OPTIONS},full=full(),
                independent={k:independent(k) for k in confirm.ALL},
                relay=relay_load.budget(),issued=False,hardware=False,verified_interlock=False)


if __name__=='__main__':
    import sys
    assert __debug__
    data=review()
    report=json.dumps(data,allow_nan=False,sort_keys=True,indent=1)+'\n'
    name=t.E/'summary.json'
    if sys.argv[1:]==['--save']:name.write_text(report)
    assert name.read_text()==report
    print('Schedules 192. Active 20. Independent 228.')
    print('Largest differences',data['full']['max_difference'])
    for k,q in data['independent'].items():
        print(k,q['normal'],q['blocked'],q['peak_A'],len(q['over_150mA']))
