"""Bind the desk calculations to the saved E circuit and verified small-signal solutions."""
import json,sys
from math import isclose
import edge,park
import inputs as a
import passive,front,tune

DEST=a.D/'evidence.json'


def summary():
    baseline=a.read(front.DEST)
    fit=a.read(a.D/'passive.json')
    opt=a.read(a.D/'trim.json')
    assert baseline['sha']==front.signed() and fit['sha']==passive.signed() and opt['sha']==tune.signed()
    assert len(baseline['wave'])==12 and len(fit['wave'])==6
    for q in (baseline,fit,opt):assert not q['hardware_verified'] and not q['release']
    for k,row in baseline['ac'].items():
        for hz in [1000,20000]:
            old=baseline['wave'][f'{k}_{hz}_E']
            new=fit['wave'][f'{k}_{hz}']
            for s in (old,new,baseline['wave'][f'{k}_{hz}_run']):
                assert abs(s['start_V']['eqmid']-.5*row['supply_V'])<.002
                assert 0.<s['minimum_V']<s['maximum_V']<row['supply_V']
                assert 0.<s['LINP_min_V']<s['LINP_max_V']<6.3
            assert abs(new['fundamental_V']/old['fundamental_V']-1)<.00001
        assert [z['series_ohm']for z in fit['trial'][k]]==[0,494.01,499,503.99,500]
        assert all(abs(z['trim_error_pct'][1])<.00001 for z in fit['trial'][k])
        assert abs(opt['trial'][k][1]['error_pct'][2])<.0004
    return dict(verified_DC_start_transients=len(fit['wave'])+len(baseline['wave']),
        passive_AC_sets=sum(map(len,fit['trial'].values())),optical_AC_sets=sum(map(len,opt['trial'].values())))


def records():
    counts=summary()
    u,r=a.residual()
    return dict(scope='Offline E reference. Proposed input section only.',release=False,hardware_verified=False,
        operation_authorized=False,order=False,sources=a.signature(),carrier=a.carrier(),
        part=a.market(),signals=counts,bias=park.midpoint(),wire=park.wire(),
        passive=edge.evaluate(),current=edge.stopped(u,r),optical=park.evaluate(u,r))


def same(a,b):
    if isinstance(a,float):return isclose(a,b,rel_tol=1e-8,abs_tol=1e-10)
    if isinstance(a,dict):return a.keys()==b.keys() and all(same(v,b[k])for k,v in a.items())
    if isinstance(a,list):return len(a)==len(b) and all(same(x,y)for x,y in zip(a,b))
    return a==b


if __name__=='__main__':
    result=records()
    if sys.argv[1:]==['--save']:
        DEST.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    elif sys.argv[1:]:raise SystemExit('Use --save only when replacing this calculation')
    assert same(result,a.read(DEST))
    print('check.py signatures',len(result['sources']),result['signals'],'release',result['release'])
