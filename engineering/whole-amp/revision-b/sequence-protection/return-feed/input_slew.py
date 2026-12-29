"""Check an initially discharged +15 V branch. Do not edit B1-T."""
from itertools import product
from charge import rising,after,WAIT

def shared():
    # A capacitor across the LT3086 setting chain starts with its own
    # voltage. Use a finite 100 us edge even for the first reference step.
    results=[]
    for f,i,u,c,prior in product((.995,1.005),(49.,51.),(.392,.408),(9.,11.),(0.,.25,.5,1.)):
        r=291990*f
        seconds=r*c*1.e-9
        settled=u+i*1.e-6*r
        v0=u+prior*(settled-u)
        edge=v0/.1
        slope=(settled-v0)/seconds/1000
        # Capacitor C30 at the driver is distinct from C30 on Power.
        results.append(dict(ohm=r,uA=i,C_nF=c,fraction=prior,first_V=v0,
            final_V=settled,dc_ms=4.2*settled*c/i,
            tau_ms=1000*seconds,edge_V_ms=edge,tail_V_ms=slope,
            C30_edge_mA=1.2*edge,C30_tail_mA=1.2*slope))
    assert len(results)==64
    return dict(settings=len(results),nominal_V=.4+50.e-6*291990,
        nominal_ms=4.2*(.4+50.e-6*291990)*10/50,
        fastest_tail_V_ms=max(r['tail_V_ms'] for r in results),
        cold_initial_mA=max(r['C30_edge_mA'] for r in results if r['fraction']==0),
        charged_initial_mA=max(r['C30_edge_mA'] for r in results),
        dc_V=[min(r['final_V'] for r in results),max(r['final_V'] for r in results)],
        fails_from_C30_alone=sum(r['C30_edge_mA']>98.600421 for r in results),
        rail_changed=False,all_results=results)


def switch(state):
    # TI table 2, typical 10–90% rise times. Do not extrapolate a guaranteed
    # rate or assume that the typical test load equals the driver.
    typical={12.:2.085,18.:3.115}
    model=[.8*u/t for u,t in typical.items()]
    limit=state['base']['current_limit_mA']
    cases=[]
    for volts,ms,rate,n in product((14.5,15.,15.4,15.75),(.001,.010,.1,1.,10.,100.),
                                   (2.,4.6,8.,12.,14.),(1,2)):
        uncontrolled=rising(volts,ms)
        first=rising(volts,volts/rate)
        second=after(volts,n,WAIT)
        # Arm only on a stable input. Any residual inhibits a new start.
        cases.append(dict(V=volts,input_ms=ms,output_V_ms=rate,caps=n,old_mA=uncontrolled,
                   limited_mA=max(first,second),phase1_mA=first,phase2_mA=second))
    assert all(row['limited_mA']<limit for row in cases)
    return dict(settings=len(cases),over_without_switch=sum(v['old_mA']>limit for v in cases),
        peak_mA=max(r['limited_mA'] for r in cases),first_mA=max(r['phase1_mA'] for r in cases),
        unprotected_C30_100us_mA=1.2*15.75/.1,maximum_trial_V_ms=14.,
        ct_nF=10,typical_V_ms=model,physical_slew_verified=False,held_until_stable=True)
