"""Check uninterrupted 20 kHz averaged drive with the revised R3/R4/R6 and one cold adjustment."""
import json
import sys
from pathlib import Path
import fitted as fit

HERE=Path(__file__).resolve()
ROOT=HERE.parent.parent/'evidence'
CODES={**fit.STAMP,HERE.name:fit.sha(HERE)}


def test(folder,member,n,count,check):
    name=fit.NAMES[member]
    assert n in (600,1200,2400) and 18<=count and n*count<=432000
    key=f'held-{name}-{n}-{count}'
    path=ROOT/(key+'.json')
    q,f,d=fit.model(folder,member)
    control=fit.read(fit.bound.HERE/(name+'.json'))
    assert control['fit']['transient']==f['transient'] and q==control['request']
    print('fit_hold.py input',key,f['transient'][:14],flush=True)
    if not check and not path.exists():
        r=fit.bound.solve.measure(d,q,n,count)
        for row in r['loads']:fit.bound.split(q,row)
        doc=dict(key=key,inputs=CODES,request=q,fit=f,steps=n,cycles=count,results=r,control=control['results']['levels'][0]['peak_V'],
                 hardware_verified=False,release=False)
        path.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    doc=fit.read(path)
    assert doc['key']==key and doc['inputs']==CODES and doc['request']==q
    assert doc['fit']==json.loads(json.dumps(f)) and not doc['hardware_verified'] and not doc['release']
    r=doc['results']
    a,b=r['limits_V']
    rows=r['levels']
    assert (a,b)==tuple(fit.h.LIMITS) and r['checked_cycles']==count-17
    assert rows[0]['cycle']==18 and rows[-1]['cycle']==count
    assert all(x['margin_V']==min(x['peak_V']-a,b-x['peak_V']) for x in rows+[r['minimum'],r['maximum']])
    assert doc['control']==control['results']['levels'][0]['peak_V'] and abs(doc['control']-rows[0]['peak_V'])<.05
    assert r['minimum']['margin_V']<=min(x['margin_V']for x in rows)
    assert max(abs(x['error_W'])for x in r['loads'])<.001
    print('fit_hold.py done',key,rows[0]['margin_V'],rows[-1]['margin_V'],r['minimum']['margin_V'],rows[-1]['increment_V'],flush=True)


if __name__=='__main__':
    assert __debug__
    for job in sys.argv[2:]:
        if job!='--check':test(Path(sys.argv[1]),*map(int,job.split(':')),'--check'in sys.argv)
