"""Verify T05 input trials. Count each electrical condition once. Give step size its own check."""
import argparse
from itertools import product
from pathlib import Path
import json
from math import isclose, log10
import dcr_jobs as history
from dcr_jobs import m
from mable_dcr import E, read, sha, rm

INPUT=E/'mable-dcr.json'
OUTPUT=E/'mable-conditions.json'


def verify_row(r,folder):
    pf,ohm,rise,edge,hz,n=history.identity(r)
    assert r['side']==('low','high')[edge]
    if folder:
        cache=folder/'validated-replays'/('mable-dcr-'+r['key'][:22]+'.json')
        assert r==read(cache)
    assert r['capacitors_pF']==[list(x)for x in m.POPS[pf]]
    assert abs(r['adjusted_Vrms']-rm.TARGET)<5.e-5 and 110.6<r['trim_ohm']<4359.4
    assert 0<r['max_step_s']*hz*n<=1.00001
    assert r['bridge_dB']==20+(edge*2-1)*m.ft.BRIDGE_STEP
    names=m.ft.joint.NAMES
    for i,(name,value)in enumerate(zip(names,m.ft.joint.PARTS,strict=True)):
        assert r['LC'][name]==value*(1+(edge*2-1)*(.005 if i<2 else .0025))
    losses=[]
    for k,R in [('low',.5),('high',ohm)]:
        w=r['winding'][k]
        assert w['rms_A']>0 and w['ohm']==R*(1+m.K*rise)
        losses.append(w['rms_A']**2*w['ohm'])
        assert isclose(losses[-1],w['watt'],rel_tol=1.e-12)
    assert isclose(sum(losses),r['winding_W'],rel_tol=1.e-12)
    a,b=rm.LIMITS[str(hz)]
    assert [a,b]==r['limits_V']
    v=r['peak_V']
    assert abs(r['margin_V']-min(v-a,b-v))<1.e-9
    return 'low'if v<a else 'high'if v>b else 'inside'


def bounds(rows):
    # Ideal proportional output change only. Keep the original, nonlinear calibration.
    low=max(r['limits_V'][0]/r['peak_V'] for r in rows)
    high=min(r['limits_V'][1]/r['peak_V'] for r in rows)
    return dict(count=len(rows),lower_dB=20*log10(low),upper_dB=20*log10(high),
                fits=low<=high,gap_dB=20*log10(low/high))


def summarize(folder=None):
    d=read(INPUT)
    assert not d['hardware_verified']and not d['release']and not d['probe_correction']
    assert d['measured_high_ohm_input']==m.OHMS and d['coefficient_per_K']==m.K
    files=[Path(x.__file__)for x in (m.pair,m.center,rm,m.ft,m.ac,m.ft.joint.ol,m)]+[E/'loose-match.json']
    assert d['inputs']=={p.name:sha(p)for p in files}
    rows={history.identity(r):r for r in d['rows']}
    expected={(p,r,t,s,f,n)for p,r,t,s,f in product(m.POPS,m.OHMS.values(),(0,30,60),(0,1),(20,1000,20000))
              for n in ((1200,2400)if f==20000 else (1200,))}
    assert set(rows)==expected and len(d['rows'])==len({r['key']for r in rows.values()})==144
    assert len({r['cold_hash']for r in rows.values()})==36
    status={k:verify_row(r,folder)for k,r in rows.items()}
    differences=[]
    unique=[]
    for k,r in rows.items():
        pf,r0,rise,edge,hz,n=k
        if hz==20000 and n==1200:
            other=(*k[:-1],2400)
            fine=rows[other]
            assert status[k]==status[other]
            for label in ['cold_hash','hot_hash','transient_hash','trim_ohm','limits_V','corner']:
                assert r[label]==fine[label]
            differences.append(dict(identity=list(k[:-1]),score=status[k],delta_V=fine['peak_V']-r['peak_V'],
                                    delta_W=fine['winding_W']-r['winding_W']))
        else:unique.append(r)
    assert len(differences)==36 and len(unique)==len({r['transient_hash']for r in unique})==108
    def counts(a):
        outcomes=[status[history.identity(r)] for r in a]
        return {k:outcomes.count(k)for k in ['inside','low','high']}
    parts=[]
    for pf,initial in product(m.POPS,m.OHMS.values()):
        subset=[r for r in unique if r['pF']==pf and r['initial_ohm']==initial]
        per_rise=[]
        assert len(subset)==18
        for rise in (0,30,60):
            group=[r for r in subset if r['warm_K']==rise]
            summary=d['envelopes'][f'{pf}-{initial:g}-{rise}']
            assert len(group)==summary['six']==6
            worst=min(group,key=lambda x:x['margin_V'])
            hottest=max(group,key=lambda x:x['winding_W'])
            assert summary['minimum_margin_V']==worst['margin_V']and summary['maximum_W']==hottest['winding_W']
            assert summary['misses']==6-counts(group)['inside']
            per_rise.append(dict(rise_K=rise,margin_V=worst['margin_V'],case=list(history.identity(worst)),
                              maximum_W=hottest['winding_W'],loss_case=list(history.identity(hottest)),score=counts(group)))
        parts.append(dict(pF=pf,ohm=initial,by_rise=per_rise,ideal_scale=bounds(subset)))
    assert len(d['loose'])==18
    return dict(inputs={p.name:sha(p)for p in (INPUT,Path(__file__),Path(history.__file__))},
        hardware_verified=False,release=False,solves=counts(d['rows']),individual=counts(unique),
        frequencies={str(f):counts([r for r in unique if r['hz']==f]) for f in (20,1000,20000)},
        maximum_voltage_delta_V=max(abs(a['delta_V'])for a in differences),
        maximum_loss_delta_W=max(abs(a['delta_W'])for a in differences),
        maximum_pointwise_V=max(r['last_cycle_change_V']for r in unique),
        ideal_scale=bounds(unique),winding_cases=parts,comparison=differences,
        misses=[list(history.identity(r))for r in unique if r['margin_V']<0],
        method='At 20 kHz use 2400 steps per period. Pair the shorter runs by hot and cold circuit identity. Use 1200 at 20 Hz and 1 kHz. Scaling is an output ratio test. A new adjustment would require another circuit run.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--cache',type=Path)
    a=parser.parse_args()
    out=summarize(a.cache)
    if a.check:assert out==read(OUTPUT)
    else:OUTPUT.write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print('dcr_read.py',out['individual'],out['maximum_voltage_delta_V'],out['maximum_loss_delta_W'],out['ideal_scale'])
