"""Estimate timing, feedback and contact sensitivities. No simulation and no changed voltage limits."""
from pathlib import Path
from hashlib import sha256
import math
import json
import sys

HERE=Path(__file__).resolve().parent
REV=HERE.parent
E=REV/'evidence'
ORIGINAL=E/'choke-fitted.json'
HOLD=(E/'tone-hold-choke-1-600-720.json',E/'tone-hold-choke-2-600-720.json',
      E/'tone-hold-choke-2-1200-360.json')
PULSE=HERE/'pulse-reference.json'
TRAVEL=E/'wiper-range.json'
DESIGNS={'original':(5760,38200,.0015),'same':(5760,38200,.0006),
         'wide':(6800,42000,.0006),'selected':(9100,46000,.0006)}
RF=38200
AT=784.0


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def read(p):
    x=json.loads(p.read_bytes())
    assert not x['release'] and not x['hardware_verified']
    return x


def hold_metrics(r,x):
    _,i,steps,duration=x['key'].split(':')
    i,steps,duration=map(int,(i,steps,duration))
    case=r['cases'][i-1]
    assert x['script']==sha(REV/'return-match'/'tone_hold.py')
    assert x['generator']==r['generator'] and x['fixture']==case['fit']['transient']
    assert x['limit_V']==case['limits_V'] and x['parent']==sha(ORIGINAL)
    assert x['request']==case['request']and x['duration_s']==duration/20000
    w=x['windows']
    assert [z['cycle']for z in w]==list(range(18,duration+1))
    for j,z in enumerate(w):
        if j:assert z['change_V']==z['Vpk']-w[j-1]['Vpk']
        assert z['margin_V']==min(z['Vpk']-x['limit_V'][0],x['limit_V'][1]-z['Vpk'])
        assert abs(z['input_Vpk']-1.35)<6/steps**2
    return dict(key=x['key'],steps=steps,count=len(w),first_outside=next((z['cycle']for z in w if z['margin_V']<0),None),
       minimum_V=min(z['margin_V']for z in w),last_movement_V=w[-1]['change_V'],
       rise_V=w[-1]['Vpk']-w[0]['Vpk'],levels=[w[y['end']-18]for y in x['power']])


def transfer(hz,parts,cscale=1.):
    top,bottom,r1,r2,ci,cf,cg,chip,co=parts
    cg*=cscale
    s=2j*math.pi*hz
    z=top+1/(s*ci)
    a=1+s*cg*(r1+r2)+s*s*r1*r2*cf*cg
    b=s*cg*(1+s*r2*cf)
    return abs((chip/(chip+1/(s*co)))/(a*(1+z/bottom)+z*b))


def predict(row,cg,design):
    fixed,rf,drift=DESIGNS[design]
    q,fit=row['request'],row['fit']
    sign=2*q['side']-1
    before=fit['corner']['before']
    after=fit['corner']['after']
    assert abs(transfer(q['hz'],after)/transfer(1000,before)-fit['corner']['proxy'])<1.e-11
    keep=(q['pf'],q['low'])!=(1000,.7)
    scale=1 if keep else cg/q['Cg_pF']
    cold=transfer(1000,before,scale)/transfer(1000,before)
    warm=transfer(q['hz'],after,scale)/transfer(q['hz'],after)
    old=1+RF/fit['initial_leg_ohm']
    leg=rf/(old/cold-1)
    trim=leg-fixed
    assert 110.6<trim<4359.4
    z=fixed*(1-sign*drift)+trim*(1-sign*.006)
    ff=rf*(1+sign*drift)
    gain=(1+ff/z)/(1+fit['rf_ohm']/fit['final_leg_ohm'])
    ratio=gain*warm
    level=row['level']['fundamental_Vpk']*ratio
    lo,hi=row['limits_V']
    return dict(case=row['case'],Cg_pF=q['Cg_pF'] if keep else cg,design=design,initial=leg,trim=trim,
        final=z,rf=ff,level_V=level,ratio=ratio,margin_V=min(level-lo,hi-level))


def travel(fixed,rf,span):
    x=read(TRAVEL)
    a,b=x['cold']['spans'][span]['bounds_ohm']
    ideal=[a*rf/RF,b*rf/RF]
    z=x['combined_fixed_tolerance']
    reserve=x['reserved_at_each_end_ohm']
    reach=[fixed*(1+z)+reserve,fixed*(1-z)+5000*x['guaranteed_fraction']-reserve]
    return dict(R909=fixed,Rf=rf,need=ideal,reach=reach,left=[ideal[0]-reach[0],reach[1]-ideal[1]])


def sensitivity(pred,cg,pulses,long,limits):
    # Transfer the old cycle-18 pulse ratio and old 600-step maximum. The new endpoints need direct proof.
    low,high=pred
    lo,hi=limits
    line=low['level_V']*pulses
    held=long*high['ratio']
    errors=[]
    for row,y,bound,sign in ((low,line,lo,1),(high,held,hi,-1)):
        g=row['final']
        f=row['rf']
        gain=1+f/g
        contact=f/(gain*bound/y-1)-g
        margins=[sign*(y*(1+f/(g+sign*error))/gain-bound)for error in (10,50)]
        errors.append(dict(extra_R_to_limit=contact,margins_10_50_V=margins))
    return dict(cg=cg,low_margin_V=line-lo,high_margin_V=hi-held,worst_V=min(line-lo,hi-held),
           contact=errors)


def screen():
    r=read(ORIGINAL)
    cases=r['cases']
    old=[read(p) for p in HOLD]
    hold=[hold_metrics(r,x)for x in old]
    s=[x['windows'] for x in old]
    delta=max(abs(a['Vpk']-b['Vpk'])for a,b in zip(s[1],s[2]))
    assert len(cases)==54 and len(s[1])==703 and len(s[2])==343
    original=read(PULSE)['rows'][0]
    drop=min(x/y for p in original['aligned'] for x,y in zip(p['pulse']['cycles_14_to_18_V'],
                                                            original['averaged']['cycles_14_to_18_V'],strict=True))
    max_seen=max(z['Vpk'] for z in s[1])
    limits=cases[0]['limits_V']
    compare={}
    for key,(fixed,rf,drift) in DESIGNS.items():
        rows=[predict(row,AT,key)for row in cases]
        if key=='original':
            assert all(abs(predict(c,784.5,key)['ratio']-1)<1e-13 for c in cases)
        score=lambda cg:sensitivity([predict(x,cg,key)for x in cases[:2]],cg,drop,max_seen,limits)
        grid=[score(n/100)for n in range(78100,78701)]
        ok=[x['cg']for x in grid if x['worst_V']>0]
        best=max(grid,key=lambda x:x['worst_V'])
        compare[key]=dict(parts=[fixed,rf,drift],control=travel(fixed,rf,'extra_5pct'),
            wiper_limits=[min(x['trim']for x in rows),max(x['trim']for x in rows)],
            grid_interval_pF=[min(ok),max(ok)]if ok else None,best=best,
            trials=[score(cg)for cg in (783.75,784.,784.25,784.5)],
            margins={str(hz):min((x for x,c in zip(rows,cases)if c['request']['hz']==hz),key=lambda x:x['margin_V'])
                for hz in (20,1000,20000)},endpoints=rows[:2])
    assert compare['original']['best']['worst_V']<0
    assert compare['selected']['trials'][1]['worst_V']>compare['wide']['trials'][1]['worst_V']>0
    return dict(inputs={p.name:sha(p)for p in (*HOLD,ORIGINAL,TRAVEL,PULSE,Path(__file__))},
        held=hold,step_difference_V=delta,max_upper_V=max_seen,min_pulse_ratio=drop,designs=compare,
        control_options=[travel(f,46000,'extra_5pct') for f in (6800,9100,10000)],
        release=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    z=screen()
    path=HERE/'estimate.json'
    if '--save'in sys.argv:
        path.write_text(json.dumps(z,allow_nan=False,indent=1)+'\n')
    assert json.loads(path.read_bytes())==z
    print('delta',z['step_difference_V'],'ratio',z['min_pulse_ratio'])
    for k,v in z['designs'].items():
        y=v['trials'][1]
        print(k,v['grid_interval_pF'],'best CG',v['best']['cg'],'margin',round(v['best']['worst_V'],5),
             'at 784',*[round(y[n],5)for n in ('low_margin_V','high_margin_V')],v['wiper_limits'])
        print('contact',*[round(a['extra_R_to_limit'],3)for a in y['contact']])
