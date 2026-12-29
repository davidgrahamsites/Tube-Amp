"""Retain a slow RUN clamp and a faster one as paired controls."""
from boundary import E,inputs,get
from hashlib import sha256
from detection import evaluate
from trips import run,points
from optical import deck
import json,sys


def controls(s):
    example=next(d for d in points(s)if d['bypass'] and d['delay_us']==50 and d['rail_V']==15.75
                 and d['forward_V']==0 and d['clamp_ohm']==250 and d['nF']==15)
    return [dict(example,clamp_ohm=r,nF=c)for r in (1000,250) for c in (12,15)]


def compare(s,records):
    assert len(records)==4
    out=[]
    for d,r in zip(controls(s),records):
        assert r['hash']==sha256(deck(d).encode()).hexdigest()
        assert r['mem']>.99 and 100<=r['detector_us']<=100.11
        assert (r['recovery_us']>90)==(d['clamp_ohm']==1000)
        out.append(dict(ohm=d['clamp_ohm'],nF=d['nF'],time_us=r['recovery_us']))
    return out


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--run'])
    s=evaluate(inputs())
    path=E/'clamp.json'
    if '--run' in sys.argv:
        rows=[run(d)for d in controls(s)]
        compare(s,rows)
        path.write_text(json.dumps(rows,indent=1,sort_keys=True,allow_nan=False)+'\n')
    print(compare(s,get(path)))
