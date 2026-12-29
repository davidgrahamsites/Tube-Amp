"""Compare voltage, center-tap current and both half cycles before and after K0."""
from check_start_detector_window import indicated_peak
from check_startup_shunt_limits import ERROR_TRIALS, SHUNT_LIMIT
from check_charge_front_end import bounds, STAGES

from functools import cache

@cache
def analog():
    return {k:bounds(v,SHUNT_LIMIT) for k,v in dict(STAGES,entry=5490.).items()}


def check(mark,stage,*,sensor=1.,current_scale=1.,budget='allocated'):
    # The original 20–120 V and 5–50 V requirements apply at the original times.
    # Limit the initial request separately. Use the later reading only as proof
    # of the changed resistance. It can never request contact closure.
    R,vmin,vmax,amps,agreement={
        'entry':(1360.,80.,270.,.220,.15),
        'delayed':(1360.,60.,193.,.155,.15),
        'confirm':(680.5,30.,320.,.450,.15),
        'first':(680.,20.,120.,.155,.20),
        'final':(680.*180.5/(680.+180.5),5.,50.,.300,.20)}[stage]
    iv=mark['peak_A']*current_scale
    small=mark['small_half_A']*current_scale
    gain,off=ERROR_TRIALS[budget]
    lo,hi=indicated_peak(mark['peak_V'],sensor)
    imin,imax=max(0.,iv*(1-gain)-off),iv*(1+gain)+off
    pulse=small*(1-gain)-off,small*(1+gain)+off
    limits=analog()
    live=limits['live']
    ceiling=limits.get('first' if stage=='delayed' else stage)
    must=dict(low_V=lo-1.05*vmin,high_V=.95*vmax-hi,high_A=.95*amps-imax,
              live_A=pulse[0]-1.05*.03,low_ratio_V=lo-(1-agreement)*imax*R,
              high_ratio_V=(1+agreement)*imin*R-hi,presence_A=mark['small_half_A']-live['max_A'])
    may=dict(low_V=hi-.95*vmin,high_V=1.05*vmax-lo,high_A=1.05*amps-imin,
             live_A=pulse[1]-.95*.03,low_ratio_V=hi-(1-agreement)*imin*R,
             high_ratio_V=(1+agreement)*imax*R-lo,presence_A=mark['small_half_A']-live['min_A'])
    if ceiling:
        must['ceiling_A']=ceiling['min_A']-mark['peak_A']
        may['ceiling_A']=ceiling['max_A']-mark['peak_A']
    return dict(always=min(must.values())>0,possible=min(may.values())>=0,margins=must,outer=may)

def trend(earlier,command):
    # Use separate error intervals for both measurements. No common-mode credit.
    a,b=indicated_peak(earlier['peak_V'],1.)
    x,y=indicated_peak(command['peak_V'],1.)
    assert abs(earlier['time_s']-.08)<1e-7 and abs(command['time_s']-.40)<1e-7
    # The warm path needs a positively identified mute state. A small reading
    # alone is never a permit. This is an additional veto, after self-test.
    return dict(always=b<205*.95 or y<.66*a,
                possible=a<=205*1.05 or x<=.68*b,
                high_early_V=b,low_early_V=a,high_late_V=y,low_late_V=x,
                cold_margin_V=.66*a-y,warm_margin_V=205*.95-b)

