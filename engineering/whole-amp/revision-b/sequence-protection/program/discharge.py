"""Replay the existing passive preamp tail without taking credit for active control."""
from pathlib import Path
from unittest.mock import patch
from itertools import product
from math import isclose
from divider import ph,ARCHIVE,UPPER,LOWER
from rails import CEILING,OLD
import passive_tail as model

def run():
    ref=ph.read(ARCHIVE/'passive-tail.json')
    value=model.PAIRS['preamp']
    uf,v,link,arms,n=value
    assert uf==(100,50)and v==(270,240)and link==10000
    assert arms==((96900,1186200,1186100,2e5/3),())
    prior=[q for q in ref['cases']if q['network']=='preamp']
    results=[]
    paths={'no credit':0,'original':sum(OLD),'proposed':UPPER+LOWER,
        'one 12 kΩ open':UPPER+LOWER+2000}
    for name,r in paths.items():
        loads=(arms[0]+(r,),())if r else arms
        for start in (v,(CEILING,CEILING)):
            with patch.dict(model.PAIRS,{'preamp':(uf,start,link,loads,n)}):
                for c,t,f in product((.8,1.2),(.95,1.05),('intact','open link','open 0.0')):
                    row=model.network('preamp',c,t,f)
                    if not r and start==v:
                        old=next(x for x in prior if x['cap_scale']==c and x['r_scale']==t and x['condition']==f)
                        assert all(isclose(a,b,abs_tol=1e-9)for a,b in zip(row['at_four_seconds_V'],old['at_four_seconds_V'],strict=True))
                        if f!='open link':
                            assert isclose(row['model_envelope_s'],old['model_envelope_s'],abs_tol=1.e-9)
                    assert (row['model_envelope_s']is None)==(f=='open link')
                    results.append(dict(path=name,**row))
    assert model.PAIRS['preamp']==value and len(results)==96
    report={}
    for k in paths:
        rows=[r for r in results if r['path']==k and r['assumed_start_V']==[CEILING]*2
               and r['cap_scale']==1.2 and r['r_scale']==1.05]
        report[k]={r['condition']:dict(after_4_V=r['at_four_seconds_V'],
                envelope_s=r['model_envelope_s'])for r in rows}
        assert len(rows)==3 and all(isclose(row['start_J'],8.1)for row in rows)
    key=lambda name:report[name]['intact']['envelope_s']
    assert key('original')<key('proposed')<key('one 12 kΩ open')<key('no credit')
    return dict(reset_floor_V=model.FLOOR,credit_ohm=paths,
        open_link_unbounded=sum(r['model_envelope_s']is None for r in results),
        checks=len(results),high_charge=report,records=results,
        inputs={p.name:ph.sha(p)for p in (Path(model.__file__),Path(model.rl.__file__),
            ARCHIVE/'passive-tail.json',ARCHIVE/'monitor-range.json')},
        service_wait=False)
