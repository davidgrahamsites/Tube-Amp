"""Bound the differential heater detector and three hardware timeout channels."""
from itertools import product
from pathlib import Path
import json
import math

SIM = Path(__file__).resolve().parents[1]/'simulation'
RATIO_TOL = .0035
TIMERS = {'dark':4320., 'positive':23200., 'negative':23200.}


def input_thresholds():
    lo, hi = math.inf, 0.
    # Independently vary both ratio pairs, both reference ratios, the
    # three threshold ladder resistors, and the receiver offset budget.
    for ends in product((-1, 1),repeat=9):
        rp,rm,rf,rb,mt,mb,top,mid,bot=[1+x*RATIO_TOL for x in ends]
        gp=10000*rb/(49900*rp)
        gm=10000*rf/(49900*rm)
        slope=((1+gm)*gp/(1+gp)+gm)/2
        for rail,common,err in product((4.75,5.25),(-.5,.5),(-.015,.015)):
            ref=rail*mb/(mt+mb)
            intercept=(1+gm)*(gp*common+ref)/(1+gp)-gm*common
            ladder=9090*(top+bot)+2000*mid
            for numerator in (9090*bot,9090*bot+2000*mid):
                magnitude=abs((rail*numerator/ladder+err-intercept)/slope)
                lo=min(lo,magnitude)
                hi=max(hi,magnitude)
    return lo,hi


def timer_parts(name, late):
    sign=1 if late else -1
    # Effective leakage is signed to slow or accelerate charging. The
    # 4.75 V rail maximizes its fractional effect in either direction.
    resistance=TIMERS[name]*(1+sign*.01)+(25 if late else 0)
    return dict(charge_ohm=resistance, discharge_ohm=225 if not late else 190,
                capacitance_F=1e-6*(1+sign*.10), rail_V=4.75,
                leak_A=-sign*2e-6, threshold_V=4.75*(.5+sign*.02))


def charge_delay(parts, initial=0.):
    p=parts
    asymptote=p['rail_V']+p['leak_A']*p['charge_ohm']
    return p['charge_ohm']*p['capacitance_F']*math.log(
        (asymptote-initial)/(asymptote-p['threshold_V']))


if __name__ == '__main__':
    low,high=input_thresholds()
    bounds={}
    for key in TIMERS:
        early,late=[timer_parts(key,x) for x in (False,True)]
        bounds[key]=dict(earliest_s=charge_delay(early,.01),
                         latest_s=charge_delay(late)+.0001,early_parts=early,late_parts=late)
    half=1/(2*47)
    dark=math.asin(high/(5.5*math.sqrt(2)))/(math.pi*47)
    assert bounds['dark']['earliest_s']>dark and bounds['positive']['earliest_s']>half+dark
    assert bounds['positive']['latest_s']<.020
    result=dict(checkpoint='CB-284',sense_threshold_magnitude_V=[low,high],
                winding_rms_screen_V=[5.5,7.5], frequency_screen_Hz=[47,63],
                longest_healthy_dark_s=dark,longest_healthy_one_phase_absence_s=half+dark,
                analog_logic_delay_budget_s=.0001, timers=bounds,hardware_verified=False)
    (SIM/'heater-loss-window.json').write_text(json.dumps(result,indent=2)+'\n')
