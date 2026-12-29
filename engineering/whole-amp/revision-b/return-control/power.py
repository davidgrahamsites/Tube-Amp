"""Static carrier substitution with independent rail budgets. Keep charge cases separate."""
from itertools import product
from drive import led,MAX

RAILS=(14.5,15.,15.4)
DROPS=(0.,.9)
L3=3.40

def controls():
    # Include noncoincident currents. 90 uA is a trial allowance, not a data-sheet maximum.
    components=dict(contacts=3*L3/((100000+5100)*.99),reset=4*L3/99000,
        MR=4*L3/70000,CT=2*L3/(166000*.99),supervisors=4*6e-6,sense=4*1.7e-6,
        CMOS=6*2e-6,stop=L3/(66000*.99),gate=4*L3/(500000*.99),level=2*L3/(210000*.99),
        run_ref=L3/(320000*.99),bleeder=L3/(28800*.99),leak=44e-6,additional=90e-6)
    return components

def rails(j2,vp):
    v3=sum(controls().values())
    c=dict(digital=v3,U2_drive=vp/.99*(3/102000+1/100000)+24e-6,
        reference=vp/(2510000*.99),comparators=50e-6,C25=50e-6)
    # Sensor divider U7 takes RAW. The third TLV6700 and RUN divider take VA.
    d=dict(raw_trip=j2/(349800*.99),monitor=13e-6,run=j2/((1e6/1.5+1e4)*.99),
           gate=2*j2/99000)
    return c,d

def label(j2,d,on):
    return 'J2_%d_drop_%d_%s_mA'%(round(10*j2),round(10*d),'on'if on else'off')

def points():
    return product(RAILS,DROPS,(False,True))

def former(j2,vp):
    ctl=vp*(1/5100+1/6800+2/102000+1/100000)/.99+24e-6
    r=1/(1/267+1/2000+1/10000)
    return ctl+2*j2/99000+1.3/(.99*r)+.00012

def totals(x,j2,d,on,bd):
    vp=j2-d
    drive,extra=rails(j2,vp)
    side='right_on_mA'if on else'right_off_mA'
    bridge=.001*(bd['12'][side]+(bd['18'][side]-bd['12'][side])*(vp-12)/6)
    keep=dict(bridge=bridge,field=float(x['field_W'])/vp,
          R1=float(x['divider_15_A'])*max(1.,vp/15.),analog=float(x['analog_A']),
          bulk=float(x['bulk_A']),VP_sense=vp/(343000*.99),PARK=vp/(86400*.99))
    drive['LED']=led()['led_A']
    vpi=sum(keep.values())+sum(drive.values())
    current=vpi+sum(extra.values())+.005
    return dict(VP_keep_A=keep,VP_new_A=drive,VP_current_A=vpi,extra_A=extra,
        VA_original_A=.005,RAW_A=current,check_A=sum(keep.values())+.005+former(j2,vp),
        D1_mW=vpi*d*1e3,carrier_input_W=j2*current)

def compare(baseline,prior,bd,allocation):
    assert len(baseline)==len(prior)==576
    result=[dict(key=r['key'])for r in baseline]
    assert len(set(r['key']for r in result))==576
    first=[]; error=0.
    for j2,d,on in points():
        name=label(j2,d,on)
        costs=[]
        for x,z,row in zip(baseline,prior,result,strict=True):
            assert x['key']==z['key']
            info=totals(x,j2,d,on,bd)
            raw=info['RAW_A']*1000
            old=float(z['reference_'+name])
            diff=abs(old-info['check_A']*1e3)
            error=max(error,diff)
            assert diff<1e-9
            row[name]=raw
            costs.append(raw)
        big=max(costs)
        i=costs.index(big)
        extra=big-allocation*1000
        first.append(dict(J2_V=j2,D1_V=d,VP_V=j2-d,right_on=on,case=baseline[i]['key'],
          max_mA=big,min_mA=min(costs),addition_mA=extra,
          previous_mA=float(prior[i]['reference_'+name]),
          V3_short_add_mA=extra+1000*((j2-d)/5049-sum(controls().values())),
          lit_upper_add_mA=extra-1000*2*(L3/70000+L3/99000)+.021,
          above={str(k):sum(v>allocation*1e3+k for v in costs)for k in (0,35,39)},
          fixed_24V770685_increment_W=extra*.001*(24.77068499754-14.5),
          peak=totals(baseline[i],j2,d,on,bd)))
    return result,dict(rows=len(result),points=len(first)*len(result),rebuild_error_mA=error,
        additional_base_mA=allocation*1000,cases=first)

def losses(stopped):
    control,b=rails(MAX,MAX)
    digital=control['digital']
    # R9 covers the full FAULTZ path. The 100k pull-up on RUN is in the old VA reserve.
    previous={k:v for k,v in stopped.items() if k not in ('R8_uA','R9_uA','R13_uA','J4_uA')}
    stop=sum(previous.values())+sum(control.values())*1e6
    r=5100
    return dict(digital_items_uA={k:v*1e6 for k,v in controls().items()},
       digital_mA=digital*1e3,VP_new_mA=sum(control.values())*1e3,
       V3_output_mW=L3*digital*1000,VP_digital_mW=MAX*digital*1e3,
       LDO_after_series_min_V=13.10-digital*r*1.01,series_5k1_mW=digital**2*r*1.01*1e3,
       startup_peak_mA=MAX/(r*.99)*1000,startup_series_mW=MAX**2/(r*.99)*1000,
       stopped_VP_prior_uA=previous,stopped_total_uA=stop,stopped_left_uA=3000-stop,
       TLV1814_total_mW=MAX*1e3*(50e-6+2*MAX/100980),
       max_43k2_mW=(MAX+.70)**2/(43200*.99)*1e3,
       max_10k_mW=(MAX+.70)**2/9900*1e3,
       V3_startup_charge_uC=1.2*MAX+L3*(36+10*.12+3*.12+4*.024)+4*.007,
       C25_charge_uC=120*MAX,C25_energy_mJ=.5*.120*MAX**2,
       aggregate_logic_90uA_used_mW=90e-3*MAX)
