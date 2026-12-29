"""Separate the command marker from the first above-baseline sample."""
from fractions import Fraction
import math
import numpy as np

RATE=32000
EDGE_US=40
BASE=1.
EPS=1.e-6

def measure(t,volts,schedule,period_ms,end_us,ratio):
    # The interval begins at the source command, with a rising ramp from 1.
    # The first sample strictly above 1 can arrive one tick later.
    assert ratio>1 and end_us==int(end_us)and period_ms*32>3200
    edges=np.array([0,EDGE_US,end_us-EDGE_US,end_us])*1.e-6
    period=period_ms*32
    result=[]
    for phase in (0.,.5):
        tick=(np.arange(period)+phase)/RATE
        model=np.interp(tick,edges,[BASE,ratio,ratio,BASE])
        high=np.flatnonzero(model>BASE+EPS)
        first=int(high[0])
        full=int(high[-1])+1
        fall=math.ceil(Fraction(end_us-EDGE_US,1000000)*RATE-Fraction(phase))
        assert full==math.ceil(Fraction(end_us,1000000)*RATE-Fraction(phase))
        assert first==int(phase==0.) and full-first==len(high) and first<fall<full
        row=dict(shift_samples=phase,first_high=first,fall_start=fall,width=full,
                 high_only_width=full-first,recovery=period-full,
                 last_recovery=period-full+32-8,width_margin=3200-full,
                 command_width_exact=(full==3200),analog_width_exact=(full-first==3200),
                 errors=[])
        for at in schedule:
            raw=np.interp(tick+at,t,volts)
            err=float(np.max(abs(raw-model)))
            assert err<EPS and np.array_equal(np.flatnonzero(raw>BASE+EPS),high)
            row['errors'].append(err)
        result.append(row)
    return result

def synthetic(end_us,period_ms,ratio):
    starts=[round(.3+k*period_ms*.001,6)for k in range(3)]
    knots=[(0.,BASE)]
    for a in starts:
        knots.extend(((a,BASE),(a+.00004,ratio),(a+(end_us-40)*1e-6,ratio),
                      (a+end_us*1e-6,BASE)))
    knots.append((starts[-1]+period_ms*.001+.001,BASE))
    return measure(*np.array(knots).T,starts,period_ms,end_us,ratio)

def check():
    assert [r['width']for r in synthetic(100040,800,1.02)]==[3202,3201]
    assert [r['high_only_width']for r in synthetic(99040,800,1.02)]==[3169,3169]
    for period,ratio in [(800,1.02),(400,1.002)]:
        x=synthetic(100000,period,ratio)
        assert [r['width']for r in x]==[3200,3200]
        assert [r['high_only_width']for r in x]==[3199,3200]
    assert [r['width']for r in synthetic(20000,400,1.02)]==[640,640]
    return True
