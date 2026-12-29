"""Verify steady operating points against the clipped equations and recoverable input hashes."""
import mirror, exact, linear, solve_dc, settled as s, json,hashlib,sys
from settled import E
from unittest.mock import patch
def load(g):
    return sorted(sum([json.loads(p.read_text()) for p in E.glob(g+'-?.json')],[]),key=lambda x:x['id'])
def net(g,r):
    args=list(s.conditions())[r['id']]
    assert list(args)==r['args'] and not r['static']
    opt=r['opt']
    if g=='settled':return s.assemble(args,opt,False)
    orig={'linear':s.assemble,'dc':solve_dc.stable,'return':exact.reform,'mirror':mirror.reform,'uniform':mirror.reform}[g]
    with patch.object(linear,'build',orig):return linear.linear(args,opt)
def summary():
    raw=load('loaded')
    assert [x['id']for x in raw]==list(range(44))
    out=dict(unsettled_no_result=sum('error' in x for x in raw),unsettled_rejected=[r['id']for r in raw if 'error' not in r and not s.w.check(r)])
    rows=[];first={};stats={}
    for g,n in [('settled',44),('linear',44),('dc',16),('return',16),('mirror',10),('uniform',44)]:
        traces=load(g)
        if g=='uniform' and not traces:continue
        assert len(traces)==n and len({x['id']for x in traces})==n
        new=[]
        for r in traces:
            if 'sha' not in r:continue
            assert hashlib.sha256(net(g,r).encode()).hexdigest()==r['sha'],(g,r['id'])
            assert s.check(r) and r['n']>950 and r['max_step']<=80.01e-9
            if g!='settled':
                assert r['error_A']<1e-7 and 0<r['min_A']<=r['max_A']<.2 and r['margin_A']>0
            i=r['id']
            if i not in first:first[i]=r;new.append(i)
            rows.append(r)
        stats[g]=dict(count=n,finished=sum('sha'in x for x in traces),new=new,missing=[r['id'] for r in traces if 'sha'not in r])
    assert sorted(first)==list(range(44))
    import balance_ceiling as ceiling
    probes=json.loads((E/"ceiling.json").read_text())
    assert len(probes)==10
    for r,(name,args) in zip(probes,ceiling.conditions()):
        assert name==r["source"] and list(args)==r["args"] and r["opt"]==1
        with patch.object(linear,"build",mirror.reform):
            assert hashlib.sha256(linear.linear(args,1).encode()).hexdigest()==r["sha"]
        assert s.check(r) and r["min_A"]>0 and r["max_A"]<.2 and r["margin_A"]>0 and r["error_A"]<1e-7
    return dict(**out,groups=stats,covered=len(first),total=len(rows),
            peak_screen_rows=len(probes),screen_gap_mV=min(r["headroom"] for r in probes)*1000,
            min_headroom_mV=min(x['headroom']for x in rows)*1000,
            max_front_V=max(x['front_max']for x in rows),max_signal_V=max(x['peak']for x in rows),
            min_regulator_V=min(x['reg_min']for x in rows),max_ripple_V=max(x['ripple']for x in rows),
            max_current_error_A=max(x.get('error_A',0)for x in rows),
            max_repeat_delta_V=max(abs(x['peak']-first[x['id']]['peak'])for x in rows))
if __name__=='__main__':print(json.dumps(summary(),allow_nan=False))
