"""Reconcile the historical opening check with simulated currents and measured-data test shapes."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import json
import numpy as np
import inhibit as gate
import test_winding as base

E=base.E
N=gate.events.w.RATE//10
S=gate.events.w.SKEW


def synthetic(hz,kind):
    n=N
    last=11*n+2*S
    phase=np.sin(.13+2*np.pi*hz*np.arange(last)/gate.events.w.RATE)
    envelope=np.full(last,.40)
    markers=[[S+3*n,S+4*n],[S+7*n,S+8*n]]
    if kind=='fast':envelope[S+4*n:S+4*n+1000]=1.2
    if kind=='slow':envelope[S+4*n:S+7*n]=.86
    if kind=='late':envelope[S+8*n:]=.88
    if kind=='wide':markers[1][-1]+=1
    if kind=='short':markers[1][0]-=1;markers[1][1]-=1
    if kind=='warm':envelope[:]=.526
    if kind=='end':phase=phase[:-1];envelope=envelope[:-1]
    codes=np.rint(np.abs(phase)*envelope*gate.events.w.SHUNT/gate.events.w.LSB).astype(int)
    meta=base.config(hz,float(envelope[0]))
    raw=base.exported(codes,.14*phase).encode()
    note=dict(csv_sha256=sha256(raw).hexdigest(),events=markers,basis='Synthetic 32 kS/s event indices')
    if kind=='wrong':note['csv_sha256']='f'*64
    with TemporaryDirectory() as work:
        paths=[Path(work)/p for p in ('samples.csv','meta.json','events.json')]
        for p,doc in zip(paths,[raw,json.dumps(meta).encode(),json.dumps(note).encode()],strict=True):p.write_bytes(doc)
        if kind=='wrong':
            try:gate.read(*paths)
            except ValueError as e:
                assert 'different capture' in str(e)
                return dict(refused_input=True)
            raise AssertionError('Marker mismatch accepted')
        view=gate.events.read(*paths)
    if kind in ('equal','lost'):
        view['segments'][3]['halves']['negative']['prior_A']=[.21,gate.OPEN_LIMIT if kind=='equal' else float('nan')]
        if kind=='lost':
            try:gate.inspect(view)
            except ValueError:return dict(refused_input=True)
            raise AssertionError('Missing state accepted')
    r=gate.inspect(view)
    assert not r['release'] and not r['hardware_verified'] and not r['operation_authorized']
    pre=[v['inhibit'] for v in r['events']]
    expect={'quiet':[False,False],'warm':[True,True],'late':[False,False],'end':[False,False]}
    assert pre==expect.get(kind,[False,True]),(hz,kind,r)
    assert r['latched']==(kind!='quiet'),(hz,kind,r)
    assert r['complete_recovery']==(kind not in ('wide','short','end'))
    return dict(inhibit_before=pre,latched_end=r['latched'],end_reasons=r['reasons_at_end'])


def model(r):
    rows=[]
    for corner,g in r['summary'].items():
        q=[v for v in r['cases'] if v['corner']==corner]
        assert len(q)==12
        ceiling=min(min(v['replay_ceiling_A']) for v in q)
        # Challenge both 100 ms waveforms with 0.50 mA extra history at the proposed ceiling.
        test=gate.OPEN_LIMIT+.0005
        close=ceiling-test
        restricted=g['before_second_A']>=gate.OPEN_LIMIT
        if g['slow_second_A']>=.275 or g['fast_peak_A']>=.45:assert restricted
        rows.append(dict(corner=corner,block_first=g['open_A']>=gate.OPEN_LIMIT,block_second=restricted,
           before_A=g['before_second_A'],margin_A=close,slow_peak_A=g['slow_second_A'],fast_peak_A=g['fast_peak_A']))
    return dict(line_V=r['line_V'],ms=r['period_ms'],steps=r['steps'],results=rows)


def verify(full=False):
    evidence=E/('winding-spacings-full.json' if full else 'winding-spacings.json')
    results=[model(r) for r in json.loads(evidence.read_text())['runs']]
    smallest=min(s['margin_A'] for group in results for s in group['results'])
    assert smallest>0,smallest
    synthetic_cases={}
    for hz in (50,60):
        for label in ('quiet','fast','slow','late','wide','short','end','warm','equal','wrong','lost'):
            synthetic_cases[str(hz)+'_'+label]=synthetic(hz,label)
    files=[evidence,Path(__file__),Path(gate.__file__),Path(gate.events.__file__),Path(gate.events.w.__file__)]
    data=dict(limits_A=dict(inhibit=gate.OPEN_LIMIT,fast=.450,slow=.275),min_margin_after_0p5mA_A=smallest,
        runs=results,synthetic=synthetic_cases,files={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
        hardware_verified=False,operation_authorized=False,release=False)
    out=E/('inhibit-full.json' if full else 'inhibit.json')
    buf=json.dumps(data,indent=1,allow_nan=False)+'\n'
    if '--write' in sys.argv:out.write_text(buf)
    else:assert out.read_text()==buf
    print(len(synthetic_cases),'synthetic files',len(results)*48,'model rows',smallest,'A remaining')
    for group in results:print(group['line_V'],group['ms'],[v['block_second'] for v in group['results']])


if __name__=='__main__':
    verify('--extended' in sys.argv)
