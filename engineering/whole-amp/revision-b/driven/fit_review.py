"""Compare paired 784 pF model cases using the corrected copper and installed trim."""
import json
import sys
from pathlib import Path
from unittest.mock import patch
import fitted as f
import review_pwm as screen
from review_pwm import cm,sha,read,LIMITS,E
import numpy as np

OUT=E/'fitted-switching.json'
FINE={(1,376),(2,424)}


def sample(folder,key,meta,deck,khz,ns):
    with patch.object(f.aligned,'base',f.base),patch.object(f.aligned,'CODE',f.STAMP):
        item=screen.measure(folder,key,meta,deck,khz,ns)
    t=f.base(folder,key,khz,ns)
    with np.load(t.with_suffix('.npz'),allow_pickle=False)as a:
        x,v=cm.section(a['t'],{k:a[k] for k in a.files if k!='t'},(cm.FIRST-1)/20000,cm.FINAL/20000)
    q=meta['request']
    cur=cm.currents(deck,v)
    # These voltages are instantaneous switch weights in the ideal ramped source replay.
    ip=cur['L1']
    im=cur['L2']
    rail=(v['srcp']*ip+v['srcn']*im)/15
    # Retain the common current and the two shunt paths. Their phases affect the ground loss.
    fields={'L1':ip,'L2':im,'low':cur['low'],'C17':cur['C17'],'C18':cur['C18'],'rail':rail,'dc':np.ones_like(x)}
    mom=np.array([[cm.product(x,p,z)for z in fields.values()]for p in fields.values()])
    assert np.linalg.eigvalsh(mom).min()>-1.e-10
    r=item['reading']
    watts=r['watts']['output_W']
    assert abs(15*mom[-1,-2]-watts)<.0001
    loss=r['losses_W'].copy()
    p=q['copper']
    part=0.
    for label,n,i in [('P','L1',0),('N','L2',1)]:
        part+=p['actual_before_ohm']*mom[i,i]
        assert abs(mom[i,i]-r['channels'][n]['rms_A']**2)<1.e-10
    part+=p['actual_pair_ohm']*mom[2,2]
    item['moments']=dict(labels=list(fields),second=mom.tolist(),rail_mean_A=watts/15,
         energy_sampling_error_W=15*mom[-1,-2]-watts,board_series_W=float(part))
    return item


def run(folder,partial):
    data=dict(inputs=f.STAMP,reading={p.name:sha(p)for p in map(Path,[__file__,screen.__file__,cm.__file__])},
        limits_V=LIMITS,cases=[],release=False,hardware_verified=False)
    for ix,key in f.NAMES.items():
        m,d,t,w=f.load(f.address(folder,key))
        ref=cm.window(t,w,m['request'],d)
        for khz in f.full.CARRIERS:
            if partial and not f.base(folder,key,khz,10).with_suffix('.json').exists():continue
            row=sample(folder,key,m,d,khz,10)
            r=row['reading']
            worst=min(min(y-LIMITS[0],LIMITS[1]-y)for y in r['levels_Vpk'])
            z=dict(key=key,khz=khz,calibration=m['fit'],request=m['request'],average=ref,pulse=row,
                delta=screen.compare(ref,r),worst_cycle_margin_V=worst,refined=None)
            if (ix,khz) in FINE and (not partial or f.base(folder,key,khz,5).with_suffix('.json').exists()):
                fine=sample(folder,key,m,d,khz,5)
                z.update(refined=fine,step_shift=screen.compare(r,fine['reading']))
            print('fit_review.py',key,khz,'margin mV',*[round(a*1000,4)for a in (worst,r['cycle18_margin_V'],r['margin_V'])],
                  'rms A',*[round(r['channels'][n]['rms_A'],5)for n in ['L1','L2','C17','C18']],flush=True)
            data['cases'].append(z)
    if not partial:
        assert len(data['cases'])==6 and sum(x['refined']is not None for x in data['cases'])==2
        if '--check'in sys.argv:assert read(OUT)==json.loads(json.dumps(data))
        else:OUT.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    return data


if __name__=='__main__':run(Path(sys.argv[1]),'--pilot'in sys.argv)
