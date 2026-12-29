"""Input faces, reset voltage windows and bounded release times. SI except named fields."""
from itertools import product
from math import log,exp

MIN=13.1
RAIL=15.75
SLEW=315000.
W=150e-12
V3=3.4
V3MIN=3.12
SPREAD=(.99,1.01)
ERROR=.005

def extrema(rows):
    return {k:[min(r[k]for r in rows),max(r[k]for r in rows)]for k in rows[0]}

def contacts(pf=150.,count=2,open_ohm=1e6):
    rows=[]
    for a,b,c,load,wire in product(SPREAD,SPREAD,(60e-9,120e-9),(10e6,1e60),(0,33)):
        # Assume 2 uA total adverse input leakage. Include a 10 M probe to ground.
        pull=1e5*a
        path=5100*b+wire
        h=(V3MIN/path-count*1e-6)/(1/path+1/pull+1/load)
        l=(V3/(open_ohm+path)+count*1e-6)/(1/(open_ohm+path)+1/pull+1/load)
        pulse=pf*1e-12*RAIL/c
        high=.72*V3+pulse
        low=.24*V3MIN-pulse
        rise=path*(c+pf*1e-12)*log((h+pulse)/(h-high))if h>high else 1e3
        fall=pull*(c+pf*1e-12)*log((V3+pulse-l)/(low-l))if low>l else 1e3
        rows.append(dict(closed_low_V=h-pulse,open_high_V=l+pulse,pulse_V=pulse,
            low_margin_V=low-l,high_margin_V=h-high,release_ms=1e3*fall,close_ms=1e3*rise))
    return dict(count=len(rows),pF=pf,open_ohm=open_ohm,limits=extrema(rows))

def logic(shunt,loss=.25,d=25,sink_uA=50,low_source_uA=5,adverse_uA=8):
    values=[]
    for a,b in product(SPREAD,SPREAD):
        t=102000*a;r=shunt*b
        low=(low_source_uA+adverse_uA)*1e-6
        high=(sink_uA+adverse_uA)*1e-6
        vt=(MIN-loss-t*high)/(1+t/r+t/1e7)
        vl=(loss+t*low)/(1+t/r)
        spare=.8/r+(.8-loss)/t-low
        body=(loss-.24)/t-.24/r+5e-6
        capped=max(0.,body+SLEW*(150+d)*1e-12)
        charge=200e-12/(1/t+1/r)
        values.append(dict(high_V=vt,low_V=vl,low_head_uA=1e6*spare-SLEW*(5+d)*1e-6,
            low_rate_V_ms=spare*1e9/(5+d),clamp_uA=1e6*capped,
            minVP_V=2+loss+t*(high+2/r+2e-7),tau_us=charge*1e6,
            rise_us=1e6*charge*log((vt+.24)/(vt-2))if vt>2 else None,
            decay_us=1e6*charge*log((RAIL+.24-vl)/(.8-vl))if vl<.8 else None))
    for row in values:
        for key in ['rise_us','decay_us']:
            if row[key] is None:row[key]=-1.
    return extrema(values)

def reference():
    # VP reference also keeps SDZ low and MUTE high after V3 loss while VP remains valid.
    ref=(MIN*9900/(2525000+9900),RAIL*10100/(2475000+10100))
    low=.4*10100/(198000+10100)
    high=(V3MIN-.4)*9900/(202000+9900)
    # Fault output uses the original 100k pull. An extra 1 M plus 10k reads it.
    fault_low=.8*10100/(990000+10100)
    fault_high=(MIN-.000005*101000)*9900/(1010000+9900+101000)
    # SDZ release capacitor is 200 nF. This delay is only for fully settled high to low.
    hold=(1/(1/198000+1/9900))*120e-9*log(high/(ref[1]+ERROR))
    fall=1/(1/202000+1/10100)*240e-9*log((V3*10100/(198000+10100)-low)/(ref[0]-ERROR-low))
    return dict(reference_V=ref,CMD_low_V=low,CMD_high_V=high,FAULT_low_V=fault_low,
        FAULT_high_V=fault_high,margin_low_mV=1e3*(ref[0]-ERROR-max(low,fault_low)),
        margin_high_mV=1e3*(min(high,fault_high)-ERROR-ref[1]),SDZ_hold_min_us=1e6*hold,
        SDZ_hold_max_us=1e6*fall,max_external_V=max(V3*10100/(198000+10100),RAIL*10100/(990000+10100)))

def reset():
    lo=3.07*.985;hi=3.07*1.015
    # Open-circuit charge bound. Include all controls and four 20 nF gate capacitors.
    pulse=V3*(3*.120+4*.024)+4*.007
    return dict(V3_bound_V=[3.3*.99-.060,3.3*1.01+.060],trip_V=[lo,hi],release_max_V=hi*1.025,
        startup_margin_mV=1000*(3.3*.99-.060-hi*1.025),min_load_uA=1e6*3.12/(28800*1.01),
        pulse_uC=pulse,max_dip_mV=pulse/20*1e3,after_pulse_V=3.207-pulse/20,
        reset_6uF_V=3.207-pulse/6,nominal_18uF_V=3.207-pulse/18,CT_ohm=[166000*.99,166000*1.01],
        C3_max_uF=36+10*.12+3*.12+4*.024,
        Qgate_max_ms=1e3*5151*26e-9*log(3.4/(.65-.40)),
        Qgate_min_on_V=(V3MIN-.4)*495000/(495000+5151)-1e-6*5151,
        Qgate_pulse_room_nC=18*(.65-.4),charge_at_2n7_V=.40+2.7/18,single_cap_2n7_V=.40+2.7/9,
        Qgate_open_ms=1e3*505000*26e-9*log(3.4/.65),
        clear_low_V=.4,clear_high_V=V3MIN-101000*(4e-6+.3e-6))

def result():
    return dict(contacts=contacts(),leak_failure=contacts(open_ohm=250000),wire_failure=contacts(1500.),
        SDZ_MUTE=logic(44200),MODE=logic(43200,0),high_leak_failure=logic(44200,adverse_uA=12),
        low_leak_failure=logic(44200,low_source_uA=50),slow_clamp_failure=logic(44200,d=30),
        reference=reference(),reset=reset())
