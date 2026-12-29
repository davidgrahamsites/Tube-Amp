"""Apply the candidate two-port to the sealed B1 / K loaded deck, never to the PCB."""
from pathlib import Path
import sys
import os
for key in ('OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
ROOT=Path(__file__).resolve().parent
PARENT=ROOT.parent
sys.path.insert(0, str(PARENT))
import loaded as k
import strong
import observations as obs
import numpy as np
assert Path(k.__file__) == PARENT/'loaded.py'
DATA=k.board()
REF=k.read(PARENT/'evidence/original.json')
assert np.array_equal(REF['Hz'],k.GRID)
assert all(k.sha(k.WHOLE/name)==digest for name,digest in REF['files'].items())
E=ROOT/'evidence'
CF=1198.
MODELS=('single','double')


def parameters(order, ext=2.7):
    rows=obs.readings()
    return obs.fit(rows[obs.select(rows)],ext,order)


def substitute(raw,p):
    ratio,port,leak,core,*loss=p
    assert 13 < ratio < 17 and len(loss)%2==0 and min(p)>0
    assert raw.count('Vsense induced winding 0\n')==1
    for part,value in zip(('Eturns','Fload','Cport','Lleak','Lmag'),
                          (ratio,ratio,port*1e-9,leak*1e-6,core)):
        raw=k.replace(raw,part,value)
    extra=[]
    for j,(r,l) in enumerate(zip(loss[::2],loss[1::2])):
        extra.extend([f'Rdisp{j} ex corefit{j} {r:.14g}',f'Ldisp{j} corefit{j} fn {l:.14g}'])
    assert raw.count('\n.end\n')==1
    return raw.replace('\n.end\n','\n'+'\n'.join(extra)+'\n.end\n')


def net(p,case,stage,trim,cg,cf=CF):
    raw=k.fixture(DATA,case,stage,trim,bank=(cf,cg))
    d=substitute(raw,p)
    # For the low-bank sensitivity only, rebalance the two parallel parts.
    # Preserve the same effective sum and endpoint shifts. No board edits.
    if cg < 738:
        v=next(float(s.split()[-1].rstrip('p')) for s in d.splitlines()
               if s.startswith('Ccar_C9 '))
        assert d.count('Ccar_C8 k_LP_IN k_EQMID 56p\n')==1
        d=d.replace('Ccar_C8 k_LP_IN k_EQMID 56p\n','Ccar_C8 k_LP_IN k_EQMID 27p\n')
        d=d.replace(f'Ccar_C9 k_LP_IN k_EQMID {v:.10g}p\n',
                    f'Ccar_C9 k_LP_IN k_EQMID {v+29:.10g}p\n')
    for name in ('Ccar_C6','Ccar_C9'):
        assert next(float(x.split()[-1].rstrip('p')) for x in d.splitlines()
                    if x.startswith(name+' '))>0
    return d


def trim_at(p,case,cg,cf=CF):
    t=1800.
    for _ in range(5):
        d=k.variant(net(p,case,'fit',t,cg,cf),12500,'active')
        w,_=k.sweep(d,True)
        level=float(abs(w['fx_return'][0])*.1/np.sqrt(2))
        if abs(level-k.TARGET)<1e-6:
            assert 110.6<t<4359.4
            return t
        t=k.RF/((1+k.RF/(k.RG+t))*k.TARGET/level-1)-k.RG
    raise ValueError((case,t,level))


def fast(p,case,cg,cf=CF):
    trim=trim_at(p,case,cg,cf)
    deck=k.variant(net(p,case,'held',trim,cg,cf),12500,'active')
    sp=k.sp
    sp.logs.clear()
    sp.load(deck)
    try:
        sp.cmd('op')
        sp.cmd('save v(fx_return) v(pedal)')
        sp.cmd('ac lin 1 20000 20000')
        assert abs(sp.vector('frequency')[0]-20000)<1e-8
        assert abs(sp.vector('v(pedal)')[0]-1)<1e-8
        gain=float(abs(sp.vector('v(fx_return)')[0]))
        return trim,gain
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
