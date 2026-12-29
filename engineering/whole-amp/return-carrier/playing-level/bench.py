"""Measure the loaded circuit without writing into the shared model directory."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import re
import numpy as np
HERE=Path(__file__).resolve().parent
WHOLE=HERE.parents[1]
E=HERE/'evidence'
SIM=WHOLE/'simulation'
MODEL=Path('/Users/appleadmin/Library/Caches/RenegadeEngineering/current/model')
paths=sys.path[:]
try:
    sys.path.insert(0,str(WHOLE/'tools'))
    import spice_runtime as sp
finally:
    sys.path[:]=paths
assert Path(sp.__file__)==WHOLE/'tools/spice_runtime.py'
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:sha256(p.read_bytes()).hexdigest()
TARGET=read(SIM/'mable-filter-trial.json')['low_level_target_Vrms']
LIMITS=read(SIM/'return-filter-parts.json')['target_Vpk']
AC='VINPUT pedal 0 DC 0 AC 1'
POINTS=(80,1000,5000,10000,20000)
PRESENCE=(1,12500,25000)
STATES=('active','muted')
NODES=('pedal','tip','fx_return','mix_out','send_in','driver','drivecap','pi_g1','speaker','low','tankin','ti')
GRID=np.r_[np.arange(20,10001,10),np.arange(10025,20001,25)]


def fingerprint(deck):
    def checksum(m):
        return '.include sha256:'+sha(Path(m[1]))
    return sha256(re.sub(r'(?m)^\.include "([^"\n]+)"$',checksum,deck).encode()).hexdigest()


def replace(deck,name,value):
    original,=[x for x in deck.splitlines() if x.startswith(name+' ')]
    return deck.replace('\n'+original+'\n','\n'+original.rsplit(' ',1)[0]+f' {value:.14g}\n')


def variant(deck,presence,mode):
    assert deck.count('RV9A PRES_TOP 0 12500.0')==1
    assert presence in PRESENCE and mode in STATES
    d=replace(deck,'RV9A',presence)
    for r in ('RMUTE','Rfinal'):
        d=replace(d,r,1e12 if mode=='active' else .05)
    assert 'C22 PI_P1 PI_P2 4.7e-11' in d and 'R31 OT_4 NFB_NODE 100000.0' in d
    d=replace(d,'C22',270e-12)
    d=d.replace('C21 NFB_NODE PRES_TOP ','C21 NFB_NODE PRES_STOP ')
    return d.replace('\n.end\n','\nC150 OT_4 NFB_NODE 22p\nR150 PRES_STOP PRES_TOP 12k\nR151 OT_4 damp 4.7\nC151 damp 0 2.2u\n.end\n')


def sweep(d,only=False):
    sp.logs.clear()
    sp.load(d)
    try:
        sp.cmd('op')
        dc={k:float(sp.vector('v('+k+')')[-1]) for k in ('low','fx_return','dr_cf','dr_k3')}
        assert abs(dc['low'])<.1 and abs(dc['fx_return'])<(1 if 'VREC supply' in d else .1) and 100<dc['dr_cf']<200 and .4<dc['dr_k3']<1.7,dc
        sp.cmd('save '+' '.join('v('+n+')'for n in NODES))
        blocks=[]
        for n,a,b in ([(1,1000,1000)] if only else [(999,20,10000),(400,10025,20000)]):
            sp.cmd(f'ac lin {n} {a} {b}')
            f=np.real(sp.vector('frequency'))
            assert len(f)==n and np.max(abs(f-np.linspace(a,b,n)))<1.e-5
            blocks.append(np.array([sp.vector('v('+k+')')for k in NODES]))
        wave=dict(zip(NODES,np.hstack(blocks)))
        assert all(np.isfinite(v).all()for v in wave.values())
        assert max(abs(wave['pedal']-1))<1.e-7
        assert 'R605 driver drivecap 220\n' in d
        wave['tank_A']=(wave['driver']-wave['drivecap'])/220
        assert max(abs(wave['tank_A']-(wave['tankin']-wave['ti'])/76))<1.e-6
        return wave,dc
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def store(name,obj):
    out=E/(name+'.json')
    data=json.dumps(obj,indent=1,allow_nan=False)+'\n'
    if '--save' in sys.argv:out.write_text(data)
    assert read(out)==json.loads(data),out
    print(name,'verified',flush=True)


def report(paths):
    return dict(hold=True,release=False,hardware_verified=False,
                files={str(p.relative_to(WHOLE)):sha(p)for p in [Path(__file__),Path(sp.__file__),
                       SIM/'mable-filter-trial.json',SIM/'return-filter-parts.json',*paths]})

