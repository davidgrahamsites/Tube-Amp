"""Check the real center-tap shunt, both half cycles and the voltage gate at the same instant."""
import numpy as np
import check_charge_agreement as ag
import check_charge_front_end as analog
from check_start_detector_window import indicated_peak

TRIPS={k:analog.bounds(v) for k,v in analog.STAGES.items()}


def measure(t,ct,heater,voltage,hz,when,stage):
    ok=(t>=when-1/hz)&(t<when)
    i=-ct[ok]/.1
    h=heater[ok]
    positive=float(np.max(i[h>=0]))
    negative=float(np.max(i[h<0]))
    mark=dict(peak_A=max(positive,negative),small_half_A=min(positive,negative),
              peak_V=float(np.max(np.abs(voltage[ok]))))
    lo,hi=indicated_peak(mark['peak_V'],1.)
    ceiling=TRIPS[('first','final')[stage]]
    alive=mark['small_half_A']-TRIPS['live']['max_A']
    head=ceiling['min_A']-mark['peak_A']
    decision=ag.decide(mark,stage,1.)
    low=ag.decide(mark,stage,.5)
    return dict(**mark,positive_A=positive,negative_A=negative,decision=decision,half=low,
                indicated=[lo,hi],alive_margin_A=alive,current_margin_A=head,
                accepted=decision['always'] and alive>0 and head>0,
                samples=int(ok.sum()),time_s=when)
