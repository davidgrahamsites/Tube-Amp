"""Extend the 20 kHz comparison in one continuous transient. Preserve the original 18th cycle."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import numpy as np
import dcr_jobs as history
from dcr_jobs import m
from mable_dcr import E,read,sha,rm
from check_return_filter_fitted import sp

HZ=20000
N=2400
TOTAL=108
LIMITS=rm.LIMITS[str(HZ)]
CODE=sha(Path(__file__))


def earlier(folder,key):
    ohm,edge,rise=map(int,key.split('-'))
    target=(1000,float(ohm),float(rise),edge,HZ,N)
    cache=folder/'validated-replays'
    records=(read(f)for f in cache.glob('mable-dcr-*.json'))
    prior,=[a for a in records if history.identity(a)==target]
    # Recover the same post-drift netlist. Stop before starting the standard transient.
    class Found(Exception):pass
    def intercept(deck,hz,step,nodes):
        assert hz==HZ and step==1/(HZ*N)
        assert rm.fixture_hash(deck)==prior['transient_hash']
        raise Found(deck)
    def fixture(_,pf,parts):return history.ORIGINAL(folder,pf,parts)
    with patch.object(m,'fixture',fixture),patch.object(m,'ORIG',intercept):
        try:
            m.high_wire(folder/'continuous-time',1000,m.POPS[1000],float(ohm),float(rise),edge,HZ,N,prior['corner'])
        except Found as done:return done.args[0],prior
    raise AssertionError('No transient captured')


def simulate(deck):
    step=1/(N*HZ)
    end=TOTAL/HZ
    sp.load(deck)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save v(fx_return) v(pedal) v(fp) v(aftercu) v(winding) v(port)')
        sp.cmd(f'tran {step:.12g} {end:.12g} 0 {step:.12g}')
        t=np.asarray(sp.vector('time')).copy()
        values={k:np.asarray(sp.vector(f'v({k})')).copy()for k in ('fx_return','pedal','fp','aftercu','winding','port')}
        assert abs(t[-1]-end)<1.e-10 and np.all(np.diff(t)>0.)
        assert all(np.isfinite(a).all()and len(a)==len(t)for a in values.values())
        assert np.diff(t[t>=17/HZ]).max()<=step*1.00001
        return t,values
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def windows(t,data,prior):
    time=(np.arange(TOTAL)[:,None]+np.arange(8192)[None,:]/8192)/HZ
    def sections(x):return np.interp(time.ravel(),t,x).reshape(TOTAL,-1)
    y=sections(data['fx_return'])
    phase=np.exp(-2j*np.pi*np.arange(8192)/8192)
    def first(w):return abs(2*w@phase/w.shape[1])
    levels=first(y)
    pedal=first(sections(data['pedal']))
    assert np.max(abs(pedal[17:]-1.35))<2.e-6
    wire=np.zeros(TOTAL)
    for ref,a,b in [('low','fp','aftercu'),('high','winding','port')]:
        wire+=np.mean(sections(data[a]-data[b])**2,axis=1)/prior['winding'][ref]['ohm']
    refer=rm.trial.levels(t,data['fx_return'],HZ)
    assert abs(levels[17]-refer['fundamental_Vpk'])<1.e-9
    return [dict(cycle=j+1,Vpk=float(levels[j]),winding_W=float(wire[j]),mean_V=float(np.mean(y[j])),
             margin_V=float(min(levels[j]-LIMITS[0],LIMITS[1]-levels[j])),
             fundamental_change_V=float(levels[j]-levels[j-1]),pointwise_change_V=float(np.max(abs(y[j]-y[j-1]))))
             for j in range(17,TOTAL)]


def run(folder,key,verify):
    deck,prior=earlier(folder,key)
    path=E/f'dcr-extended-{key}.json'
    if not verify and not path.exists():
        t,w=simulate(deck)
        rows=windows(t,w,prior)
        d=dict(key=key,source=prior['key'],script=CODE,hz=HZ,steps=N,cycles=TOTAL,samples=len(t),
            deck=rm.fixture_hash(deck),windows=rows,release=False,hardware_verified=False,
            match_18_V=rows[0]['Vpk']-prior['peak_V'],match_18_W=rows[0]['winding_W']-prior['winding_W'],
            limits_V=LIMITS,adapter=sha(Path(history.__file__)),standard=sha(Path(m.__file__)))
        path.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
    d=read(path)
    assert not d['hardware_verified']and not d['release']and d['key']==key
    assert d['script']==CODE==sha(Path(__file__)) and d['source']==prior['key']
    assert d['deck']==prior['transient_hash']==rm.fixture_hash(deck)
    assert d['standard']==sha(Path(m.__file__))and d['adapter']==sha(Path(history.__file__))
    rows=d['windows']
    assert [r['cycle']for r in rows]==list(range(18,TOTAL+1))
    assert d['match_18_V']==rows[0]['Vpk']-prior['peak_V'] and d['match_18_W']==rows[0]['winding_W']-prior['winding_W']
    for j,r in enumerate(rows):
        assert r['margin_V']==min(r['Vpk']-LIMITS[0],LIMITS[1]-r['Vpk'])
        if j:assert r['fundamental_change_V']==r['Vpk']-rows[j-1]['Vpk']
    print('dcr_settle.py',key,d['match_18_V'],d['match_18_W'],
          [round(r['margin_V'],7)for r in rows if r['cycle']%18==0],flush=True)


if __name__=='__main__':
    for key in sys.argv[2:]:
        if key!='--check':run(Path(sys.argv[1]),key,'--check'in sys.argv)
