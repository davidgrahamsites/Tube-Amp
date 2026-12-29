"""Resolve the short reverse pulse and compare it to the full K3 release interval."""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json
import numpy as np
from k3_forward import sp,series,replay,cases
import k3_forward


def run():
    src=series.E/'k3-forward.json'
    q=json.loads(src.read_text())
    assert q['source_sha256']==sha256(Path(k3_forward.__file__).read_bytes()).hexdigest()
    prior=series.E/'k3-series.json'
    assert q['prior_sha256']==sha256(prior.read_bytes()).hexdigest()
    reference=json.loads(prior.read_text())
    jobs=list(cases(reference['rows']))
    rows=q['rows']
    before=[z['before'] for z in q['refinements']]
    picks={}
    for param in ('forward_peak_A','TVS_peak_A'):
        i=max(q['refinements'],key=lambda r:abs(r['delta'][param]))['before']
        picks[i]=param
    for param in ('forward_J','delayed_s','collector_min_V','collector_peak_V','last_cross_bound_s'):
        i=max(before,key=lambda j:abs(rows[j][param]))
        picks[i]=picks.get(i,'')+' '+param
    tests=[]
    for i,label in picks.items():
        fine=next(x['after'] for x in q['refinements'] if x['before']==i)
        print('k3_trace.py',i,label,flush=True)
        vectors={}
        native=sp.vector
        def tap(name):
            x=native(name)
            if name in ('time','i(lfield)','v(collector)'):vectors[name]=np.asarray(x)
            return x
        with patch.object(sp,'vector',tap):
            r=replay(*jobs[i],step=1.e-7)
        t,v,a=[vectors[k] for k in ('time','v(collector)','i(lfield)')]
        # Keep actual extrema and show the last release crossing. Limit chart samples.
        key={int(v.argmax()),int(v.argmin()),int(a.argmin()),int(a.argmax())}
        for center in (t[v.argmax()],t[v.argmin()],r['last_cross_bound_s']-.005):
            key.update(int(j) for j in np.searchsorted(t,center+np.arange(-75,76)*1.e-7) if j<len(t))
        key.update(np.linspace(0,len(t)-1,501,dtype=int).tolist())
        block=np.asarray(sorted(key))
        delta={k:r[k]-fine[k] for k in ['last_cross_bound_s','collector_peak_V','collector_min_V',
                  'TVS_peak_A','TVS_event_J','forward_peak_A','forward_J','switch_event_J']}
        tests.append(dict(id=i,selection=label.strip(),fine=r,delta=delta,
                  trace=dict(time_s=t[block].tolist(),coil_A=a[block].tolist(),collector_V=v[block].tolist())))
    peak={key:max(abs(x['delta'][key])for x in tests) for key in tests[0]['delta']}
    result=dict(hardware_verified=False,release=False,parent_sha256=sha256(src.read_bytes()).hexdigest(),
        source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),check=peak,runs=tests,
        method='100 ns upper step. Selected cases only. Sparse chart points preserve voltage and coil extrema. Use all accepted samples for timing and energy.')
    (series.E/'k3-trace.json').write_text(json.dumps(result,allow_nan=False)+'\n')
    print('k3_trace.py',peak,flush=True)
    assert all(r['fine']['last_cross_bound_s']<series.TARGET and r['fine']['collector_peak_V']<series.VCEO for r in tests)


if __name__=='__main__':run()
