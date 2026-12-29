"""Compare the LM317L programming loads under the same published voltage screen."""
from pathlib import Path
from math import isclose,prod
from divider import BASE,ph,LOWER,UPPER

HD=BASE.parents[1]/'component-selection/heater-divider-rating'
SUPPLY=HD/'supply-contract.json'
DETECTOR=HD/'detector-contract.json'
RESULT=HD/'results'/'detector-screen.json'
CONTROL=ph.read(SUPPLY)['regulator']
GUARD=ph.read(DETECTOR)
SOURCE=ph.read(RESULT)
OLD=(CONTROL['Rset_ohm'],GUARD['Rlower_candidate_ohm'])
T=GUARD['resistor_total_fraction']
ORIGINAL_T=CONTROL['resistance_total_tolerance']
REFERENCE=CONTROL['reference_V']
ADJ=CONTROL['adjust_A']
LOAD=CONTROL['minimum_load_A']
DRIFT=CONTROL['long_term_drift_allocation']
CEILING=GUARD['limits']['ceiling_V']
EARLY=SOURCE['budget']['minimum_trip_V']
LATE=SOURCE['budget']['maximum_trip_V']
TMAX=100 # Local air for power. Use the same numerical limit on film temperature separately.
VREF_MAX=REFERENCE[2]*(1+DRIFT)
IADJ_MAX=ADJ[2]*(1+DRIFT)
assert OLD==(200,42200) and (T,ORIGINAL_T,DRIFT)==(.004,.005,.01)
assert REFERENCE==[1.2,1.25,1.3] and ADJ==[0,50e-6,100e-6]
assert LOAD==.005 and CEILING==300 and 290<EARLY<LATE<298

def points(u,l,t):
    # Keep the old one-sided long-term rule for direct comparison.
    lo,nom,hi=REFERENCE
    vlow=lo*(1+l*(1-t)/(u*(1+t)))
    vnom=nom*(1+l/u)+ADJ[1]*l
    vhigh=(1+DRIFT)*(hi*(1+l*(1+t)/(u*(1-t)))+ADJ[2]*l*(1+t))
    return dict(low=vlow,nominal=vnom,high=vhigh)

def screen(u,l,t):
    values=points(u,l,t)
    before=SOURCE['normal_output_V']
    low=REFERENCE[0]/(u*(1+t))
    iprogram=REFERENCE[1]/u
    ilower=iprogram+ADJ[1]
    nominal=values['nominal']
    assert isclose(iprogram*u+ilower*l,nominal,abs_tol=1e-9)
    return dict(upper_ohm=u,lower_ohm=l,tolerance=t,request_V=values,
        preserves_original_range=values['low']>=before['low']-1.e-10 and values['high']<=before['high']+1.e-10,
        sensitivity_downward_drift_V=values['low']*(1-DRIFT),
        low_before_drift_A=low,low_with_drift_A=low*(1-DRIFT),
        full_voltage_minimum_from_set_only=low*(1-DRIFT)>=LOAD,
        nominal_upper_A=iprogram,nominal_lower_A=ilower,
        nominal_resistor_W=iprogram**2*u+ilower**2*l,
        nominal_upper_W=iprogram**2*u,nominal_lower_W=ilower**2*l,
        high_steady_lower_A=VREF_MAX/(u*(1-t))+IADJ_MAX,
        early_gap_V=EARLY-values['high'],ceiling_gap_V=CEILING-values['high'])

def error(tcr_ppm,installed=False,film_C=100):
    # Life and solder tests are separate. Stack them here as an allocation.
    drift=abs(film_C-20)*tcr_ppm*1e-6
    factors=([.0009] if installed else [.001,.001])+[.001,drift]
    return max(abs(prod(1+sign*v for v in factors)-1)for sign in (1,-1))

def run():
    original=screen(*OLD,ORIGINAL_T)
    assert all(isclose(original['request_V'][k],v,abs_tol=1.e-9)for k,v in SOURCE['normal_output_V'].items())
    failed=screen(UPPER,LOWER,ORIGINAL_T)
    after=screen(UPPER,LOWER,T)
    assert not failed['preserves_original_range'] and after['preserves_original_range']
    assert after['early_gap_V']>=GUARD['limits']['normal_trip_margin_V']
    assert CEILING-LATE>=GUARD['limits']['trip_ceiling_margin_V']
    assert after['full_voltage_minimum_from_set_only']
    low,high=0.,.02
    for _ in range(50):
        pivot=(low+high)/2
        if screen(UPPER,LOWER,pivot)['preserves_original_range']:low=pivot
        else:high=pivot
    parts=[dict(tcr_ppm_K=ppm,film_C=temp,installed=flag,total=error(ppm,flag,temp),
                fits=error(ppm,flag,temp)<=T)for ppm in (10,25)
                for temp in (70,100,125)for flag in (False,True)]
    assert error(25,True,100)<T<error(25,False,100) and error(10,False,100)<T
    return dict(early_V=EARLY,late_V=LATE,ceiling_V=CEILING,minimum_A=LOAD,
        source=original,rejected=failed,candidate=after,maximum_equal_tolerance=low,
        change_V=after['request_V']['nominal']-original['request_V']['nominal'],
        reduction_A=original['nominal_upper_A']-after['nominal_upper_A'],
        resistor_saving_W=original['nominal_resistor_W']-after['nominal_resistor_W'],
        monitor_ceiling_margin_V=CEILING-LATE,error_cases=parts,
        source_hashes={str(x.relative_to(HD)):ph.sha(x)for x in (SUPPLY,DETECTOR,RESULT)})
