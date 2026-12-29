"""Use the actual 6.5 µH netlists for uninterrupted 20 kHz time histories. Offline model only."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import numpy as np
import pair_test as top
from pair_test import v,rm,read,E,sha,trial

CODE=sha(Path(__file__))
HZ=20000
NODES=(*v.j.meter.NODES,'pedal','signal')
INITIAL=18
SP=v.j.meter.RIG
LIMITS=rm.LIMITS[str(HZ)]


def specimen(folder,group,member):
    if group=='choke':
        doc=read(trial.FULL)
        rec=doc['cases'][member-1]
    elif group=='spread' or group=='mean':
        doc=read(top.OUT if group=='spread'else E/'pair-mean.json')
        assert doc['source']==sha(trial.FULL)
        rec=doc['rows'][member-1]['record']
    elif group=='cross':
        import cross_test
        doc=read(trial.FULL)
        sel=list(cross_test.jobs())[member-1][0]
        rec=v.Session(folder).get(sel,True)
    else:raise ValueError(group)
    assert doc['generator']==v.inputs()and not doc['hardware_verified']and not doc['release']
    q=rec['request']
    assert member>=1 and q['hz']==HZ and q['steps']==2400
    trial.check(rec)
    if group=='choke':_,_,deck,fit=v.build(folder,q)
    else:
        with top.apply(q):_,_,deck,fit=v.build(folder,q)
    assert rec['fit']==fit and rm.fixture_hash(deck)==fit['transient']
    assert rm.trial.signal_source('pedal',HZ,1.35)in deck
    assert 'Veqsense eqv pos15 0'in deck and 'VLV pos15 0 15'in deck
    return rec,deck


def capture(deck,n,count):
    step=1/(HZ*n)
    stop=count/HZ
    SP.load(deck)
    try:
        SP.cmd('option itl4=300 method=gear')
        SP.cmd('save '+' '.join(f'v({k})'for k in NODES)+' i(veqsense)')
        SP.cmd(f'tran {step:.12g} {stop:.12g} 0 {step:.12g}')
        t=np.array(SP.vector('time'))
        if abs(t[-1]-stop)>1.e-10:raise RuntimeError((step,t[-1],stop,SP.logs[-6:]))
        assert np.min(np.diff(t))>0 and np.max(np.diff(t))<=step*1.0001
        w={k:np.array(SP.vector('v('+k+')'))for k in NODES}
        w['filter_draw']=-np.array(SP.vector('veqsense#branch'))
        assert all(np.isfinite(y).all() and y.shape==t.shape for y in w.values())
        return t,w
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')


def compare(t,w,r,d,count,n):
    # Use the same 8192 phase locations as cycle 18. Keep only scalar spectra.
    q=r['request']
    target=(np.arange(8192)/8192)/HZ
    def level(key,i):
        a=np.interp((i-1)/HZ+target,t,w[key])
        dc=float(np.mean(a))
        h=2*np.fft.rfft(a-dc)/len(a)
        return dc,float(abs(h[1])),float(np.linalg.norm(h[2:11])),a
    loc=[]
    previous=level('fx_return',INITIAL-1)
    for j in range(INITIAL,count+1):
        dc,y,h,wave=level('fx_return',j)
        p=level('pedal',j)[1]
        assert abs(p-1.35)<max(2.e-6,6/n**2)
        loc.append(dict(cycle=j,Vpk=y,mean_V=dc,harmonic_pct=100*h/y,input_Vpk=p,
            margin_V=min(y-LIMITS[0],LIMITS[1]-y),change_V=y-previous[1],
            point_change_V=float(max(abs(wave-previous[-1])))))
        previous=(dc,y,h,wave)
    assert abs(rm.trial.levels(t,w['fx_return'],HZ)['fundamental_Vpk']-loc[0]['Vpk'])<1.e-8
    marked=sorted(set([INITIAL,count]+[j for j in (36,72,108,180,240,360,540,720,1080,1440,2160)if j<count]))
    snapshots=[]
    with patch.object(v.j.cm,'SWITCH',q['switch_ohm']):
        for mark in marked:
            cycles=[v.j.cm.cycle(t,w,HZ,d,k,q['pf'])for k in (mark-1,mark)]
            for sample in cycles:
                assert sample['intervals']>=n-1 and sample['limits_V'][0]>0 and sample['limits_V'][1]<15
                assert abs(sample['error_W'])<1.e-3
            snapshots.append(dict(end=mark,cycles=cycles))
    return loc,snapshots


def run(folder,key,verify):
    a,b,c,e=key.split(':')
    member,n,count=map(int,(b,c,e))
    assert 240<=n<=4800 and INITIAL<count<=4000
    rec,d=specimen(folder,a,member)
    tag=key.replace(':','-')
    path=E/f'tone-hold-{tag}.json'
    print('tone_hold.py input',tag,rec['case'],rec['fit']['transient'][:15],flush=True)
    if not verify and not path.exists():
        t,w=capture(d,n,count)
        rows,meter=compare(t,w,rec,d,count,n)
        data=dict(key=key,script=CODE,request=rec['request'],parent=sha(trial.FULL),generator=v.inputs(),
            fixture=rec['fit']['transient'],trim_ohm=rec['fit']['trim_ohm'],samples=len(t),
            limit_V=LIMITS,source_Vpk=rec['level']['fundamental_Vpk'],duration_s=count/HZ,steps=n,
            last_step_s=float(np.max(np.diff(t))),windows=rows,power=meter,
            release=False,hardware_verified=False)
        path.write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
    a=read(path)
    assert (a['script'],a['request'],a['key'],a['fixture'])==(CODE,rec['request'],key,rec['fit']['transient'])
    assert a['parent']==sha(trial.FULL)and a['generator']==v.inputs()and CODE==sha(Path(__file__))
    assert not a['release']and not a['hardware_verified']and a['limit_V']==LIMITS
    rows=a['windows']
    assert [x['cycle']for x in rows]==list(range(INITIAL,count+1))
    for j,x in enumerate(rows):
        if j:assert x['change_V']==x['Vpk']-rows[j-1]['Vpk']
        assert x['margin_V']==min(x['Vpk']-LIMITS[0],LIMITS[1]-x['Vpk'])
    assert a['source_Vpk']==rec['level']['fundamental_Vpk']and a['duration_s']==count/HZ
    assert a['power'][0]['end']==18 and a['power'][-1]['end']==count
    print('tone_hold.py done',tag,rows[0]['Vpk']-a['source_Vpk'],[round(rows[p['end']-18]['margin_V'],6)
          for p in a['power']],rows[-1]['change_V'],flush=True)


if __name__=='__main__':
    for item in sys.argv[2:]:
        if item!='--check':run(Path(sys.argv[1]),item,'--check'in sys.argv)
