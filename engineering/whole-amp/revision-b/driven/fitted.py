"""Apply the aligned waveform test to the revised grades, trim and native copper limits."""
from pathlib import Path
from unittest.mock import patch
import sys
import numpy as np
import json
import aligned
import currents
from aligned import full,source,sha,read
from command import h

HERE=Path(__file__).resolve().parent
D=HERE.parent.parent/'return-carrier'
ROUTE=D/'evidence/junctions.json'
sys.path.insert(0,str(HERE.parent/'return-duration'))
import bound

DIR='fitted-drive'
STAMP={**bound.HASH,**aligned.CODE,Path(__file__).name:sha(Path(__file__)),ROUTE.name:sha(ROUTE)}
NAMES={1:'bound-low',2:'bound-high'}


def model(work,ix):
    route=read(ROUTE)
    assert not route['hardware_verified']and not route['release']
    nominal=next(r for r in route['rows']if r['mode']=='nominal'and r['pitch_mm']==.035)
    legs=[v['star_mohm']for v in nominal['legs'].values()]
    assert all(abs(z['driver']+z['from_choke']-1000*bound.NOMINAL[0])<.00001 for z in legs)
    assert abs(sum(z['to_J3']for z in legs)-1000*bound.NOMINAL[1])<.00001
    q,fit,d=bound.r.build(work,'selected',ix,'three',cg=784.,wire=bound.bracket)
    assert q['feedback_ohm']==46000 and q['R4_ohm']==5100 and q['Cf_pF']==1200 and q['Cg_pF']==784
    assert q['pf']==1000 and q['low']==.7
    assert h.rm.fixture_hash(d)==fit['transient']
    return q,fit,d


def address(f,k):
    return f/DIR/k


def load(p):
    meta=read(p.with_suffix('.json'))
    deck=p.with_suffix('.cir').read_text()
    assert meta['fixture']==h.rm.fixture_hash(deck)and meta['code']==STAMP
    npz=p.with_suffix('.npz')
    assert sha(npz)==meta['trace']and not meta['release']and not meta['hardware_verified']
    with np.load(npz,allow_pickle=False)as z:w={k:z[k]for k in z.files}
    t=w.pop('t')
    assert t[0]==0 and abs(t[-1]-.0009)<1.e-10 and np.all(np.diff(t)>0)
    assert all(v.shape==t.shape and np.isfinite(v).all()for v in w.values())
    return meta,deck,t,w


def capture(work,ix,verify):
    key=NAMES[ix]
    q,fit,d=model(work,ix)
    p=address(work,key)
    p.parent.mkdir(exist_ok=True,parents=True)
    file=p.with_suffix('.json')
    print('fitted.py input',key,fit['transient'][:14],q['copper'],flush=True)
    if not verify and not file.exists():
        t,w=h.capture(d,2400,18)
        tmp=p.with_suffix('.npz')
        np.savez(tmp,t=t,**w)
        p.with_suffix('.cir').write_text(d)
        data=dict(key=key,request=q,fit=fit,code=STAMP,trace=sha(tmp),fixture=h.rm.fixture_hash(d),
                  limits=h.LIMITS,release=False,hardware_verified=False)
        file.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    m,deck,t,w=load(p)
    assert deck==d and q==m['request']and m['fit']==json.loads(json.dumps(fit,allow_nan=False))
    rms=currents.window(t,w,q,d)
    print('fitted.py ready',key,rms['level_Vpk'],rms['margin_V'],flush=True)


def base(folder,key,khz,ns):
    return address(folder,f'pwm-{key}-{khz}-{ns}')


def pulse(work,ix,khz,ns,verify):
    with patch.object(full,'base',base),patch.object(source,'base',address),patch.object(source,'load',load),\
         patch.object(full,'fixture',aligned.aligned),patch.object(full,'CODE',STAMP):
        full.test(work,NAMES[ix],khz,ns,verify)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for token in sys.argv[2:]:
        if token=='--check':continue
        ix,*opts=map(int,token.split(':'))
        if opts:pulse(folder,ix,*opts,'--check'in sys.argv)
        else:capture(folder,ix,'--check'in sys.argv)
