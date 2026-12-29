"""Allow both detector inputs in standby. Bound split U5 dividers and VA reserve."""
from itertools import product
from math import exp,log
from boundary import WHOLE,get,rows,D
from charge import VA_STEADY
from detection import BIAS


def stopped(s):
    g=s['guard']
    r=get(WHOLE/'revision-b/return-control/evidence/results.json')['VA']
    va=get(WHOLE/'revision-b/return-safing/evidence/limits.json')['power']['amplifier']['worst']
    assert abs(VA_STEADY-r['total_mA'])<1e-9
    # R187 is already in the old VA reserve. Do not power new logic from VA.
    va_hold=240*(r['fall_peak_start_V']-5.5)/VA_STEADY
    va_end=va['floor_V']+(8.1-va['floor_V'])*exp(-(va_hold-1)*.001/va['tau_s'])
    assert abs(va_hold-r['support_ms'])<1e-6 and va_end<.05 and va_hold>180
    # Use eight retained timing capacitors after two opens. Charge maximum local bypass current once.
    bypass=130e-9*3.66e-6/(8*27e-9*.5)*1e6
    old=g['new_uA']+bypass+2*1000*BIAS
    ref_bias=1.2e-9*10100
    hi=15.75*10100/(2475000+10100)+.005+ref_bias
    low=13.1*9900/(2525000+9900)-.005-ref_bias
    active=.8*10100/(990000+10100)+ref_bias
    trial=[]
    for n in (2,3,4,5):
        upper=101000*n
        h=(13.1-5e-6*upper)*9900/(1010000+9900+upper)-ref_bias
        use=old-15.75*(1/198000-1/(99000*n))*1e6
        # Delay to release FAULTZ. Lump 220 pF at the open drain for this test.
        rise=None
        if h>hi:
            tau=220e-12/(1/upper+1/1019900)
            rise=tau*log((h+ref_bias)/(h-hi))*1e6
        trial.append(dict(copies=n,total_uA=use,margin_uA=3000-use,
                   high_mV=1000*(h-hi),low_mV=1000*(low-active),rise_us=rise))
    assert abs(trial[0]['high_mV']-g['high_fault_margin_mV'])<1e-6
    assert abs(trial[0]['low_mV']-g['low_fault_margin_mV'])<1e-6
    assert trial[0]['total_uA']>3000 and trial[1]['total_uA']<3000
    assert trial[1]['high_mV']>15>trial[2]['high_mV']>0>trial[3]['high_mV']
    return dict(options=trial,selected_copies=3,prior_uA=g['with_ramp_uA'],fast_bypass_uA=bypass,
          VA_support_ms=va_hold,C2_mV=1000*va_end,VA_C2_needed_ms=r['C2_clear_ms'],
          VA_hold_spare_uA=1000*(240*(r['fall_peak_start_V']-5.5)/180-VA_STEADY),
          hot_input_bias_verified=False)


def divider():
    # Use one separate chain for each pin. Allow 100 nA of extra clamp leakage.
    schedule={r['reference']:r for r in rows(D/'driver.csv')}
    assert schedule['R34']['pin_assignment']=='1=UV4 | 2=EN5'
    assert schedule['R36']['pin_assignment']=='1=EN5 | 2=OV5'
    assert schedule['R37']['pin_assignment']=='1=OV5 | 2=GND'
    result={}
    for name,upper,lower,leak in [('EN5',433000,66000,200e-9),('OV5',466000,33000,100e-9)]:
        vals=[]
        for t,b,i in product((upper*.99,upper*1.01),(lower*.99,lower*1.01),(-leak,leak)):
            def trip(v):return v*(1+t/b)+i*t
            def pin(v):return (v-i*t)*b/(t+b)
            vals.append(dict(rise_min=trip(1.183),rise_max=trip(1.223),
                  fall_min=trip(1.076),fall_max=trip(1.116),
                  clear_min=trip(.45),clear_max=trip(.74),
                  low_pin=pin(14.5),high_pin=pin(15.75),
                  high_uA=(15.75-pin(15.75))*1e6/t))
        result[name]={k:[min(d[k] for d in vals),max(d[k] for d in vals)]for k in vals[0]}
    en,ov=result['EN5'],result['OV5']
    assert en['rise_max'][1]<14.5 and ov['rise_min'][0]>15.75
    assert ov['fall_min'][0]>15.75
    # Force EN5 below the 0.45 V reset threshold. Leave OV5 connected.
    result['clamp_uA']=15.75e6/(433000*.99)+.2
    result['clamp_V']=result['clamp_uA']*1e-6*250.
    assert result['clamp_V']<.45
    result['shared_OV5_when_EN5_grounded_V']=1e-7*33330/2
    result['added_divider_uA']=ov['high_uA'][1]
    assert result['added_divider_uA']<32.1
    return result
