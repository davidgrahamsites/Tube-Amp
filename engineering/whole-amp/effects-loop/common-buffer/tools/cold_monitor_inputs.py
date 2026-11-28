"""CB-088. Keep the monitor input voltages within the TLV9022 power-off rating."""
from itertools import product
from math import inf
import json

from output_thermal_budget import RESULTS
from precharge_stress import startup
from precharge_interlock import bypass_window


def pin(top,bottom,inj,voltage,ref,bias):
    if bottom==0:
        return 0.
    return (voltage/top+ref/inj+bias)/(1/top+1/bottom+1/inj)


def single_faults(upper,lower,has_injection,upper_count=4):
    injection=300000 if has_injection else inf
    yield 'intact',(upper,lower,injection)
    yield 'one upper open',(inf,lower,injection)
    yield 'one upper short',(upper*(upper_count-1)/upper_count,lower,injection)
    yield 'one lower open',(upper,lower*4/3,injection)
    yield 'one lower short',(upper,0.,injection)
    if has_injection:
        yield 'one injection open',(upper,lower,inf)
        yield 'one injection short',(upper,lower,injection/2)


if __name__=='__main__':
    rows=[]
    for channel,top,bottom in [('before',996000,7500),('after',996000,7500),('raw',460000,2500)]:
        for fault,(u,l,j) in single_faults(top,bottom,channel!='raw'):
            values=[pin(u*x,l*y,j*z,volts,ref if channel=='after' else 0,amps)
                    for x,y,z,volts,ref,amps in product((.9988,1.0012),(.9988,1.0012),(.9988,1.0012),
                                                        (0,550),(0,2.5225),(-20e-9,20e-9))]
            rows.append(dict(channel=channel,fault=fault,min_V=min(values),max_V=max(values)))
    windows=[bypass_window(common,996000,300000,.006) for common in (60,300,440,550)]
    raw=[(ref+offset)*(1+460000*t/(2500*b))+i*460000*t for ref,offset,t,b,i in
         product((2.5*.991,2.5*1.009),(-.006,.006),(.9988,1.0012),(.9988,1.0012),(-20e-9,20e-9))]
    upper_current=2*550/(996000*.9988)+40e-9
    starts=[startup(v,6800,.02673,135,1.07,extra_load_A=upper_current) for v in range(340,441)]
    dead_ref_max=5.5/(150000*.9988)*6800*1.01
    min_reference_current=(4.75-2.5225)/(2490*1.01)-2.5225/(6800*.99)-2.5225/(300000*.9988)-20e-9
    result=dict(candidate='TLV9022DR',pin_faults=rows,windows=windows,raw_window_V=[min(raw),max(raw)],
                worst_reference_backfeed_V=dead_ref_max,minimum_shunt_current_A=min_reference_current,
                max_monitor_charge_A=upper_current,max_start_s=max(r['time_300_s'] for r in starts))
    (RESULTS/'cold-monitor-inputs.json').write_text(json.dumps(result,indent=1)+'\n')
