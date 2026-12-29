"""LT3092 current, resistance and held-rail arithmetic in SI unless labeled."""
from itertools import product
from math import exp, log

MAX=15.75
RSET=2*33000+5100+1000
ROUT=267.0/2
RLIM=2*1100/4
SENSE=0.010
DIODE=1.5
# Full-temperature offset, full-current amount and the full 2 to 40 V line change.
VERR=.004+.002+38*.000010

def led(tol=.005,board_nA=20,leak_uA=20,offset=VERR,set_r=RSET,out_r=ROUT):
    rows=[]
    for i,b,off,rs,ro in product((9.8e-6,10.2e-6),(-1,1),(-offset,offset),
                                (1-tol,1+tol),(1-tol,1+tol)):
        v=(i+b*board_nA*1e-9)*set_r*rs+off
        # Route SET leakage to or from the common junction for this model.
        through=i+v/(out_r*ro)
        rows.append((through,v))
    il=min(r[0]for r in rows)-leak_uA*1e-6-DIODE/99000
    ih=max(r[0]for r in rows)
    vmax=max(r[1]for r in rows)
    voltages=[]
    for j2,n in product((12.51094,13.10,14.25,14.5,15.,15.4,MAX),(4,3,2)):
        head=j2-4*DIODE-vmax-(11.+2200*1.01/n)*ih
        voltages.append(dict(supply_V=j2,parallel=n,head_V=head,regulated=head>=2))
    return dict(corners=len(rows),Rset_ohm=set_r,Rout_ohm=out_r,Rlim_ohm=RLIM,
        max_DROP_V=vmax,IF_min_mA=il*1e3,IF_reserve_uA=(il-.005)*1e6,
        bypass_limit_uA=(il-.005)*1e6+leak_uA,set_leak_limit_nA=(il-.005)*1e9*out_r*(1+tol)/(set_r*(1-tol))+board_nA,
        led_A=ih,nominal_mA=(1+set_r/out_r)*.01,
        supply_min_V=4*DIODE+vmax+(11+RLIM*1.01)*ih+2,headroom=voltages,
        bypass_V=ih*10,bypass_gate_min_V=(9.5418-101000*10e-6)-11*ih,
        bypass_gate_low_V=1*(MAX/99000+10e-6))

def heat():
    a=led()
    i=a['led_A']
    # The resistor network remains in series if the entire source is bridged.
    short=MAX/(RLIM*.99)
    # Thevenin maximum resistor power in one parallel string, both tolerances included.
    peak=max(MAX**2*x/(x+y)**2 for x,y in product((1089,1111),repeat=2))
    rs=ROUT*1.005
    pass_fault=MAX/(RLIM*.99+rs)
    return dict(normal_mW=dict(LED_path=MAX*i*1000,LT3092_upper=MAX*i*1000,
            each_LED=DIODE*i*1e3,each_limiter=(i*RLIM*1.01)**2/(4*1089)*1e3,
            each_267=a['max_DROP_V']**2/(2*ROUT*.995)*1e3,gate_Q1=i*i*1e4,
            gate_Q6=i*i*1e3,gate_Q4_or_Q5=i*i*1e4),
        open_source_mA=0,short_mA=short*1e3,short_network_mW=MAX*short*1e3,
        short_each_mW=peak*1e3,OUT_short_each_267_mW=pass_fault**2*rs/2*1e3,
        # One of eight limiter parts shorted together with the source is a double fault.
        short_plus_one_mA=MAX*(3/2178+1/1089)*1e3,
        short_plus_one_live_mW=1e3*MAX**2/1089,
        derated_mW_at_90C=100*(155-90)/(155-70),
        Vheadroom_30mA_limit=.030*RLIM*.99-MAX)

def va(hold):
    # Retain the old 5 mA assumption. Add two 100k bypass gate pulls, one TLV6700 and RUN sense.
    new_A=2*MAX/99000+13e-6+MAX/(.99*(1e6/1.5+1e4))
    drain=.005+new_A
    start=hold['start_V']
    supported=(start-5.5)*240e-6/drain
    floor=hold['floor_V']
    left=floor+(8.1-floor)*exp(-((supported-.001)/hold['tau_s']))
    low_set=14.25-1.25-drain*2*503.99/3
    return dict(extra_A=new_A,total_mA=drain*1e3,support_ms=supported*1e3,
        end_mV=left*1e3,min_steady_V=low_set,C2_clear_ms=1+1e3*hold['to_50mV_s'],
        fall_peak_start_V=start,
        loss_12ms_mV=1000*(floor+(8.1-floor)*exp(-.011/hold['tau_s'])),
        loss_180ms_mV=1000*(floor+(8.1-floor)*exp(-.179/hold['tau_s'])))
