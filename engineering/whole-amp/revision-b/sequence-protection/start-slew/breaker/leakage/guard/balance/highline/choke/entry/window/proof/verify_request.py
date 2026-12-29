"""Replay stale buffers, direct windows and complete histories, including two starts ago."""
from collections import Counter
import verify_counters
from terminal_frames import *
from request_code import LAST
from live_cycle import in_band

def code_check():
    # The expected pairs differ in both slots when one bit differs.
    assert all(not (in_band(tuple(uv),tuple(ma),12)and in_band(tuple(uv),tuple(ma),24))
        for uv,ma in [([16.,16.],[12.,12.]),([32.,32.],[24.,24.])])
    assert 1.05*20<.95*28.31 and 1.04*12<.96*24
    changes=[]
    for j in range(32):
        count=LAST^(1<<j)
        different=[i for i,(x,y)in enumerate(zip(levels(count),levels(LAST)))if x!=y]
        assert different==[2*j,2*j+1]
        changes.append(different)
    return changes

def fault_check(row):
    n=row['cycle']
    ok=stream(row)
    active=Status(n)
    def reject(trial,**args):
        assert not play(n,trial,**args)
    faults=Counter()
    for i in range(70):
        reject(ok[:i]+ok[i+1:])
        reject(ok[:i+1]+ok[i:])
        faults['length']+=2
        for key in vars(active):
            reject(ok,failure=(i,replace(active,**{key:n-1 if key=='epoch'else False})))
            faults['status']+=1
        for side in range(2):
            def replace_one(x):
                trial=ok.copy()
                trial[i]=tuple(x if side==j else h for j,h in enumerate(ok[i]))
                reject(trial)
            c=ok[i][side]
            replace_one(ok[i][1-side])
            faults['identity']+=1
            for feed in ('buffer','direct'):
                s=getattr(c,feed)
                for err in (dict(cleared=False),dict(count=2),dict(count=0),dict(low_ready=False),
                            dict(overrun=True),dict(counter=n-1),dict(index=i-1),
                            dict(end_us=s.end_us-1),dict(voltage=(1.,float('nan'))),
                            dict(current=(1.,-1.))):
                    replace_one(replace(c,**{feed:replace(s,**err)}))
                    faults[feed]+=1
    for key in vars(active):
        reject(ok,failure=(70,replace(active,**{key:n-1 if key=='epoch'else False})))
        faults['status']+=1
    for opt in [(False,True,True,33000),(True,False,True,33000),(True,True,False,33000),
                (True,True,True,32999),(True,True,True,34001)]:
        reject(ok,transfer=opt)
        faults['transfer']+=1
    assert play(n,ok,transfer=(True,True,True,34000))
    return faults

def check():
    rows=records()
    assert len(rows)==296
    base=summarize({k:rows[k]for k in CASES[:272]})
    extra=summarize({k:rows[k]for k in CASES[272:]})
    assert (base['accepted'],base['blocked'],extra['accepted'],extra['blocked'])==(32,240,24,0)
    strikes=Counter()
    prior=[]
    for (n,i),v in rows.items():
        if i>=8:continue
        for target in sorted({c for c,k in rows}):
            if target<=n:continue
            raw=stream(v,target)
            assert not play(target,raw)
            strikes['entire_relabel']+=1
            if n in (1,2) and target==n+2:
                # Original alternating code would accept all five preamble levels.
                for slot,(a,b) in enumerate(zip(raw,stream(rows[(target,i)]))):
                    if slot>=5:break
                    deadline,lev=tuple(expected(target))[slot]
                    assert a[0].buffer.valid(target,slot,deadline,lev)
                prior.append((n,target,i))
            for name in ('buffer','direct'):
                # Attempt a stale conversion with the other measurement still valid.
                actual=stream(rows[(target,0)])
                mixed=[tuple(replace(x,**{name:getattr(y,name)})for x,y in zip(l,r))for l,r in zip(actual,raw)]
                assert not play(target,mixed)
                strikes[name]+=1
    assert len(prior)==16
    controls=fault_check(rows[(3,0)])+fault_check(rows[(4,7)])
    for prev,new in [(None,1),(-1,0),(LAST,0),(14,14),(20,19),(24,26),(LAST,LAST+1)]:
        g=Request(prev)
        assert not g.begin(new,Status(new))
        controls['retained']+=1
    g=Request(0)
    for n in (1,2,3,4):
        status=Status(n)
        assert g.begin(n,status)
        if n==2:
            assert not g.clock(status,stream(rows[(n,0)])[2])
            assert not g.begin(n,status)
            continue
        for pair in stream(rows[(n,0)]):assert g.clock(status,pair)
        assert g.transfer(status,True,True,True,33000)
    retained=verify_counters.run(rows)
    return dict(retained=retained,initial=base,additional=extra,stale=strikes,blocked_two_back=prior,
        input_faults=controls,bit_tests=code_check(),rollback_uncontained=retained["common_rollback_not_detected"],
        hardware=False,fabrication=False,release=False)

if __name__=='__main__':
    assert __debug__
    results=check()
    f=E/'request-checks.json'
    out=json.dumps(results,sort_keys=True,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:f.write_text(out)
    assert f.read_text()==out
    print('inputs',sum(results['input_faults'].values()),'replays',results['stale'])
    print(results['initial'],results['additional'],results['retained'])
