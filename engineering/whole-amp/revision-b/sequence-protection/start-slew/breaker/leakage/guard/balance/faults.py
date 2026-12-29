"""Recreate each ngspice input and verify the scores and parameter identities."""
import proportional as pr
from proportional import w,cases,timer,extend
from pilot import E,ok,deck
import hashlib,json,sys
def rows(name):
    z=sum([json.loads(f.read_text()) for f in sorted(E.glob(name+'-?.json'))],[])
    return sorted(z,key=lambda x:x['case'])
def norm(p):
    return {k:v for k,v in p.items() if k not in ('solver','step')}
def inspect(group,plan,builder):
    z=rows(group)
    assert len(z)==len(plan),(group,len(z),len(plan))
    for n,(r,(i,g,p)) in enumerate(zip(z,plan)):
        assert (n,i,g)==(r['case'],r['id'],r['kind'])
        assert norm(p)==norm(r['p']) and r['p'].get('step',100)<=p.get('step',100)
        assert r['hash']==hashlib.sha256(builder(r['p']).encode()).hexdigest(),(group,n)
        assert abs(r['error_C'])<1e-9 and r['held']>.95 and r['min_gate']>8 and r['before_V']>8
        assert r['step_s']<=1.001e-9*r['p'].get('step',100) and r['end_s']>=.00059999
    return z
def score(z):
    good=[x for x in z if ok(x)]
    return dict(n=len(z),passed=len(good),miss=[x['case'] for x in z if not ok(x)],
          last_us=max(x['feed_us'] for x in good),highest_uA=max(x['worst_uA']for x in good),
          highest_V=max(x['peak_V']for x in z),resistor_V=max(x.get('peak_drop_V',0)for x in z),
          resistor_uJ=max(x.get('energy_J',0)for x in z)*1e6,
          prior_W=max(x.get('prior_W',0) for x in z),retried=sum(bool(x['errors'])for x in z),
          discarded=sum(len(x['errors']) for x in z))
def summary():
    prev={}
    for g in ('full','timing','margin'):prev[g]=score(inspect(g,list(cases.cases(g)),deck))
    for g in ('checked','lag','jam','controls','series'):prev[g]=score(inspect(g,list(w.plan(g)),w.deck))
    prev['clock']=score(inspect('clock',list(timer.plan()),timer.deck))
    prev['extra']=score(inspect('extra',list(extend.family()),w.deck))
    assert prev['margin']['miss']==[45,48] and prev['series']['miss']==[46,47,48,49] and prev['extra']['passed']==60
    groups={g:inspect(g,list(pr.trials(g)),pr.deck) for g in ('main','edges','resist','range','jammed','timers','stress')}
    z=sum(groups.values(),[])
    assert len(z)==626 and all(map(ok,z))
    row=groups['main'][208]
    assert row['p']['delay']is None and row['p']['ov']==False and row['p']['prior']==20
    assert row['trip_us']<row['feed_us']<50 and row['prior_peak']<.004
    prior=json.loads((E/'enable.json').read_text())
    assert len(prior)==15
    for r in prior:
        p=dict(cases.C,phase=r['phase'],contact=r['contact'],at=0)
        assert hashlib.sha256(pr.deck(p).encode()).hexdigest()==r['sha']
        assert r['end']>.99 if r['contact'] is None else r['end']<.01 and r['off_us']<80
    return dict(before=prev,final={g:score(xs)for g,xs in groups.items()},all=score(z),blind=row,
                last_enable_us=max(x['off_us']or 0 for x in prior),enable=len(prior))
if __name__=='__main__':print(json.dumps(summary(),allow_nan=False))
