"""Current-bounded LED string. These control assumptions remain separate from the base trial."""
from itertools import product
from math import inf
from logic import TRIAL,RAIL,OPEN,PROBE,KNEE,CW,UP,point,source,corners,low_face,static,clamp
import feed
import cutoff

TIGHT=(6100.,7800.,50000.,102000.,42000.,8e-6)
SHORT=(10000.,6800.,50000.,102000.,43200.,8e-6)
STOCK={'reference':TRIAL,'reduced':TIGHT,'local':SHORT}


def current(v):
    set_r=1/(1/267+1/2000+1/10000)
    low=1.2/(set_r*1.01)
    high=1.3/(set_r*.99)
    high_string=high+.0001+20e-6
    low_led=low-.0001-20e-6-1.5/99000
    # The bypass gate pulls come from held VA. In steady service VA cannot exceed J2.
    gate_upper=2*v/99000
    pull=101000
    gate_low=(9.5418-10e-6*pull)/(1+pull/OPEN)-10*high_string
    on_gate_max=33*(v/99000+10e-6)
    limit=2*1e3/6.
    normal=high_string*(limit*1.01+10+10)
    slow=high_string*(limit*1.01+10+33)
    return dict(v=v,Rset_ohm=set_r,Rlimit_ohm=limit,min_output_mA=low*1000,
        max_output_mA=high*1000,min_LED_mA=low_led*1000,max_LED_mA=high_string*1000,
        Q4_gate_min_V=gate_low,Q4_released_gate_max_V=on_gate_max,short_pair_V=10*high_string,
        available_10ohm_V=v-6.-1.3-normal,available_33ohm_V=v-6.-1.3-slow,
        limit_short_mA=v/(limit*.99)*1000,short_single_part_mW=1e3*v*v/(4*990),
        Rset_mW=1e3*1.3**2/(set_r*.99),regulator_ceiling_mW=1e3*high_string*v,
        arm_gate_mA=1000*gate_upper,combined_A=high_string+gate_upper,
        original_mA=1000*2*v/(4*494.01),minimum_J2_V=6+1.3+normal+5,
        input_bypass_mJ=.5*120e-9*v*v*1e3,charge_delay_example_ms=120e-9*v/low_led*1e3)


def front_limit(values,u,wire_pF):
    a=low_face('sdz',values,u=u)
    a['cmd_uA']+=UP*(CW-wire_pF*1e-12)*1e6
    a['rate_V_ms']=min(a['pin_uA']/30*1000+315,315+a['cmd_uA']/wire_pF*1000)
    return a


def retention(values,u):
    # Limit only the J4 command capacitance in the alternative short-wire case.
    wire=50. if values==SHORT else 150.
    high={p:static(p,values,13.1)for p in ('sdz','mute','mode')}
    low={'sdz':front_limit(values,u,wire),'mute':low_face('mute',values,u=.08)}
    # J5 with 7.8k has more pin drive at the low face and more command margin.
    clamp_current={p:clamp(p,values)for p in high}
    return dict(high_logic=high,low_logic=low,limits=clamp_current,
        full_J4_pF=front_limit(values,u,150.),wire_limit_pF=wire,
        pin_logic_ok=all(z['min_high_V']>=2 for z in high.values())and
            all(min(z['cmd_uA'],z['pin_uA'])>=0 for z in low.values()))


def reduced_rows(rows):
    # The same source row, control allowance and VP power conversion as the first study.
    mode,base=feed.inputs()
    changes=[]
    for r in rows:
        line=dict(key=r['key'])
        for v,d in product(feed.RAILS,feed.DROPS):
            added=current(v)['combined_A']
            for on in (False,True):
                for label,values in STOCK.items():
                    key=label+'_'+feed.label(v,d,on)
                    x=feed.stress(r,mode,v,d,on,controls=values,led=added)
                    line[key]=1000*x['RAW_A']
        changes.append(line)
    return changes


def compare(rows):
    mode,base=feed.inputs()
    result=[]
    for v,d,on in product(feed.RAILS,feed.DROPS,(False,True)):
        for label,values in STOCK.items():
            key=label+'_'+feed.label(v,d,on)
            peak=max(rows,key=lambda r:r[key])
            result.append(dict(case=label,J2_V=v,drop_V=d,right_on=on,highest_key=peak['key'],
               total_mA=peak[key],addition_mA=peak[key]-1000*base,
               exceed={str(k):sum(r[key]>base*1000+k for r in rows)for k in (35,38,39,40)}))
    return result


def result(rows):
    a=cutoff.threshold(249800.)
    drain=5+2*15.75/99
    reserve=cutoff.decay(240.,drain,a,513.99,56.4)
    return dict(hold=reserve,gate_low_VA_steady=14.25-1.25-.001*drain*(2*503.99/3),
        arm_after_open_ms=120e-9*15.75/(.0002-15.75e-6-20e-6)*1e3,driver=[current(v)for v in (13.10,14.25,14.5,15.,15.4,15.75)],
        states={k:retention(v,.412 if k=='reduced' else .36 if k=='local' else .35)for k,v in STOCK.items()},
        comparisons=compare(rows))
