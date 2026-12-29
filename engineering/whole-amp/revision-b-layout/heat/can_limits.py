"""Separate leakage and ripple in all paired capacitor cases. Hold the board current maps fixed."""
from pathlib import Path
from math import sqrt
from itertools import product
import json
import sys
import numpy as np
import can_load as load
from can_load import read,sha,model,E

ICHECK=3.e-6*sqrt(600.*56.)
LEAK='rated_test_current'
BASE='parallel_resistance'
LIMIT=105.
DATA=E/'can-limits.json'
REFERENCE='https://www.rubycon.co.jp/wp-content/uploads/catalog-aluminum/MXH.pdf#page=1'
WAVEFORMS={'453-drive-64':'loss-drive-242-64.json','325-drive-64':'loss-drive-220-64.json',
           '102':'loss-waves-132-128.json'}


def decks():
    yield from read(load.DEST)['models']
    for mode in ('target','shielded'):
        yield read(E/f'relief-cans-{mode}.json')['model']


def thermal(r):
    path=E/r['file']
    assert sha(path)==r['sha256']
    d=read(path)
    assert not d['release'] and not d['hardware_verified']
    assert all(sha(E.parents[1]/k)==v for k,v in d['inputs'].items())
    w=E/WAVEFORMS[r['signal']]
    assert d['inputs'][str(w.relative_to(E.parents[1]))]==sha(w)
    z=model.inputs(read(w))
    m=d['result']
    heat=np.array(m['base_W'])
    mapped=np.array(m['mapped_A'])
    leakage=np.array(m['leakage_W'])
    original=heat*m['case_share']
    theta=np.array(m['land_matrix_K_W'])
    rise=np.array(m['initial_mean_K'])
    v=z['terminal_mean_V']
    assert np.max(abs(mapped-z['terminal_rms_A']))<1.e-10
    assert np.max(abs(leakage-z['terminal_rms_V']**2/(600./ICHECK)))<1.e-10
    assert np.max(abs(leakage-z['leakage_W']))<1.e-10 and m['air_C']==70
    assert 0<v<600 and max(leakage)<v*ICHECK
    empty=rise-theta@original
    return dict(layout=d['layout'],mode=d['condition'],signal=d['signal'],file=path.name,
      line_V=z['line_V'],mm=d['h'],theta=theta.tolist(),empty_K=empty.tolist(),rise_K=rise.tolist(),
      base_W=original.tolist(),current_A=float(sum(mapped)),leakage_W=leakage.tolist(),air_C=m['air_C'],
      mean_V=v,rms_V=z['terminal_rms_V'],test_W=v*ICHECK,sha256=sha(path))


def sweep(d,trial,form,fraction):
    a=np.array(d['theta'])
    base=np.array(d['base_W'])
    air=d['air_C']
    f=trial['share_C29']
    ell=trial['lead_K_W']
    g=model.G*fraction
    ripple=(d['current_A']*np.array([f,1.-f]))**2*trial['esr_ohm']
    assert np.max(abs(ripple-trial['ripple_W']))<1.e-10
    leakage=np.array(d['leakage_W'])if form==BASE else np.full(2,d['test_W'])
    # Solve for the two case temperatures directly. This uses a different state
    # variable than the earlier lead-current calculation.
    b=a+ell*np.eye(2)
    reduced=np.eye(2)+g*b
    empty=np.array(d['empty_K'])
    def cases(w):
        return np.linalg.solve(reduced,empty+b@w)
    heat=leakage+ripple
    can=cases(heat)
    q=heat-g*can
    pad=can-ell*q
    delta=cases(ripple)
    scale=np.linalg.solve(reduced,b@np.ones(2))
    assert np.all(scale>0)
    minimum=(LIMIT-air-delta)/scale
    threshold=minimum.min()
    assert abs(max(cases(ripple+threshold))+air-LIMIT)<1.e-8
    p,s,w=model.solve(np.array(d['rise_K']),base,a,heat,ell,g)
    err=max(max(abs(pad-p)),max(abs(s-can)),max(abs(w-q)))
    if form==BASE:
        err=max(err,max(abs(can+air-trial['case_C'])),max(abs(pad+air-trial['mean_pad_C'])))
    assert err<1.e-7
    return dict(case_C=(can+air).tolist(),to_pad_W=q.tolist(),sensitivity_K_W=scale.tolist(),
      pad_C=(pad+air).tolist(),leakage_limit_A=float(threshold/d['mean_V']),crosscheck=float(err))


def resolve(row):
    d=thermal(row)
    air=d['air_C']
    cases=[]
    for trial in row['trials']:
        f=trial['surface_fraction']
        cases.append(dict(share=trial['share_C29'],esr=trial['esr_ohm'],lead=trial['lead_K_W'],fraction=f,
                     **{mode:sweep(d,trial,mode,f)for mode in (BASE,LEAK)}))
    assert len(cases)==81
    reports={}
    for mode in (BASE,LEAK):
        peak=[]
        for f in sorted(load.AIR,reverse=True):
            rows=[q for q in cases if q['fraction']==f]
            assert len(rows)==27
            hot=max(rows,key=lambda q:max(q[mode]['case_C']))
            peak.append(dict(fraction=f,maximum_C=max(hot[mode]['case_C']),
              at_or_above=sum(max(q[mode]['case_C'])>=LIMIT for q in rows),
              limit_A=min(q[mode]['leakage_limit_A'] for q in rows),
              minimum_air_reduction_K=max(0.,max(hot[mode]['case_C'])-LIMIT),
              worst=dict(lead=hot['lead'],share=hot['share'],esr=hot['esr'])))
        reports[mode]=peak
    assert abs(reports[BASE][0]['maximum_C']-row['case_at_full_C'])<1.e-7
    assert abs(reports[BASE][2]['maximum_C']-row['case_at_quarter_C'])<1.e-7
    assert all(np.min(np.array(r[LEAK]['case_C'])-r[BASE]['case_C'])>0 for r in cases)
    return dict(input=d,reports=reports,trials=cases)


def run(verify):
    paths=[Path(__file__),Path(load.__file__),Path(model.__file__),load.DEST,
           E/'relief-cans-target.json',E/'relief-cans-shielded.json',*[E/k for k in WAVEFORMS.values()]]
    stamp={p.name:sha(p)for p in paths}
    results=[resolve(r) for r in decks()]
    assert len(results)==22 and len({r['input']['file']for r in results})==22
    assert stamp=={p.name:sha(p)for p in paths}
    doc=dict(inputs=stamp,models=results,source=REFERENCE,leakage_test_A=ICHECK,reference_C=LIMIT,
          paths_W_K=model.G,trials=2*sum(len(r['trials'])for r in results),
          method='Compute the same paired can temperatures in two leakage trials. Apply either the original parallel resistance or the rated five-minute test current throughout. Neither is a bound on hot parts. Solve for the equal average leakage current that would put either surface at 105 C. Do not infer core temperature, service life or safe use.',
          hardware_verified=False,release=False)
    for q in results[-2:]:
        print('can_limits.py',q['input']['mode'],[r['maximum_C']for r in q['reports'][LEAK]],
          [r['limit_A']for r in q['reports'][LEAK]],flush=True)
    if verify:assert read(DATA)==doc
    else:DATA.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run('--check'in sys.argv)
