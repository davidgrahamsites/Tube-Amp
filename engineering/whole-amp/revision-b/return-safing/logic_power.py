"""Static control losses and separate current substitutions on all saved F heat cases."""
from itertools import product
from math import inf
from logic import TAG,TRIAL,LIGHT,F,RAIL,MIN,OPEN,WIRE,PROBE,point,corners
from records import E,D,read
import cutoff


def branch(name,values,v,high):
    contacts=(0.,WIRE) if (name=='sdz')==high else (OPEN,inf)
    if name=='mode':contacts=(inf,)
    rows=[]
    for (a,b,p),sw,load,current in product(corners(name,values),contacts,(PROBE,inf),
                                          (0.,50e-6 if high else -5e-6)):
        r=point(name,a,b,p,v,sw,load,current)
        u,x,i=r['command'],r['pin'],r['feed']
        assert -1e-10<=u<=v+1e-10 and -1e-10<=x<=v+1e-10
        toward=v-u if name=='mute' else u
        pull=toward*toward/a if a else 0.
        contact=0. if name=='mode' else (i+u/a if name=='sdz' else (v-u)/a-i)
        outside=0. if sw==inf else contact*contact*sw
        watts=[pull,i*i*b,x*x/p]
        pins=x*current
        total=sum(watts)+pins+x*x/load+outside
        assert abs(v*r['supply']-total)<1e-11
        rows.append(dict(supply_mA=r['supply']*1000,command_mA=abs(contact)*1000,
             pull_mW=1000*pull,feed_mW=1000*watts[1],shunt_mW=1000*watts[2],
             pin_mW=pins*1000,contact_mW=outside*1000,total_mW=total*1000))
    return dict(cases=len(rows),maximum={k:max(t[k]for t in rows)for k in rows[0]},
            min_supply_mA=min(t['supply_mA']for t in rows))


def control(values):
    states=[]
    for v in (MIN,14.25,15.,RAIL):
        options={(k,high):branch(k,values,v,high)for k in TAG for high in ([True]if k=='mode'else [False,True])}
        for enable,play,fault in product((False,True),repeat=3):
            paths=[options[k,h]for k,h in zip(TAG,(True,enable,not play),strict=True)]
            # For either polarity the net rail contribution of a reverse pair is <= one allowance.
            leak=3*values[-1]*1000
            fa=v/99000*1000 if fault else 0.
            demand=sum(r['maximum']['supply_mA']for r in paths)+leak+fa
            states.append(dict(VP=v,enable_closed=enable,play_closed=play,fault_low=fault,
                 demand_mA=demand,demand_mW=demand*v,count=sum(t['cases']for t in paths)))
    a,h,p,b,z,leak=values
    upper=RAIL*(1/a+1/h+2/b+1/1e5)/.99+3*leak
    # Use a separate full-voltage condition including 0.35 V either side for part stresses.
    lim=100*(155-90)/85
    volt=RAIL+.70
    parts={k:volt**2/(r*.99)*1e3 for k,r in zip(
        ('R8','R9','R10','R11','R12','R13','R14','R15','R16'),(b,1e5,a,b,z,h,b,p,z),strict=True)}
    return dict(states=states,branches={n+'_'+str(k):v for (n,k),v in options.items()},
       high=max(states,key=lambda q:q['demand_mA']),full_rail_mA=1000*upper,
       full_rail_mW=1000*upper*RAIL,max_static_mW={k:RAIL**2/(volt**2)*v for k,v in parts.items()},
       parts_with_0V70_mW=parts,derated_at_90C_mW=lim,
       margin_at_90C_mW=lim-max(parts.values()))


def replace(x,new_mA):
    # Recover U1 input current from output power and heat. R1 remains on VP.
    p=x['parts_W']
    old=x['contact_and_pin_model']
    f=sum(p['R'+str(i)]for i in (3,4,5,6,18,19))+x['U2_pin_W']-old['pin_W']-x['import_W']
    old_u1=(p['U1']+f)/15
    assert .001<old_u1<.002
    assert abs(old['current_A']*15.-sum(old['loss'].values())-old['pin_W']-old['outside_W'])<1e-10
    # Do not remove copper, prior U2 reserves, capacitor loss or previous switching losses.
    stay=x['active_15V_A']-old['current_A']-old_u1
    # The new D1 needs its load current in operation. Reverse leakage applies in isolation only.
    vp=stay+new_mA*.001+15.75/(343000*.99)+15.75/(86400*.99)
    led=cutoff.switches()['both_raw_mA']*.001
    raw=vp+.005+led
    return dict(original_mA=x['active_15V_A']*1e3,U1_removed_mA=old_u1*1e3,
        controls_removed_mA=old['current_A']*1e3,VP_mA=vp*1e3,RAW_mA=raw*1e3,
        D1_at_0V9_mW=vp*900.,RAW_if_charging_mA=(raw-.005+cutoff.held_rail(cutoff.threshold(249800.))['charging_peak_A'])*1e3)


def loads(new_mA):
    data=read(E/'board-loads.json')['results']
    assert len(data)==576 and max(abs(x['residual_W'])for x in data.values())<1e-8
    cases={name:replace(x,new_mA)for name,x in data.items()}
    output={}
    for name in ('idle','bound-low','bound-high'):
        group={k:x for k,x in cases.items()if data[k]['code']==name}
        assert len(group)==192
        worst=max(group,key=lambda k:group[k]['RAW_mA'])
        output[name]=dict(count=len(group),above_59mA6=sum(r['RAW_mA']>59.6 for r in group.values()),
             worst=worst,worst_terms=group[worst],
             limits={k:[min(x[k]for x in group.values()),max(x[k]for x in group.values())]for k in group[worst]})
    adj=read(E/'adjustment.json')['cases']
    assert len(adj)==72
    return dict(count=len(data),groups=output,adjustments=len(adj),max_J1_Vpk=max(x['J1_Vpk']for x in adj.values()),
         max_U1_Vpk=max(x['U1_Vpk']for x in adj.values()),max_AC_rms_A=max(x['feed_rms_A']for x in data.values()))


def residual():
    before=read(D/'evidence/limits.json')['budget']['VP_items']
    b=TRIAL[3]*.99
    # The prior inventory charged R8, R9, J4, R13, leakage and the proposed monitoring loads.
    now=dict(before,R8_uA=16.05e6/b,R13_uA=16.05e6/(b+TRIAL[1]*.99)+15.75,
             pair_allowance_uA=3*8.)
    return dict(items_uA=now,total_uA=sum(now.values()),to_3mA_uA=3000-sum(now.values()))


def result():
    sets={k:control(v)for k,v in [('F',F),('light',LIGHT),('clamped',TRIAL)]}
    raw=sets['clamped']['full_rail_mA']
    current=loads(raw)
    return dict(controls=sets,board=current,stopped_VP=residual())
