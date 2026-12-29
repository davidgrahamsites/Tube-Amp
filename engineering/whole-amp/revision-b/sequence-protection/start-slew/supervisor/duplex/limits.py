"""Independent precision branch for a maintained monotone fall. All voltages in volts."""
import json
from itertools import product
from pathlib import Path
from math import exp, pi

ROOT = Path(__file__).resolve().parent
RECORD = ROOT.parent/'evidence'/'supervisor.json'
BASE = json.loads(RECORD.read_text())
TOL=.0025
F=(1-TOL,1+TOL)
SIGNS=(-1,1)
LOGIC=BASE['thresholds']['logic']['active_us']
LIMITS=BASE['early']['rows'][1:]
PICKS=(15400.,9310.,28500.)
OLD=BASE['thresholds']['rows'][1:]


def sweep(hold=False):
    # Separate sense wiring. No load from the new preamplifier on the fast tap.
    for choice,old,high in ([(27400.,OLD[-1],LIMITS[-1])] if hold else zip(PICKS,OLD,LIMITS)):
        peaks={}
        def take(key,d,maximum):
            if key not in peaks or (d[key]>peaks[key][key])==maximum:
                peaks[key]=d
        count=0
        # 16 midpoint corners include both divider errors, leakage and reference drift.
        for a,b,c,d,h,k,x,y,z,i,m,p,q in product(*([F]*4+[SIGNS]*2+[F]*2+[SIGNS]*5)):
            top,bot=choice*a,10000*b
            rf,rg=(8060 if hold else 10000)*c,1000*d
            gain=1+rf/rg
            mid=(2.5*(1+.002*h)/(4990*x)-k*100e-9)/(1/(4990*x)+1/(4990*y))
            center=mid+z*.0001
            g=bot/(top+bot)
            leak=i*25e-9
            error=m*.0001+p*25e-9*rf/gain
            threshold=center+q*.010
            def source(value):
                return (center+(value-center)/gain-error)/g+top*leak
            start=old['witness']['initial_V']
            full=source(threshold-.020)
            ready=source(threshold+.020)
            peak=center+gain*(g*(start-top*leak)+error-center)
            tau=top*g*100e-12*1e6
            assert .30 < peak < 3.234-.30 and 1.2440<center<1.2561
            # The ramp stays linear between the healthy point and the trip.
            point=dict(full=full,ready=ready,peak=peak,gain=gain,static=source(threshold),
                       tau=tau,source_V=start,top=top,bot=bot,rg=rg,rf=rf,center=center,
                       error_V=error,threshold=threshold,leak_A=leak,mid=mid)
            count+=1
            for key in ('full','static'):
                take(key,point,False)
            for key in ('ready','peak','gain','tau'):
                take(key,point,True)
        worst={key:v[key] for key,v in peaks.items()}
        worst.update(name=old['name'],top_ohm=choice,bottom_ohm=10000,corners=count,
                     old_max=high['old_max_V'],required_start=old['healthy_input_V'],
                     lead_V=worst['full']-high['old_max_V'],
                     healthy_margin_V=old['healthy_input_V']-worst['ready'],
                     full_witness=peaks['full'],ready_witness=peaks['ready'])
        assert (worst['lead_V']>0)!=hold
        yield worst


def dynamics(row,gbw_MHz,slope):
    # First-order GBW model. Use maximum lag and the latest voltage together.
    a,b=row['tau'],row['gain']/(2*pi*gbw_MHz)
    initial=row['full_witness']['source_V']
    rate=slope/1000
    aim=(initial-row['old_max'])/rate
    # Integrate a constant-rate fall through the two cascaded low-pass stages.
    def ramp(t):
        if t<=0:return 0.
        return t-(a*a*(1-exp(-t/a))-b*b*(1-exp(-t/b)))/(a-b)
    def simulated(t):
        return initial-rate*(ramp(t)-ramp(t-aim))
    lo,hi=0.,aim+50*(a+b)
    for _ in range(64):
        t=(lo+hi)/2
        if simulated(t)>row['full']:lo=t
        else:hi=t
    assert abs(simulated(hi)-row['full'])<1e-8
    lead=aim-hi-LOGIC
    bound=row['lead_V']/rate-a-b-LOGIC
    assert bound<0 or lead+1e-7>=bound
    return dict(name=row['name'],GBW_MHz=gbw_MHz,slope_V_per_ms=slope,old_cross_us=aim,
                reaches_overdrive_us=hi,clear_lead_us=lead,bound_us=bound,
                precedes=lead>0,within_90us=lead>=-90)


def analyze():
    rows=list(sweep())
    assert [r['healthy_margin_V']>0 for r in rows]==[True,True,False]
    power=BASE['power']
    # Added three comparators, three Schmitt receivers, three new pull-downs,
    # one AND package, OPA4388 and added load terms. Two banks get separate supplies.
    allocations=dict(original=power['estimated_guard_mA'],preamp=4*2.6,feedback=1.,
        comparators=3*.065,schmitt=3*.01,and_package=.04,increments=6*.505,
        pull_downs=3*3.366/(39*.99),latch_and_receiver_reserve=3.)
    budget=35.
    taps={r['name']:2*(r['full_witness']['source_V']/(r['top_ohm']+10000)/.9975*1000+
                                 power['source_loading_mA'][r['name']]) for r in rows}
    taps['raw']=2*power['source_loading_mA']['raw']
    assert sum(allocations.values())<budget
    hold=4.7*(18.508106-.8-5)/budget
    recovery=BASE['control']['release_upper_V']
    need=max(recovery,rows[-1]['ready'])
    assert 4.75<need<4.90
    tests=[dynamics(r,b,s) for r,b,s in product(rows,(10.,1.,.01),(.1,1.,5.,20.))]
    assert all(v['precedes'] for v in tests if v['GBW_MHz']>=1. and v['slope_V_per_ms']<=5.)
    assert any(not v['within_90us'] for v in tests)
    fallback,=sweep(hold=True)
    assert fallback['ready']<4.75<recovery and fallback['full']<4.743
    return dict(corners=rows,trials=tests,control_hold_only=fallback,release_V=recovery,start_4p75_margin_V=4.75-need,
                optional_4p9_margin_V=4.90-need,current_mA=allocations,bank_estimate_mA=sum(allocations.values()),
                each_bank_allowance_mA=budget,hold_ms=hold,ldo_worst_W=.035*(26.4-3.234),
                pair_sense_mA=taps)
