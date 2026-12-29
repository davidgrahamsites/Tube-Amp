"""Separate sensitivity for equal programming paths made from the same 232 Ω grade."""
from math import isclose
from pathlib import Path
import sys
from divider import UPPER,LOWER,ph,STORE,FALSE,save
from rails import CEILING,EARLY,LATE,LOAD,screen,T
from stack import solve,LOWER_STAGES,CHIP

def rows():
    receipt=ph.read(STORE/'tail.json')
    old=receipt['analysis']['records']
    assert any(r['r_scale']==1.05 for r in old)
    result=[]
    # n paths of n series 232 Ω bodies. No connection between path midpoints.
    for n in range(2,10):
        u=UPPER
        opened=u*n/(n-1)
        shorted=u/(1+1/(n*(n-1)))
        fault=screen(shorted,LOWER,T)
        high=fault['request_V']['high']
        low=screen(opened,LOWER,T)
        vlow=low['sensitivity_downward_drift_V']
        active=low['low_with_drift_A']
        pre=active+vlow/(96900*1.05)
        both=pre+vlow/((200000/3)*1.05)
        assert both>LOAD
        upper=((232,n),)*n
        packs={(arm,q):CHIP[q]for arm,values in (('U',upper),('L',LOWER_STAGES))for q,_ in values}
        for mode,expected in (('open',opened),('short',shorted)):
            actual=solve(upper,LOWER_STAGES,packs,mode,'U01A')
            assert isclose(actual['upper_ohm'],expected)
        result.append(dict(n=n,bodies=42+n*n,extra_max_body_area_mm2=(n*n-4)*2.2*1.45,
            open_ohm=opened,short_ohm=shorted,high_after_short_V=high,
            gap_to_ceiling_V=CEILING-high,below_early=high<EARLY,below_late=high<LATE,
            open_min_set_A=active,open_min_plus_preload_A=pre,open_min_plus_both_A=both,
            open_low_with_drift_V=vlow,open_high_V=low['request_V']['high']))
    key=lambda test:next(r['n']for r in result if test(r))
    assert key(lambda x:x['gap_to_ceiling_V']>0)==5
    assert key(lambda x:x['below_late'])==6
    assert key(lambda x:x['below_early'])==9
    return dict(**FALSE,inputs={p.name:ph.sha(p)for p in
        (Path(__file__),STORE/'chip.json',STORE/'tail.json',STORE/'setting.json')},
        distinct_option=True,rows=result)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    result=rows()
    save('arrays.json',result,'--check'in sys.argv)
    for r in result['rows']:
        print(r['n'],r['bodies'],round(r['high_after_short_V'],4),
            round(1000*r['open_min_set_A'],3),round(1000*r['open_min_plus_preload_A'],3),
            round(1000*r['open_min_plus_both_A'],3))
