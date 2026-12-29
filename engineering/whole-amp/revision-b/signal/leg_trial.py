"""Fit the return once with a new LC pair. Solve the calibrated hot or cold endpoint at full input."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
from platform import machine
import leg_plan as plan
from leg_plan import snap,b,sha,read,rm,E
import carrier_jobs as j
import fitted_thermal as f
import carrier_record as account

TRIAL='744325650'
PLANS=read(plan.OUT)['rows']
RATE={'screen':[(20000,1200)],'fine':[(20000,2400)],'audio':[(20,1200),(1000,1200)]}


def arrange(part,pf,lo,side,hz,steps,cf,cg,switch=None,fixed=None):
    p=plan.PARTS[part]
    assert cf>0 and cg>0 and steps>=1200 and side in (0,1)
    assert pf in (0,500,1000) and lo in (.5,.6,.7)
    a=dict(plan.TOLERANCE)
    if fixed is not None:a.update(fixed=fixed[0],pot=fixed[1])
    l,c=p.lc(side)
    return dict(part=part,pf=pf,low=lo,high=166.9 if not side else 164.1,side=side,hz=hz,steps=steps,
        Cf_pF=cf,Cg_pF=cg,L_uH=l,C_nF=c,cal_choke_ohm=p.choke(side,False),choke_ohm=p.choke(side,True),
        room_switch_ohm=.09,switch_ohm=(.09 if side else .135)if switch is None else switch,
        rise_K=0 if side else 60,allowance=a)


def planned(mode,name=TRIAL):
    for option in PLANS:
        if option['part']!=name:continue
        v=option['selected']
        for hz,steps in RATE[mode]:
            for side in (0,1):
                yield arrange(name,option['pF'],option['low_ohm'],side,hz,steps,v['Cf_pF'],v['Cg_pF'])


def identity(q):
    return '-'.join(str(q[k])for k in ('pf','low','side','hz','steps'))


def build(folder,q):
    tol=f.Allowance(**q['allowance'])
    data,base,parts=f.m.fixture(folder,q['pf'],((q['Cf_pF'],),(q['Cg_pF'],)))
    corner=f.tt.selections(tuple(parts),q['hz'],tol)[q['side']]
    wire=dict(data['scenario']['adjust'],Rlowcopper=q['low'],Rhighcopper=q['high'])
    initial=b.replace(base,q['room_switch_ohm']+q['cal_choke_ohm'],q['L_uH'],q['C_nF'])
    cold,leg,gain=rm.make(initial,corner['before'],20,wire)
    assert abs(gain-rm.TARGET)<.00005
    trim=leg-tol.fixed
    assert 110.6<trim<.894*tol.pot-110.6,trim
    sign=q['side']*2-1
    adjusted=tol.fixed*(1-sign*tol.divider)+trim*(1-sign*tol.track)
    rf=rm.RF*(1+sign*tol.divider)
    warm=b.replace(base,q['switch_ohm']+q['choke_ohm'],q['L_uH'],q['C_nF'])
    for k,v in zip(rm.PARTS,corner['after'],strict=True):
        warm=rm.replace(warm,k,v)
    active=rm.replace(rm.trial.set_gain(warm,adjusted,20+sign*tol.bridge),'RLOW2',rf)
    hot,changed=f.drift(active,wire,q['rise_K'])
    d=rm.trial.change(hot,'VINPUT pedal 0 DC 0 AC 1',rm.trial.signal_source('pedal',q['hz'],1.35))
    summary=dict(initial_Vrms=gain,initial_leg_ohm=leg,trim_ohm=trim,final_leg_ohm=adjusted,rf_ohm=rf,
          bridge_dB=20+sign*tol.bridge,winding=changed,corner=corner,
          initial=rm.fixture_hash(cold),final=rm.fixture_hash(hot),transient=rm.fixture_hash(d))
    return cold,hot,d,summary


def simulate(folder,q):
    _,_,deck,meta=build(folder,q)
    hz=q['hz']
    n=q['steps']
    t,w=j.meter.capture(deck,hz,n)
    level=rm.trial.levels(t,w['fx_return'],hz)
    lo,hi=rm.LIMITS[str(hz)]
    peak=level['fundamental_Vpk']
    with patch.object(j.cm,'SWITCH',q['switch_ohm']):
        cycles=[j.cm.cycle(t,w,hz,deck,i,q['pf'])for i in (17,18)]
    for c in cycles:
        assert c['intervals']>=n-1 and 0<c['limits_V'][0]<c['limits_V'][1]<15
        assert abs(c['error_W'])<1.e-5
        for side,node in [('P','positive'),('N','negative')]:
            i2=c['rms_A'][node]**2
            assert abs(c['losses_W']['switch_'+side]-q['switch_ohm']*i2)<1.e-10
            assert abs(c['losses_W']['choke_'+side]-q['choke_ohm']*i2)<1.e-10
    return dict(case=identity(q),request=q,fit=meta,machine=machine(),level=level,limits_V=[lo,hi],
               margin_V=min(peak-lo,hi-peak),cycles=cycles)


def inputs():
    return {**j.params(),**f.dependencies(),**{p.name:sha(p)for p in [plan.OUT,plan.BAND,b.TABLE,
           *map(Path,[__file__,plan.__file__,b.__file__,b.a.__file__])]}}


class Session:
    def __init__(self,folder):
        self.folder=folder
        self.path=folder/'t05-leg'
        self.path.mkdir(exist_ok=True)
        self.inputs=inputs()
        self.fb=f.readings()

    def get(self,q,read_only=False):
        index=f.digest([q,self.inputs,self.fb])
        file=self.path/(index[:28]+'.json')
        if not file.exists():
            assert not read_only,(identity(q),q['Cf_pF'],q['Cg_pF'])
            result=simulate(self.folder,q)
            tmp=file.with_suffix('.tmp')
            assert self.inputs==inputs()
            tmp.write_text(json.dumps(dict(key=index,result=result),allow_nan=False)+'\n')
            tmp.replace(file)
            load=account.load_case(result)
            print('leg_trial.py',result['case'],q['part'],q['Cf_pF'],q['Cg_pF'],result['level']['fundamental_Vpk'],
                  result['margin_V'],load['demand_W'],load['rms_leg_A'],flush=True)
        data=read(file)
        assert data['key']==index and data['result']['request']==q
        return data['result']


if __name__=='__main__':
    session=Session(Path(sys.argv[1]))
    for arg in sys.argv[2:]:
        group,part,*only=arg.split(':')
        matched=0
        for q in planned(group,part):
            if only and identity(q)not in only:continue
            session.get(q)
            matched+=1
        assert matched>0 and (not only or matched==len(only))
