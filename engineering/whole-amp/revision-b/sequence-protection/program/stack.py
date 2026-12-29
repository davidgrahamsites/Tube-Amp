"""Count each surviving programming resistor after one component opens or shorts."""
from math import isclose,sqrt
from collections import Counter
from divider import UPPER,LOWER
from rails import T,TMAX,VREF_MAX,CEILING,EARLY,LATE,screen
import china

# Value in ohms, package and ordered quantities. The first two branches
# each use two equal parts in series. All stages below ADJ are in series.
UPPER_PATHS=((232,2),(232,2))
LOWER_STAGES=((12000,3),)*12+((2490,3),(180,3))
PACKAGES={
    '0805':(.13,150,155,2.2,1.45),'1206':(.25,200,155,3.4,1.8),
    'RX70-0.5W':(.5,500,125,22.5,12.5),'RX70-1W':(1.,1000,125,28,15.5),
    'RX70-2W':(2.,1000,125,38.5,18.5),'RX70-3W':(3.,1000,125,56.5,24.5)
}
CHIP={s[2]:s[3]for s in china.PARTS.values()}

def rating(pkg,r,v,typical):
    full,limit,cut,l,w=PACKAGES[pkg]
    cap=full*(cut-TMAX)/(cut-70)
    rmin=r*(1-T)
    worst=v*v/rmin
    return dict(package=pkg,ohm=r,voltage_bound_V=v,hot_W=cap,hot_effective_limit_V=min(limit,sqrt(rmin*cap)),
        power_bound_W=worst,nominal_at_same_bus_W=typical,hot_fraction=worst/cap,
        temperature_for_bound_C=cut-(cut-70)*worst/full if worst<=full else None,
        voltage_within_absolute=v<=limit,within_hot_rating=worst<=cap,
        nominal_already_over_hot=typical>cap)

def names(arm,index,n):
    return [f'{arm}{index+1:02}{chr(65+j)}' for j in range(n)]

def parts(upper,lower):
    return {key:(arm,value) for arm,groups in (('U',upper),('L',lower))
            for i,(value,n)in enumerate(groups)for key in names(arm,i,n)}

def solve(upper,lower,packages,mode='healthy',part=None):
    assert mode in ('open','short','healthy') and (mode=='healthy')==(not part)
    live=[]
    for i,(r,n)in enumerate(upper):
        if part in names('U',i,n):
            if mode=='open':continue
            n-=1
        live.append((r,n))
    stages=[]
    broken=not live
    for i,(r,n)in enumerate(lower):
        if part in names('L',i,n):
            if mode=='short':continue
            n-=1
            if n==0:
                broken=True
                continue
        stages.append((r,n))
    if broken:
        # There is no passive discharge path through this arm. Other loads
        # and the powered regulator need separate fault analysis.
        return dict(path=False,mode=mode,feedback_continuous=False,request=None,
                    initial_off_A=0.,off={},requested={},status='open chain')
    u=0. if not all(n for r,n in live)else 1/sum(1/(r*n)for r,n in live)
    l=sum(r/n for r,n in stages)
    s=screen(u,l,T)if u else None
    lo=s['request_V']['low']if s else None
    hi=s['request_V']['high']if s else None
    action='shorted feedback'if not u else (
        'over ceiling'if hi>=CEILING else 'inside trip span'if hi>=EARLY else
        'outside normal range'if not s['preserves_original_range']else 'inside normal range')
    # Bound a passive, unpowered rail at 300 V with all paths intact after
    # the stated fault. The separate regulated case only uses conditional
    # setpoints when the voltage request is within the 300 V ceiling.
    initial=CEILING/(u+l)
    imax=initial/(1-T)
    def chips(vtop,ilower,i,ideal_v):
        results={}
        for r,n in live:
            if not n:continue
            fraction=(1+T)/((1+T)+(n-1)*(1-T))
            pkg=packages[('U',r)]
            results[f'U{r}x{n}']=rating(pkg,r,vtop*fraction,(ideal_v/n)**2/r)
        for r,n in stages:
            pkg=packages[('L',r)]
            results[f'L{r}x{n}']=rating(pkg,r,ilower*r*(1+T)/n,(i/n)**2*r)
        return results
    off=chips(imax*u*(1+T),imax,initial,initial*u)
    requested=chips(VREF_MAX,s['high_steady_lower_A'],s['nominal_lower_A'],1.25)if u and hi<CEILING else {}
    return dict(path=True,mode=mode,feedback_continuous=bool(u),upper_ohm=u,lower_ohm=l,
        request=s,initial_off_A=initial,off=off,requested=requested,status=action)

def sweep(upper,lower,packages):
    items=parts(upper,lower)
    assert len(items)==sum(n for r,n in upper+lower)
    count=Counter(items.values())
    area=sum(PACKAGES[packages[key]][3]*PACKAGES[packages[key]][4]*qty for key,qty in count.items())
    assert isclose(sum(r/n for r,n in lower),LOWER)
    assert isclose(sum(1/(r*n)for r,n in upper),1/UPPER)
    groups={}
    solved=0
    for mode in ('open','short'):
        for name,(arm,r)in items.items():
            row=solve(upper,lower,packages,mode,name)
            solved+=1
            key=f'{mode}-{arm}-{r}'
            if key not in groups:groups[key]=dict(names=[],result=row)
            # Values and path count alone define symmetry in the studied options.
            assert groups[key]['result']==row
            groups[key]['names'].append(name)
    good=solve(upper,lower,packages)
    assert solved==2*len(items)
    assert good['request']['preserves_original_range']
    def worst(rows):
        values=[dict(**v,corner=k,group=key)for key,row in rows for k in ('off','requested')
                for v in row[k].values()]
        return max(values,key=lambda x:x['hot_fraction'])
    return dict(bodies=len(items),max_body_box_sum_mm2=area,individual_faults=solved,
        healthy=good,faults=groups,highest_intact=worst([('healthy',good)]),
        highest_fault=worst([(k,row['result'])for k,row in groups.items()]))

def run():
    parts_map=parts(UPPER_PATHS,LOWER_STAGES)
    assert Counter(v for arm,v in parts_map.values())=={x[2]:x[4]for x in china.PARTS.values()}
    q=sweep(UPPER_PATHS,LOWER_STAGES,{key:CHIP[key[1]]for key in parts_map.values()})
    assert q['bodies']==46 and q['individual_faults']==92 and len(q['faults'])==8
    assert q['highest_intact']['within_hot_rating'] and q['highest_fault']['within_hot_rating']
    faults={k:y['result']for k,y in q['faults'].items()}
    assert all(row['feedback_continuous']for row in faults.values())
    assert not faults['open-U-232']['request']['full_voltage_minimum_from_set_only']
    assert faults['short-U-232']['status']=='over ceiling'
    opened=faults['open-L-12000']['request']
    assert EARLY<opened['request_V']['high']<LATE
    return q
