"""Check the current root of the original implicit switch equation at every accepted sample."""
import json,sys
from unittest.mock import patch
import numpy as np
import refine
import replay

ORDINARY=replay.observe
def check_roots(p,m):
    ORDINARY(p,m)
    if 'switch_residual_A' not in m:return
    sp=replay.sp
    def vec(name):return np.asarray(sp.vector(name))
    vt=p.get('threshold',4)
    dv=p.get('drive',10.2)-vt
    rs=p.get('deg',12)*(1 if p.get('fault')=='senseShort' else 2)
    assert p.get('fault')!='senseShort'
    ron=p.get('on',12.5)
    power=p.get('law',3)
    supply=vec('v(screen)')-vec('v(aftercut)')
    gate=vec('v(control)')-vt
    i=vec('i(vsw)')
    vd=vec('v(sense)')-vec('v(aftercut)')
    assert min(supply)>0 and power in (1,3)
    def mismatch(x):
        g=1e-12+np.clip((gate-rs*x)/dv,0,1)**power/ron
        return (supply-rs*x)*g-x
    lo=np.zeros_like(i)
    hi=supply/rs
    assert np.min(mismatch(lo))>=0 and np.max(mismatch(hi))<0
    for _ in range(48):
        mid=(lo+hi)*.5
        positive=mismatch(mid)>0
        lo=np.where(positive,mid,lo)
        hi=np.where(positive,hi,mid)
    exact=(hi+lo)*.5
    def pk(x):return float(np.max(np.abs(x)))
    m.update(bracket_A=pk(hi-lo),root_check_A=pk(mismatch(exact)),
        root_error_A=pk(exact-i),root_peak_A=pk(exact),
        original_current_error_A=pk(mismatch(i)),series_error_V=pk(vd-i*rs))

TIGHT=('1e-6','1e-9','1e-6')
ORIGINAL=('2e-4','1e-9','1e-6')
def tests():
    for i in (60,61,62,42,48,46,52):
        for dt in (1.,.25):yield i,dt,TIGHT
    for i in (60,61,62,42,48,46,52):
        for dt in (1.,.25):yield i,dt,ORIGINAL
if __name__=='__main__':
    lane=int(sys.argv[1])
    assert lane in (0,1)
    rows=[]
    with patch.object(replay,'observe',check_roots):
        for i,dt,settings in list(tests())[lane::2]:
            r=refine.run(i,dt,settings)
            print(settings[0],i,dt,r['meter'].get('root_error_A'),flush=True)
            rows.append(r)
    (replay.E/f'roots-{lane}.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
