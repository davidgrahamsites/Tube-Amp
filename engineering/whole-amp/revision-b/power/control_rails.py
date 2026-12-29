"""Read the startup rails for the panel tests. Retain the complete supply model and compare its earlier result."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from unittest.mock import patch
import numpy as np
from ramped import one,startup,m


def capture(line,folder,stored):
    model=folder/'us1m'
    ref=next(q for q in stored['rows'] if q['case']['line']==line and q['case']['end']==14.)
    job=ref['case']
    label=folder/('rails-'+str(line)+'.npz')
    keys=[model,Path(__file__),Path(startup.__file__),Path(m.__file__),Path(sys.modules['ramped'].__file__),Path(sys.modules['cutoff'].__file__)]
    key=sha256(b''.join(f.read_bytes() for f in keys)+json.dumps(ref,sort_keys=True).encode()).hexdigest()
    if label.exists():
        with np.load(label,allow_pickle=False) as z:
            if str(z['key'])==key:return json.loads(str(z['record']))
    data={}
    read=startup.analyze
    def sample(out,request,stop,hz):
        read(out,request,stop,hz)
        data.update({name:np.array(m.sp.vector(node),copy=True) for name,node in
                     [('time','time'),('pre','v(pre)'),('early','v(early)')]})
    with patch.object(startup,'analyze',sample):
        result=one((job,model))
    assert result['net_sha256']==ref['net_sha256']
    for rail in ('early','pre'):
        assert abs(result[rail+'_end_V']-ref[rail+'_end_V'])<1.e-4
    t=data['time']
    assert min(np.diff(t))>0 and abs(t[-1]-14)<1.e-7 and np.isfinite(data['early']).all()
    digest=sha256(b''.join(v.tobytes() for v in data.values())).hexdigest()
    record=dict(mains_V=line,net=ref['net_sha256'],samples=len(t),waveform=digest)
    for rail in ('early','pre'):
        a=data[rail]
        record[rail]=dict(peak_V=float(max(a)),min_V=float(min(a)),end_V=float(a[-1]),
            peak_rise_V_s=float(max(np.diff(a)/np.diff(t))))
    np.savez(label,key=key,record=json.dumps(record),**data)
    print('captured',line,record['early'],flush=True)
    return record


if __name__=='__main__':
    src=json.loads((m.OUT/'ramped-start.json').read_text())
    tx=[capture(line,Path(sys.argv[1]),src) for line in (132,198,235.4,108,120,220,242)]
    (m.OUT/'panel-rails.json').write_text(json.dumps(dict(rows=tx,hardware_verified=False,
            method='Read the complete earlier cold power run at the solver time points. Keep its original modeled loads. Replay these voltages independently for the cold controls.'),indent=1,allow_nan=False)+'\n')
