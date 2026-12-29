"""Closed-form comparator crossing for a finite 5 V fall. Voltage in V and time in ns."""
from itertools import product
from math import exp
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'evidence'/'reset.json'
OLD=json.loads(BASE.read_text())
STEPS=[r for r in OLD['fixtures'] if not r['reset_by_4p5']]
assert len(STEPS)==2 and all((r['high_V'],r['low_V'],r['ramp_s'])==(4.75,4.4,1e-6) for r in STEPS)
S=(-1,1)


def response(hi,lo,ramp,tau,target):
    # Linear input followed by a flat hold. The lag at ramp end is not discarded.
    rate=(hi-lo)/ramp
    def value(t):
        d=min(t,ramp)
        return hi-rate*d+rate*tau*(1-exp(-d/tau))*exp((d-t)/tau)
    assert hi>target>lo
    a,b=0.,ramp+30*tau
    for _ in range(55):
        c=.5*(a+b)
        if value(c)>target:a=c
        else:b=c
    assert abs(value(b)-target)<1e-11
    return b


def case(sign=(0,)*6,hi=4.75,lo=4.4,ramp=1000.,pf=25.,prop=55.,load=50.,delay=0.):
    u,v,r,d,j,n=sign
    top,bot=1720*(1+u*.0025),2000*(1+v*.0025)
    gain=bot/(top+bot)
    leak=j*25e-9
    threshold=2.5*(1+r*.002)+.010*d
    delta=n*.020
    tau=top*gain*pf*.001
    static=threshold/gain+top*leak
    ready=static+.020/gain
    full=static-.020/gain
    sensed=full-delta
    t=response(hi,lo,ramp,tau,sensed)
    # Model the output voltage travel as full capacitive swings after propagation.
    # Keep a full 550 µA opposed load at RESET and two logic inputs at 5 µA each.
    comparator=prop+15*3.366/(4-.010)+delay
    latch=4.1+load*3.366/(12-.005)
    reset=4.7+load*5.25/(16-.55)
    elapsed=t+comparator+max(latch,reset)
    arrival=ramp*(hi-4.50)/(hi-lo)
    rail=hi-min(elapsed/ramp,1)*(hi-lo)
    return dict(sign=sign,hi=hi,lo=lo,ramp_ns=ramp,pf=pf,prop_ns=prop,load_pf=load,delay_ns=delay,
                top=top,bot=bot,leak=leak,delta=delta,threshold=threshold,tau_ns=tau,static=static,
                ready=ready,full=full,late_rail_trip=sensed,overdrive_ns=t,
                cmp_done_ns=t+comparator,clr_ns=t+comparator+latch,reset_ns=t+comparator+reset,
                latest_ns=elapsed,floor_ns=arrival,remaining_ns=arrival-elapsed,
                terminal_V=rail,above_4p5_mV=(rail-4.5)*1000,
                tap_high=(gain*(5.25+delta-top*leak)),tap_low=(gain*(lo+delta-top*leak)))


def calculate():
    cases=[case(s) for s in product(S,repeat=6)]
    minimum=lambda key:min(p[key] for p in cases)
    maximum=lambda key:max(p[key] for p in cases)
    worst=max(cases,key=lambda p:p['latest_ns'])
    tests={k:case(worst['sign'],**p) for k,p in
           dict(double_slew=dict(ramp=500.),higher_start=dict(hi=5.25),stray_cap=dict(pf=100.),
                late_comparator=dict(prop=110.),extra_load=dict(load=200.),more_wiring=dict(delay=50.)).items()}
    assert all(r['remaining_ns']<0 for r in tests.values())
    assert minimum('remaining_ns')>0 and maximum('latest_ns')<700
    assert maximum('ready')<=4.73 and minimum('full')>4.52 and maximum('tap_high')<3.234
    source=(4.75/(10200*1.01)-40e-6)/(1/(10200*1.01)+1/99000.)
    assert source>3.675 and 5.25/(10200*.99)+30e-6<.00055
    # Two identical new taps, one for each independently held bank.
    return dict(rows=len(cases),worst=worst,nominal=case(),adverse=tests,
         static_V=[minimum('static'),maximum('static')],guaranteed_OD_V=minimum('full'),
         ready_V=maximum('ready'),ready_slack_mV=(4.73-maximum('ready'))*1000,
         max_tap_V=maximum('tap_high'),min_tap_V=minimum('tap_low'),
         high_od_mV=min((4.73-p['ready'])*1000*p['bot']/(p['top']+p['bot'])+20 for p in cases),
         sense_pair_mA=2*5250/(3720*.9975),max_Rtop_mW=1000*(5.25/(3720*.9975))**2*1720*1.0025,
         held_addition_per_bank_mA=.065+.010+2*.505+.040+3.366/(39*.99),new_reset_high_V=source)
