"""CB-086. Bound a physical bypass-drop witness and an upstream raw-rail veto."""
from itertools import product
import json
from precharge_stress import startup
from output_thermal_budget import RESULTS


def leg(top,bottom,injection,reference,bias):
    impedance=1/(1/top+1/bottom+1/injection)
    return impedance/top,impedance*(reference/injection+bias)


def bypass_window(common, upper=998000, injection=301000, input_error=.0055):
    limits=(.9988,1.0012)
    # Input pins may have opposite bias currents. Both injection resistors load their own leg.
    left=[leg(upper*t,7500*b,injection*j,0,i) for t,b,j,i in product(limits,limits,limits,(-20e-9,20e-9))]
    right=[leg(upper*t,7500*b,injection*j,ref,i) for t,b,j,ref,i in
           product(limits,limits,limits,(2.5*.991,2.5*1.009),(-20e-9,20e-9))]
    thresholds=[]
    pins=[]
    for (a,source_offset),(b,load_offset),offset in product(left,right,(-input_error,input_error)):
        # Supply-side voltage is common. Load-side voltage is common minus the drop.
        supply_pin=a*common+source_offset
        threshold=(b*common+load_offset+offset-supply_pin)/b
        thresholds.append(threshold)
        pins.append(supply_pin)
    return dict(common_V=common,low_V=min(thresholds),high_V=max(thresholds),
                sense_at_threshold_V=[min(pins)-input_error,max(pins)+input_error],corners=len(thresholds))


def sequence(samples):
    seen_open=False
    result=[]
    for raw_ok,main,above60,cmd,small_drop,rail_good in samples:
        if not raw_ok or not main:
            seen_open=False
        if raw_ok and main and above60 and not cmd and not small_drop:
            seen_open=True
        result.append(bool(raw_ok and main and rail_good and seen_open and cmd and small_drop))
    return result


if __name__=='__main__':
    ranges=[bypass_window(common) for common in (60,300,340,440,550)]
    raw=[(ref+offset)*(1+460000*t/(2490*b))+i*460000*t for ref,offset,t,b,i in
         product((2.5*.991,2.5*1.009),(-.0055,.0055),(.9988,1.0012),(.9988,1.0012),(-20e-9,20e-9))]
    # Use the static PA dividers only. Exclude capacitor leakage and amplifier idle draw.
    # Open any one; all remaining branch resistances are allowed 5% high here.
    drains=(360000,324490,308490,309690)
    min_drop=min(sum(300/(r*1.05) for j,r in enumerate(drains) if j!=i) for i in range(4))*6800*.93
    burden=2*550/(998000*.9988)+2*20e-9
    starts=[startup(v,6800,.02673,135,1.07,extra_load_A=burden) for v in range(340,441)]
    off=(False,False,False,False,True,False)
    charging=(True,True,True,False,False,False)
    qualified=(True,True,True,True,True,True)
    tests={'normal':[off,charging,qualified], 'welded':[off,(True,True,True,False,True,False),qualified],
           'stuck_open':[off,charging,(True,True,True,True,False,True)],
           'lost_raw':[off,charging,qualified,(False,True,True,True,True,True),qualified],
           '550V_with_charged_rail':[off,(False,False,True,False,True,True)],
           'lost_main':[off,charging,qualified,(True,False,True,True,True,True),qualified]}
    result=dict(bypass=ranges,raw_trip_V=[min(raw),max(raw)],raw_corners=len(raw),
                closed_drop_upper_V=2+1.5*.048115,open_min_at_300V_one_bleed_open_V=min_drop,
                upper_bound_control_input_A=burden,separate_raw_divider_A=550/(462490*.9988),
                loaded_starts=starts,sequence={k:dict(inputs=v,play=sequence(v)) for k,v in tests.items()})
    (RESULTS/'precharge-interlock.json').write_text(json.dumps(result,indent=1)+'\n')
