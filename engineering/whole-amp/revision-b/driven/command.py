"""Keep the actual two 20 kHz commands with their deck identity. Store traces in the model cache."""
from pathlib import Path
import json
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'return-match'))
import tone_hold as h
from tone_hold import sha,read,HZ,INITIAL
from unittest.mock import patch

CODE=sha(Path(__file__))
PARENT=sha(Path(h.__file__))
KEYS=('choke:2','choke:1','cross:4','cross:3')
STEPS=2400


def base(folder,key):
    assert key in KEYS
    return folder/'driven'/key.replace(':','-')


def load(path):
    meta=read(path.with_suffix('.json'))
    assert meta['script']==CODE and meta['capture']==PARENT and meta['generator']==h.v.inputs()
    assert meta['trace']==sha(path.with_suffix('.npz'))
    d=path.with_suffix('.cir').read_text()
    assert h.rm.fixture_hash(d)==meta['fixture']
    with np.load(path.with_suffix('.npz'),allow_pickle=False)as z:
        waves={k:z[k]for k in z.files}
    t=waves.pop('t')
    assert all(v.shape==t.shape and np.isfinite(v).all()for v in waves.values())
    assert t[0]==0 and abs(t[-1]-INITIAL/HZ)<1.e-10 and np.min(np.diff(t))>0
    return meta,d,t,waves


def run(folder,key,verify):
    a,b=key.split(':')
    path=base(folder,key)
    path.parent.mkdir(exist_ok=True)
    r,d=h.specimen(folder,a,int(b))
    q=r['request']
    assert q['pf']==1000 and q['low']==.7 and q['side']==int(int(b)%2==0)
    print('command.py input',key,r['case'],r['fit']['transient'][:15],flush=True)
    if not verify and not path.with_suffix('.json').exists():
        t,w=h.capture(d,STEPS,INITIAL)
        path.with_suffix('.cir').write_text(d)
        np.savez(path.with_suffix('.npz'),t=t,**w)
        rec=dict(script=CODE,capture=PARENT,key=key,trace=sha(path.with_suffix('.npz')),
            generator=h.v.inputs(),fixture=r['fit']['transient'],request=q,level=r['level'],
            limits=r['limits_V'],trim_ohm=r['fit']['trim_ohm'],release=False,hardware_verified=False)
        path.with_suffix('.json').write_text(json.dumps(rec,allow_nan=False,indent=1)+'\n')
    m,dk,t,w=load(path)
    assert dk==d and m['key']==key and m['request']==q and m['level']==r['level']
    assert m['limits']==r['limits_V']and m['trim_ohm']==r['fit']['trim_ohm']
    check=h.rm.trial.levels(t,w['fx_return'],HZ)
    assert abs(check['fundamental_Vpk']-r['level']['fundamental_Vpk'])<1.e-7
    assert np.max(abs(w['srcp']+w['srcn']-15))<1.e-7
    peak=float(max(abs(w['srcp']-w['srcn'])))
    with patch.object(h.v.j.cm,'SWITCH',q['switch_ohm']):
        for j in (INITIAL-1,INITIAL):
            met=h.v.j.cm.cycle(t,w,HZ,d,j,q['pf'])
            assert abs(met['error_W'])<.001
    assert peak<15 and not m['release']and not m['hardware_verified']
    assert CODE==sha(Path(__file__))and PARENT==sha(Path(h.__file__))
    print('command.py done',key,len(t),check['fundamental_Vpk'],peak,met['error_W'],flush=True)


if __name__=='__main__':
    for item in sys.argv[2:]:
        if item!='--check':run(Path(sys.argv[1]),item,'--check'in sys.argv)
