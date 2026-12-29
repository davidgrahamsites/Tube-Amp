"""Held-supply and trip capture bounds. Treat detector timing as a condition."""
from itertools import product
from math import log
from drive import MAX,led

TOP=1e6/1.5
BOTTOM=10000.
UPPER=310000.
MIN_V3=3.12
HIGH_V3=3.4

def detector():
    # A third TLV6700 watches the incoming J2 rail on the held VA supply.
    def limit(pair):
        v=[v0*(1+339800*a/(10000*b))+i*339800*a
           for a,b,v0,i in product((.99,1.01),(.99,1.01),pair,(-25e-9,25e-9))]
        return [min(v),max(v)]
    return dict(rise_V=limit((.396,.404)),fall_V=limit((.387,.400)),
           step_V=.01*(1+339800*1.01/9900))

def capture():
    # Require 10 mV of overdrive after 5 mV total detector error at the worst threshold.
    low=(MIN_V3*9900/(UPPER*1.01+9900)-.015)*(1+TOP*.99/10100)
    high=(HIGH_V3*10100/(UPPER*.99+10100)+.005)*(1+TOP*1.01/9900)
    def floor(leak):return (9.5418-leak*101000)/(1+101000/((TOP+BOTTOM)*.99))
    # Q6 in series can raise Q1 source by 6 mV. Allow another 4 mV local error.
    hold=9e-9*(low-5.01)/.0002
    down=11e-9*(MAX-.25)/(.003-.0002)
    t=66660
    node=MIN_V3-4e-6*t
    stop=t*40e-12*log(node/(node-.72*HIGH_V3))
    # 2 us comparator, 1.5 us Q9/Q10, 1.5 us gates/reset. These are requirements.
    budget=stop+5e-6
    return dict(low_V=low,high_V=high,gate_V=floor(4e-6),earlier_gate_V=floor(20.9e-6),
       peak_input_V=MAX*10100/(TOP*.99+10100),
       max_leak_uA=(9.5418-high*(1+101000/((TOP+BOTTOM)*.99)))/101000*1e6,
       storage_us=hold*1e6,capture_us=budget*1e6,reserve_us=(hold-budget)*1e6,
       no_storage_100pF_us=hold*1e6/90,low_cap_5nF_us=hold*1e6*5/9,
       min_C_nF=1e9*budget*.0002/(low-5.01),stop_V=node,stop_us=stop*1e6,
       stop_cap_100pF_us=stop*1e6*2.5+5,
       hard_fall_us=down*1e6,other_time_us=100-down*1e6,
       hard_fall_2mA_us=11e-3*(MAX-.25)/(.002-.0002),
       hard_fall_18nF_us=18e-3*(MAX-.25)/(.003-.0002))

def window(start):
    limit=led()['supply_min_V']
    out=[]
    # The load includes all other board terms. Add the LED branch and D1 reverse allowance.
    for volts,cap,load in product((start,14.25-.15),(120,180),(1,2,3)):
        i=load+led()['led_A']+.0005
        after=lambda us:volts-us*i/cap
        out.append(dict(start_V=volts,C_uF=cap,base_A=load,total_A=i,
            to_LED_limit_us=cap*(volts-limit)/i,to_10V_us=cap*(volts-10)/i,
            at_100us_V=after(100),at_300us_V=after(300),at_600us_V=after(600),
            supported_100us=after(100)>=limit,supported_300us_10V=after(300)>=10,
            supported_300us_4V5=after(300)>=4.5,supported_600us_4V5=after(600)>=4.5))
    return out
