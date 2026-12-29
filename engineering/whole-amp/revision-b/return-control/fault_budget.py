"""Separate load and part-count changes for the fault-hold variants. Baseline stays frozen."""
from collections import Counter
from math import ceil
import power
from fault_hold import OPTIONS
from package_space import fit

def changes(option):
    stages,nominal=OPTIONS[option]
    # U23 is the SDZ permit. Each timer has its own supervisor, pull and bypass.
    items=Counter({'supervisor':1+stages,'inv':1,'or':1,'and':1,'100n':4+stages,
            '100k':2+stages,'33k':2,'10n':1})
    if nominal==1000:items['1u']+=stages
    else:items['100n']+=3*stages
    return items

def delta(option):
    n=OPTIONS[option][0]
    high=3.4
    added=dict(stop_split=high/(.99*66000),CMOS=6e-6,supervisors=(1+n)*6e-6,
       SENSE=(1+n)*1.7e-6,MR=(1+n)*high/70000,RESET=(1+n)*high/99000,
       CT=n*1e-6,leak=17e-6,unallocated=30e-6)
    inc=sum(added.values())
    supply=inc+sum(power.controls().values())
    return dict(extra_uA={k:1e6*v for k,v in added.items()},extra_mA=1000*inc,V3_feed_mA=1000*supply,
        VP_15V75_extra_mW=15.75*inc*1e3,loss_5k1_mW=1e3*supply**2*5151,
        LDO_in_at_13V10_V=13.1-supply*5151,LDO_reserve_V=13.1-supply*5151-4.8,
        startup_min_transfer=supply*5151/(13.1-4.8),
        VP_stopped_new_uA=power_stopped(inc),VP_to_3mA_uA=3000-power_stopped(inc),
        V3_max_cap_uF=37.656+.12*(4+n)+.012,
        V3_step_min_V=3.207-(1.5784+.012*3.4)/20)

def power_stopped(inc):
    # Add 100 uA for the now VP-fed, stopped LED stack.
    return 2478.9252815247637+1e6*inc+100.

def population(option,prior,library):
    additions=changes(option)
    new=[]
    for p in prior:
        x=p.copy()
        x['increase']=additions[x['tag']]
        x['count']=int(x['count'])+x['increase']
        ratio=int(x['ratio'])
        x['rounding_trial']=ratio*ceil(max(int(x['min']),x['count'])/ratio)
        x['nominal_CNY']=round(x['count']*float(x['display_CNY']),6)
        assert int(x['total'])>=x['rounding_trial']
        new.append(x)
    return new,dict(additions=dict(additions),added=sum(additions.values()),
        positions=sum(p['count']for p in new),display_CNY=round(sum(p['nominal_CNY']for p in new),6),
        rounded_display_CNY=round(sum(p['rounding_trial']*float(p['display_CNY'])for p in new),6),
        space=fit(new,library))

def loads(option,prior,base):
    d=delta(option)
    offset=d['extra_mA']
    adjusted=[{k:(v if k=='key'else float(v)+offset)for k,v in row.items()}for row in prior]
    cases=[]
    for j2,drop,on in power.points():
        field=power.label(j2,drop,on)
        old=next(x for x in base['cases']if (x['J2_V'],x['D1_V'],x['right_on'])==(j2,drop,on))
        point=max(adjusted,key=lambda x:x[field])
        assert point['key']==old['case']
        current=point[field]
        add=current-base['additional_base_mA']
        assert abs(add-old['addition_mA']-offset)<1e-9
        hard=add+(j2-drop)*1e3/5049-d['V3_feed_mA']
        assert abs(hard-old['V3_short_add_mA'])<1e-9
        cases.append(dict(J2_V=j2,D1_V=drop,VP_V=j2-drop,right_on=on,case=point['key'],
            max_mA=current,addition_mA=add,V3_short_add_mA=hard,
            D1_mW=old['peak']['D1_mW']+offset*drop,
            fixed_24V770685_increment_W=.001*add*(24.77068499754-14.5),
            above={str(k):sum(x[field]>base['additional_base_mA']+k for x in adjusted)for k in (35,36,39)}))
    return adjusted,dict(**d,cases=cases)
