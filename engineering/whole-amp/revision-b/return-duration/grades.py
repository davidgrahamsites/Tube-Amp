"""Apply one documented drift per active filter resistor, with the original 1 kHz reference."""
from functools import lru_cache
from itertools import product
from pathlib import Path
import json
import sys
import numpy as np
import estimate as e

HERE=e.HERE
# R4 resistance, R3–R6 temperature coefficient in ppm/K, and installed Cg for 1,000 pF and 0.7 Ω.
SPEC={
 'reference':(5110,(10,10,10,10),784.),
 'listed':(5110,(25,25,25,25),784.),
 'two':(5110,(10,25,25,10),784.),
 'three':(5100,(10,10,25,10),784.3)}
THERMAL=60


@lru_cache(maxsize=200)
def ends(case,hz,cf,cg):
    r4,ppm,_=SPEC[case]
    nominal=np.asarray([43200,r4,5490,10000,2.2e-6,cf*1.e-12,cg*1.e-12,60000,1.5e-6])
    # Two zero-stray flags create four identical copies in the original 524,288-case enumeration.
    signs=np.array(list(product((-1,1),repeat=9)))
    error=np.array([.001]*4+[.05,.0005,.0005,.20,.05])
    cal=nominal*(1+signs*error)
    thermal=np.array([*[x*1e-6*THERMAL for x in ppm],.02,.0018,.0018,0,.02])
    drift=np.insert(np.array(list(product((-1,1),repeat=8))),7,0,axis=1)*thermal*nominal
    assert len(cal)*len(drift)==131072
    cold=e.transfer(1000,cal.T)
    record=[None,None]
    for j in range(0,len(cal),64):
        final=cal[j:j+64,None,:]+drift[None,:,:]
        ratios=e.transfer(hz,final.transpose(2,0,1))/cold[j:j+64,None]
        for i,op in enumerate((np.argmin,np.argmax)):
            row,col=np.unravel_index(op(ratios),ratios.shape)
            value=float(ratios[row,col])
            if record[i] is None or (1-2*i)*(value-record[i]['proxy'])<0:
                record[i]=dict(before=cal[j+row].tolist(),after=final[row,col].tolist(),proxy=value)
    return record


def tested_cg(q,case):
    return SPEC[case][2] if (q['pf'],q['low'])==(1000,.7) else q['Cg_pF']


def scale(row,case,cg=None):
    q=row['request']
    if cg is None:cg=tested_cg(q,case)
    data=ends(case,q['hz'],q['Cf_pF'],cg)[q['side']]
    old=row['fit']
    base=old['corner']
    k=e.transfer(1000,data['before'])/e.transfer(1000,base['before'])
    gain=(1+e.RF/old['initial_leg_ohm'])/k
    fixed,rf,drift=e.DESIGNS['selected']
    sign=2*q['side']-1
    trim=rf/(gain-1)-fixed
    assert 110.6<trim<4359.4
    active=fixed*(1-sign*drift)+trim*(1-sign*.006)
    f=rf*(1+sign*drift)
    a=(1+f/active)/(1+old['rf_ohm']/old['final_leg_ohm'])
    b=e.transfer(q['hz'],data['after'])/e.transfer(q['hz'],base['after'])
    y=row['level']['fundamental_Vpk']*a*b
    lo,hi=row['limits_V']
    return dict(case=row['case'],cg=cg,trim=trim,rf=f,final=active,ratio=a*b,level_V=y,margin_V=min(y-lo,hi-y))


def study():
    original=e.read(e.ORIGINAL)['cases']
    baseline=e.read(HERE/'estimate.json')
    pulse=baseline['min_pulse_ratio']
    long=baseline['max_upper_V']
    compare={}
    for key,(r4,ppm,cg) in SPEC.items():
        rows=[scale(row,key) for row in original]
        trials=[]
        for p in sorted({784.,784.25,784.3,784.5,cg}):
            x=[scale(row,key,p)for row in original[:2]]
            trials.append(e.sensitivity(x,p,pulse,long,original[0]['limits_V']))
        short={str(hz):min([r for r,q in zip(rows,original,strict=True)if q['request']['hz']==hz],
            key=lambda r:r['margin_V'])for hz in (20,1000,20000)}
        if key=='reference':
            for actual,expected in zip(rows,original,strict=True):
                check=e.predict(expected,cg,'selected')
                assert abs(actual['level_V']-check['level_V'])<1e-8
        compare[key]=dict(r4_ohm=r4,ppm_per_K=list(ppm),Cg_pF=cg,trials=trials,
            retained=next(x for x in trials if x['cg']==cg),smallest_short=short,
            endpoints=rows[:2],wiper_minmax=[min(x['trim']for x in rows),max(x['trim']for x in rows)])
    y={k:v['retained']['worst_V']for k,v in compare.items()}
    assert y['listed']<0<y['two']<y['three']<y['reference']
    return dict(inputs={p.name:e.sha(p)for p in (Path(__file__),e.ORIGINAL,HERE/'estimate.json',
         HERE/'resistors.json')},comparison=compare,release=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    x=study()
    p=HERE/'grades.json'
    if '--save'in sys.argv:
        p.write_text(json.dumps(x,allow_nan=False,indent=1)+'\n')
    assert json.loads(p.read_bytes())==x
    for k,v in x['comparison'].items():
        r=v['retained']
        print(k,v['wiper_minmax'],r['low_margin_V'],r['high_margin_V'],
          [(k,a['case'],round(a['margin_V'],4))for k,a in v['smallest_short'].items()])
