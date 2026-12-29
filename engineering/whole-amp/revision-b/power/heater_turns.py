"""Test an additional turns error before accepting a 10 W warm converter allowance."""
import json
from itertools import product
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
import sys

import trench_limits as m

BASE=m.base.BASE
SRC=m.E/'heater-band.json'


def trial(folder,args,turns,step):
    def change(*a,**kw):
        assert kw['turns_factor']==.98
        kw['turns_factor']=turns
        return BASE(*a,**kw)
    with patch.object(m.base,'BASE',change):
        d,p,lim=m.fixture(*args)
        code=m.sha(Path(m.__file__))+m.sha(Path(__file__))
        key=sha256((d+str((code,args,step,turns))).encode()).hexdigest()
        path=folder/('warm-winding-'+key[:20]+'.json')
        if path.exists() and (doc:=json.loads(path.read_text()))['stamp']==key:return doc
        out=m.one(args,step)
        assert out['deck']==sha256(d.encode()).hexdigest() and abs(out['input_W']-p)<1e-10
        out.update(stamp=key,turns=turns)
        path.write_text(json.dumps(out,allow_nan=False))
        return out


def study(folder):
    s=json.loads(SRC.read_text())
    assert len(s['expanded'])==128 and all(t['within'] for t in s['expanded'])
    files=[Path(__file__),Path(m.__file__),Path(m.h.__file__),Path(m.base.__file__),SRC]
    for p in files[1:-1]:assert m.sha(p)==s['hashes'][p.name]
    # Two independent limiting modes. Deduplicate by the original deck.
    sources={}
    for ac in (12,18):
        for n in (108,198):
            z=[t for t in s['expanded'] if t['ac_mohm']==ac and t['line_V']==n]
            assert len(z)==32
            for operation,label in ((min,'trough_V'),(max,'winding_A')):
                c=operation(z,key=lambda q:q[label])
                sources[c['deck']]=c
    rows=[]
    for turns,p in product((.98,.97,.96,1.),(10.,10.44343125)):
        for digest,c in sources.items():
            args=c['args'][:-1]+[p/9.946125]
            a=trial(folder,args,turns,10e-6)
            if turns==.98 and p>10.:
                assert a['deck']==digest and abs(a['winding_A']-c['winding_A'])<.002
            rows.append(dict(reference=digest,**a))
        b=rows[-len(sources):]
        print('turns',turns,p,len(b),min(t['trough_V'] for t in b),
             max(t['winding_A'] for t in b),sum(t['within'] for t in b),flush=True)
    fine=[]
    for turns,p in product((.97,.96),(10.,10.44343125)):
        z=[t for t in rows if t['turns']==turns and abs(t['input_W']-p)<1.e-5]
        for operation,label in ((min,'trough_V'),(max,'winding_A')):
            c=operation(z,key=lambda q:q[label])
            q=trial(folder,c['args'],turns,4.e-6)
            fine.append(dict(metric=label,reference=c['deck'],delta=q[label]-c[label],trial=q))
    out=dict(hardware_verified=False,release=False,sources=list(sources),cases=rows,fine=fine,
        scope='Selected cold forward-drop extrema. Change the 5 V turns model only. Apply a 75 milliohm DC allowance. No transformer ratio tolerance is claimed. Use a measured low-line source and actual warm power.',
        hashes={p.name:m.sha(p) for p in files})
    (m.E/'heater-turns.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':study(Path(sys.argv[1]))
