"""Upper bounds for separated J2 charging. Current in mA. Time in seconds."""
from math import exp,log
from boundary import COLD,rows

CVA=.00060048
CVP=.001594
VA_STEADY=5.354692789968652
RVA=(2*494.01/3,2*503.99/3)
WAIT=.50
RFEED=22000*.99   # Keep the old transient-only 22 kΩ sensitivity.
# The controller gets its own raw supply. Count the extra divider separately.
def overhead(v):
    # Include controller, input switch and qualifier. Bound EN5 at ground.
    en=v*1000/(433000*.99)+.0002
    ov=v*1000/494010+.0001
    return .350+.168+.612+en+ov+v*1000/(349800*.99)+v*1000/RFEED


def rising(v,ms):
    # Charge C30 and VA. No contribution from VP through disabled U5
    # except the explicit stopped-current allowance. Raw steps are rejected.
    return 1.2*v/ms+1000*v/RVA[0]+overhead(v)+3. if ms>0 else float('inf')


def after(v,n,t,cap_factor=.5,current=3.66,uncommanded=True):
    remaining=VA_STEADY+(1000*v/RVA[0]-VA_STEADY)*exp(-t/(RVA[1]*CVA))
    slope_V_s=1000*current/(220*n*cap_factor)
    v3=max(0.,1000*v/5049-1.2689465601536882)
    extra=23. if uncommanded else 0.
    return remaining+1000*CVP*slope_V_s+overhead(v)+3.+v3+extra


def compare(source):
    limit=source['base']['current_limit_mA']
    prior=rows(COLD)
    assert len(prior)==3072
    # Copy only settings. The one-capacitor test keeps the two-capacitor
    # divider in this design. Never claim that the former one-cap circuit fits.
    table=[]
    for r in prior:
        v,ms=float(r['J2_V']),float(r['rise_ms'])
        n=int(r['copies'])
        one=rising(v,ms)
        factor=float(r['retained'])
        i=float(r['IdVdt_uA'])
        two=after(v,n,WAIT,factor,i)
        result=max(one,two)
        allowed=ms>=1.
        assert (result<limit)==allowed
        table.append(dict(V=v,ms=ms,count=n,start_mA=one if ms else None,
           bridge_mA=two,pass_model=allowed,peak_mA=result if ms else None))
    valid=[r for r in table if r['pass_model']]
    # Count distinct analytical corners. The conservative envelope does
    # not depend upon the two delay and diode settings in the previous study.
    unique={(r['J2_V'],r['rise_ms'],r['copies'],r['retained'],r['IdVdt_uA'])
       for r in prior if float(r['rise_ms'])>=1}
    assert len(valid)==2560 and len(unique)==640
    trial=[]
    for ms in (.1,1.,10.,100.,1000.,5000.):
        for active in (1,2):
            peak=max(rising(15.75,ms),after(15.75,active,WAIT))
            trial.append(dict(ms=ms,count=active,peak_mA=peak,ok=peak<limit))
    required=RVA[1]*CVA*log((15750/RVA[0]-VA_STEADY)/
                  (limit-after(15.75,1,100.)))
    assert 0.<required<WAIT
    # Worst VP ramp time after enable. The final 0.25 s is an earlier
    # delay sensitivity. Measure power validity before any play command.
    rise=(15.75-.03)*220*2*1.10/(1000*1.15)
    return dict(settings=len(prior),admissible=len(valid),distinct=640,
       rejected_step_rows=len(table)-len(valid),wait_s=WAIT,needed_s=required,
       largest_start_mA=max(r['start_mA']for r in valid),
       largest_bridge_mA=max(r['bridge_mA']for r in valid),
       original_1ms_mA=max(float(r['J2_peak_mA']) for r in prior
                        if int(r['copies'])==2 and float(r['rise_ms'])==1),
       max_after_gate_to_full_VP_s=rise+.25,control=trial,
       margin_mA=limit-max(r['peak_mA'] for r in valid),
       zero_wait_mA=after(15.75,1,0),RAW_100us_mA=rising(15.75,.1),
       hot_checked=False,measured=False)
