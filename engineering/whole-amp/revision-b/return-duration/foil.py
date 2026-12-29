"""Transfer loaded per-leg admittance through the two sections of T05-A copper."""
from pathlib import Path
from math import pi
from functools import lru_cache
import json
import sys
import grades as g
import estimate as e
HERE=e.HERE
BAND=e.E/'leg-bands.json'
LINEAR=e.E/'leg-linear.json'
PHYSICAL={
 'ideal':(0.,0.),
 'first':(.00964,.00954),
 'thin':(.01427,.01408),
 'full':(.014,.016),
 'half':(.007,.008),
 'revised':(.00549,.00626),
 'narrow':(.00815,.0092),
 'heavy':(.0041,.005)}
K=1.2358
RAW=e.read(e.ORIGINAL)['cases'][:2]
GRADES=e.read(HERE/'grades.json')
LINE=e.read(LINEAR)['rows'][:2]
DATA=e.read(BAND)['rows'][:2]
EST=e.read(HERE/'estimate.json')
PULSED=EST['min_pulse_ratio']
MAXIMUM=EST['max_upper_V']
LIMITS=RAW[0]['limits_V']
SPREAD=(.75,1.,1.25)


@lru_cache(maxsize=500)
def loaded(i,cold,pre,post):
    q=RAW[i]['request']
    entry=LINE[i]['initial'if cold else 'final']
    s=2j*pi*entry['hz']
    assert entry['hz']==(1000 if cold else 20000)
    old=complex(*entry['Y_S'])
    l,c=DATA[i]['original']
    assert q['C_nF']==c and DATA[i]['key']==LINE[i]['key']
    assert DATA[i]['case']==RAW[i]['case'].replace('2400','1200')
    # Two equal output currents of opposite sign. The differential winding sees both legs.
    ybase=1/(1/old-s*l*1.e-6)
    ycap=s*c*1.e-9
    yw=ybase-ycap
    assert yw.real>0
    yw2=yw/(1+post*yw/2)
    z=(q['cal_choke_ohm']+q['room_switch_ohm'] if cold else q['choke_ohm']+q['switch_ohm'])+s*q['L_uH']*1.e-6
    return abs((1+z*ybase)/(1+(z+pre)*(ycap+yw2))*yw2/yw)


@lru_cache(maxsize=1024)
def base(i,grade,cg):
    item=RAW[i]
    sign=2*i-1
    origin=g.SPEC[grade][2]
    x=g.ends(grade,20000,1200.,origin)[i]
    y=GRADES['comparison'][grade]['endpoints'][i]
    cal=e.transfer(1000,x['before'],cg/origin)/e.transfer(1000,x['before'])
    post=e.transfer(20000,x['after'],cg/origin)/e.transfer(20000,x['after'])
    return cal,post,1+46000/(9100+y['trim']),1+y['rf']/y['final'],y['ratio'],sign


def case(i,grade,cg,route,spread=1.,fit=1.,extra=0.):
    pre,post=PHYSICAL[route]
    cal,post_scale,g0,g1,factor,sign=base(i,grade,cg)
    ref=loaded(i,True,pre*fit/K,post*fit/K)
    field=spread/(K if i else 1.)
    span=loaded(i,False,pre*field+extra,post*field)
    leg=46000/(g0/(cal*ref)-1)
    trim=leg-9100
    assert 110.6<trim<4359.4
    actual=1+46000*(1+sign*.0006)/(9100*(1-sign*.0006)+trim*(1-sign*.006))
    relative=factor*post_scale*span*actual/g1
    target=MAXIMUM if i else RAW[i]['level']['fundamental_Vpk']*PULSED
    at_18=RAW[i]['level']['fundamental_Vpk']*relative
    bounded=target*relative
    return dict(cg=cg,spread=spread,fit=fit,calibration=ref,loaded=span,wiper=trim,
          cycle_18_V=at_18,stress_V=bounded,margin_V=sign*(LIMITS[i]-bounded))


def score(grade,cg,route,spread):
    low=case(0,grade,cg,route,1+spread)
    high=case(1,grade,cg,route,1-spread)
    return min(low['margin_V'],high['margin_V'])


def best(grade,route,spread):
    res=max((score(grade,j/100,route,spread),j/100)for j in range(77900,78601))
    return dict(cg=res[1],guard=res[0])


def requirement(grade,route,cg):
    # Keep Cg, wiper and the nominal cold calibration fixed. Vary the fixed-resistor drift budget only.
    edges=[case(i,grade,cg,route,1.25-.5*i)for i in (0,1)]
    def margins(d):
        answer=[]
        for i,x in enumerate(edges):
            sign=2*i-1
            def gain(err):return 1+46000*(1+sign*err)/(9100*(1-sign*err)+x['wiper']*(1-.006*sign))
            answer.append(sign*(LIMITS[i]-x['stress_V']*gain(d)/gain(.0006)))
        return answer
    lo,hi=0.,.002
    if min(margins(0))<=0:limit=None
    else:
        for _ in range(50):
            d=(lo+hi)/2
            if min(margins(d))>0:lo=d
            else:hi=d
        limit=lo*1.e6/60
    return dict(limit_ppm=limit,at_10_ppm=margins(.0006),at_8_ppm=margins(.00048),at_5_ppm=margins(.0003))


def series(grade,route,target):
    a=best(grade,route,0.)
    b=best(grade,route,.25)
    strata={}
    for c in sorted({g.SPEC[grade][2],target,b['cg']}):
        low=[case(0,grade,c,route,t)for t in SPREAD]
        high=[case(1,grade,c,route,t)for t in SPREAD]
        assert all(v['wiper']==low[0]['wiper']for v in low)and all(v['wiper']==high[0]['wiper']for v in high)
        assert low[0]['margin_V']>=low[1]['margin_V']>=low[2]['margin_V']
        assert high[0]['margin_V']<=high[1]['margin_V']<=high[2]['margin_V']
        strata[str(c)]=dict(lower=low,upper=high)
    return dict(target=target,nominal=a,spread=b,tests=strata,screen=requirement(grade,route,b["cg"]))


def evaluate():
    for key in ('two','three'):
        for cg in (780.,784.,786.):
            for i,q in enumerate(RAW):
                actual=g.scale(q,key,cg)
                same=case(i,key,cg,'ideal')
                assert abs(actual['level_V']-same['cycle_18_V'])<1.e-8
    out={}
    for key in ('two','three'):
        out[key]={}
        for route in PHYSICAL:
            target=round(best(key,route,.25)['cg'],1)
            out[key][route]=series(key,route,target)
    return dict(inputs={p.name:e.sha(p)for p in (Path(__file__),BAND,LINEAR,e.ORIGINAL,HERE/'grades.json',
       HERE/'estimate.json')},paths_hot_ohm={k:list(v)for k,v in PHYSICAL.items()},factor=K,
       multiplier=list(SPREAD),rows=out,release=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    x=evaluate()
    out=HERE/'foil.json'
    if '--save'in sys.argv:
        out.write_text(json.dumps(x,indent=1,allow_nan=False)+'\n')
    assert e.read(out)==x
    for key,d in x['rows'].items():
        for k,t in d.items():
            q=t['tests'][str(t['target'])]
            print(key,k,t['target'],round(t['nominal']['guard']*1000,2),round(t['spread']['guard']*1000,2),
                  [[round(y['margin_V']*1000,2)for y in q[edge]]for edge in ('lower','upper')])
