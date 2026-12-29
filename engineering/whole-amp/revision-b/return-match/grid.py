"""Validate the two-leg calculation at the captured circuit points. No new transient runs."""
from pathlib import Path
import json
import sys
import numpy as np
import pair_direct as direct
from pair_direct import v,sha,trial,E,read
import pair_ac as ac
import spread
import balance

OUT=E/'pair-spread.json'
FINE=9


def anchors():
    source=read(direct.OUT)
    paths=(trial.FULL,direct.SAMPLE,direct.BANDS,Path(direct.__file__),Path(ac.__file__),
           Path(v.__file__),Path(v.b.__file__))
    assert {p.name:sha(p)for p in paths}==source['sources']
    assert not source['hardware_verified']and not source['release']and source['order']==0
    original=read(trial.FULL)
    assert original['generator']==v.inputs()
    assert not original['release']and not original['hardware_verified']
    refs={z['case']:z for z in original['cases']if z['request']['hz']==20000}
    rows=source['cases']
    assert len(rows)==len(refs)==18
    assert set(refs)=={q['case']for q in rows}
    errors=[]
    for case in rows:
        prior=refs[case['case']]
        q=case['request']
        assert prior['request']==q and prior['margin_V']==case['margin_V']
        assert case['baseline_Vpk']==prior['level']['fundamental_Vpk']
        assert case['limits_V']==prior['limits_V'] and q['steps']==2400
        key=np.array([ac.selected(q['L_uH'],q['C_nF'])])
        for fit in (True,False):
            voltage,margin,c,g=spread.estimate(case,key,fit)
            assert abs(voltage.item()-case['baseline_Vpk'])<1.e-10
            assert abs(margin.item()-case['margin_V'])<1.e-10
            assert abs(c.item())<1.e-12 and abs(g.item()-1.)<=2*np.finfo(float).eps
        for state in ('initial','final'):
            terms=case[state]
            base=terms['checks']
            assert len(base)==5 and len({z['deck']for z in base})==5
            assert base[0]['settings']==list(key[0])
            for z in base:
                d,c=spread.factor(terms,np.array(z['settings']))
                assert abs(d-z['diff_abs'])<1.e-6 and abs(d*c-z['common_abs'])<1.e-6
                assert z['error']<1.e-6
                errors.append(z['error'])
    assert len(errors)==180
    return rows,dict(checks=len(errors),max_error=max(errors),threshold=1.e-6,
           original_legs=[list(x) for x in sorted({tuple(z['prior_LC'])for z in rows})])


def converge(low,high):
    assert len(high)==len(low)
    for x,y in zip(low,high,strict=True):
        assert all(x[k]==y[k]for k in x.keys()&{'calibration','multiple','average','individual'})
        assert y['points']>=x['points']
        assert x['minimum']['Vpk']>=y['minimum']['Vpk']-1.e-10
        assert x['maximum']['Vpk']<=y['maximum']['Vpk']+1.e-10
        assert x['largest_common']['common_to_diff']<=y['largest_common']['common_to_diff']+1.e-10
    return dict(max_change_V=max(abs(x['margin_V']-y['margin_V'])for x,y in zip(low,high)),
         changed_decisions=sum((x['outside']>0)!=(y['outside']>0)for x,y in zip(low,high)))


def calculate():
    ac.verify()
    rows,identity=anchors()
    wide=spread.sweep(rows)
    means=balance.compare(rows)
    denser=spread.sweep(rows,np.linspace(-1.,1.,FINE))
    pairs=balance.compare(rows,FINE)
    for array in (wide,means,denser,pairs):
        for case in array:
            assert (case['outside']>0)==(case['margin_V']<0)==(case['affected']>0)
    proofs=dict(independent=converge(wide,denser),means=converge(means,pairs))
    print('grid.py',identity['checks'],identity['max_error'],proofs)
    files=[Path(__file__),direct.OUT]+[Path(m.__file__)for m in (ac,direct,spread,balance)]
    return dict(inputs={p.name:sha(p)for p in files},checks=identity,
           independent=wide,means=means,convergence=proofs,dense=dict(steps=FINE,independent=denser,means=pairs),
           release=False,hardware_verified=False,order=0,
           method='Scale the 20 kHz fundamental at each of the 18 simulated endpoints by the change in small-signal transfer. Divide by the 1 kHz transfer change only for the recalibration estimate. Grid counts describe the sampled values. They are neither tolerance proofs nor production yields.')


if __name__=='__main__':
    data=calculate()
    if '--check'in sys.argv:assert data==read(OUT)
    else:OUT.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
